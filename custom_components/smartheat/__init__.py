"""SmartHeat – room based heating control for Home Assistant."""
from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta
from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_call_later, async_track_state_change_event, async_track_time_interval
from homeassistant.util import dt as dt_util

from .const import (
    DOMAIN,
    PANEL_JS,
    PANEL_URL,
    SIGNAL_HOUSE,
    SIGNAL_ROOMS_CHANGED,
    STATIC_URL,
)
from .house_energy import EnergyTracker, PvController, StorageMonitor
from .boiler import BoilerMonitor
from .notify import Notifier
from .ac_control import AcController
from .links import normalize_links, target_conflicts, window_group
from .outlook import WET, aggregate_hourly, daily_outlook, season_advice
from .presence import at_home_by_gps, ReturnEstimate, Track, distance_km, estimate_return
from .room import RoomController
from .store import SmartHeatStore
from .websocket import async_register_websocket

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.BINARY_SENSOR, Platform.CLIMATE, Platform.SENSOR, Platform.SWITCH]


class SmartHeatManager:
    """Owns the store and all room controllers."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.store = SmartHeatStore(hass)
        self.rooms: dict[str, RoomController] = {}
        self._unsubs: list = []
        self.outdoor_temp: float | None = None
        self.outdoor_humidity: float | None = None
        self.outdoor_source: str | None = None
        self.outdoor_avg: float | None = None
        self.summer_active = False
        self.notifier = Notifier(hass, self)
        self.energy = EnergyTracker(hass, self)
        self.pv = PvController(hass, self)
        self.ac = AcController(hass, self)
        self.storage = StorageMonitor(hass, self)
        self.boiler = BoilerMonitor(hass, self)
        self._forecast_at: datetime | None = None
        self.sunny_hours: set[int] = set()
        self.daily_forecast: list[dict] = []
        self.outlook: list[dict] = []
        self.presence = "home"                  # home | away | returning
        self._away_since: datetime | None = None
        self._tracks: dict[str, Track] = {}
        self.returning: ReturnEstimate | None = None
        self._returning_since: datetime | None = None
        self._absence_notified: set[str] = set()
        self._home_since: datetime | None = None
        self._returning_entity: str | None = None
        self._returning_min: float | None = None
        self._last_dist: dict[str, float] = {}
        self._return_blocked_until: datetime | None = None
        self._vac_unsub = None
        self.day_remap: dict = {}
        self.free_days: dict = {}               # date -> reason text
        self.z2m_seen: dict = {}                # Zigbee2MQTT device name -> time of its last message
        self._free_checked: datetime | None = None

    # ------------------------------------------------------------- presence
    def persons(self) -> list[str]:
        chosen = self.store.settings.get("presence_persons") or []
        return chosen or sorted(self.hass.states.async_entity_ids("person"))

    def max_heatup_minutes(self) -> float:
        """How long the slowest room needs to get back to its schedule."""
        need = 0.0
        for room in self.rooms.values():
            cur = room.current_temperature
            if cur is None or room.scheduled is None:
                continue
            rate = room.heat_rate()[0]
            need = max(need, (room.scheduled.temp - cur) / rate * 60 if rate else 0)
        return min(need, 240.0)

    @callback
    def update_presence(self) -> None:
        s = self.store.settings
        now = dt_util.now()
        prev = self.presence
        if not s["presence_enabled"] or self.vacation_until(now):
            self.presence, self._away_since, self.returning = "home", None, None
            return
        if self.guest_until(now):
            # guests (or the cleaning lady, grandma …) are here: behave as if somebody is home
            if prev != "home":
                self._log_presence(now, "home", "Gäste da")
            self.presence, self._away_since, self.returning, self._returning_since = "home", None, None, None
            return
        persons = self.persons()
        states = [self.hass.states.get(p) for p in persons]
        states = [st for st in states if st is not None]
        home = self.hass.states.get("zone.home")
        hl = home.attributes.get("latitude") if home else None
        ho = home.attributes.get("longitude") if home else None
        radius = float(home.attributes.get("radius", 100)) if home else 100.0

        def dist_of(st) -> tuple[float | None, float | None]:
            lat, lon = st.attributes.get("latitude"), st.attributes.get("longitude")
            if hl is None or lat is None or lon is None:
                return None, None
            return distance_km(hl, ho, float(lat), float(lon)), st.attributes.get("gps_accuracy")

        at_home = []
        for st in states:
            if st.state == "home":
                at_home.append(st.name)
                continue
            d, acc = dist_of(st)
            # tracker says "away" but the phone is inside the home zone (router tracker of a
            # sleeping phone, GPS hop): still at home
            if d is not None and at_home_by_gps(d, acc, radius):
                at_home.append(st.name)
        if not self.store.runtime.get("presence_log"):
            # first run: note where things stand so the history is never empty
            self._log_presence(now, "home" if (not states or at_home) else "away_wait",
                               ", ".join(at_home) if at_home else "niemand zu Hause")
        if not states or at_home:
            if prev != "home":
                self._log_presence(now, "home", ", ".join(at_home) or "–")
                self._arrived(now)
            self.presence, self._away_since, self.returning, self._returning_since = "home", None, None, None
            self._home_since = self._home_since or now
            if now - self._home_since >= timedelta(minutes=10):
                self._absence_notified = set()   # really back: the next absence may notify again
            return
        self._home_since = None
        if self._away_since is None:
            self._away_since = now
        estimate, est_entity = None, None
        if s["return_enabled"] and hl is not None:
            distance_only = set(s.get("return_distance_only") or [])
            for st in states:
                d, acc = dist_of(st)
                if d is None or (acc is not None and float(acc) > 500):
                    continue                     # too inaccurate to tell anything
                track = self._tracks.setdefault(st.entity_id, Track())
                track.add(now, d)
                self._last_dist[st.entity_id] = d
                est = estimate_return(st.name, track, now, float(s["return_near_km"]), radius / 1000,
                                      predict=bool(s.get("return_predict", True)) and st.entity_id not in distance_only)
                if est is None:
                    continue
                need = self.max_heatup_minutes() + 10
                if est.eta_minutes is None or est.eta_minutes <= need:
                    if estimate is None or (est.eta_minutes or 0) < (estimate.eta_minutes or 0):
                        estimate, est_entity = est, st.entity_id
        cancelled = False
        if estimate and self._return_blocked_until and now < self._return_blocked_until:
            estimate = None                      # "komme nicht heim" from the notification
        if estimate:
            if self._returning_entity != est_entity or self._returning_min is None:
                self._returning_entity, self._returning_min = est_entity, estimate.distance
            self._returning_min = min(self._returning_min, estimate.distance)
            self.returning = estimate
            self._returning_since = self._returning_since or now
            self.presence = "returning"
        elif self.presence == "returning" and self._returning_since and now - self._returning_since < timedelta(minutes=45):
            # keep heating for a while (red light, parking) – unless the person drives away again
            d = self._last_dist.get(self._returning_entity)
            if d is not None and self._returning_min is not None and d > self._returning_min + 1.0:
                cancelled = True
                self.presence, self.returning, self._returning_since = "away", None, None
                self._returning_entity = self._returning_min = None
        elif now - self._away_since >= timedelta(minutes=float(s["away_delay"])):
            self.presence, self.returning, self._returning_since = "away", None, None
            self._returning_entity = self._returning_min = None
        else:
            self.presence = "home"
        if cancelled:
            self._log_presence(now, "away", "Heimweg abgebrochen – fährt wieder weg")
        if self.presence != prev and not cancelled:
            detail = (f"{self.returning.name}, {self.returning.distance:.1f} km" if self.returning
                      else f"seit {self._away_since.strftime('%H:%M')} niemand da")
            self._log_presence(now, self.presence, detail)
        # one message each per absence – no back and forth when the GPS wobbles
        if self.presence != prev and self.presence in ("away", "returning") and self.presence not in self._absence_notified:
            self._absence_notified.add(self.presence)
            data = {"temp": s["away_temp"]}
            if self.returning:
                data.update(name=self.returning.name, eta=self.returning.eta_minutes)
            self.async_fire_event(self.presence, None, **data)

    def _track_ac_units(self) -> None:
        """Beep off whenever an AC is switched on (by anyone)."""
        if getattr(self, "_ac_unsub", None):
            self._ac_unsub()
            self._ac_unsub = None
        units = self.ac.units()
        if not units:
            return

        async def _changed(event) -> None:
            unit = next((u for u in self.ac.units() if u["entity"] == event.data["entity_id"]), None)
            if unit:
                await self.ac.async_on_ac_change(unit, event.data.get("old_state"), event.data.get("new_state"))

        self._ac_unsub = async_track_state_change_event(self.hass, [u["entity"] for u in units], _changed)

    # ------------------------------------------------------------- guests
    def guest_until(self, now: datetime | None = None) -> datetime | None:
        """Guest mode active until … (panel/service/notification, or a helper switch)."""
        now = now or dt_util.now()
        ent = self.store.settings.get("guest_entity")
        st = self.hass.states.get(ent) if ent else None
        if st is not None and st.state == "on":
            return now + timedelta(days=365)
        raw = self.store.runtime.get("guest_until")
        until = dt_util.parse_datetime(raw) if raw else None
        if until and until > now:
            return until
        if raw:
            self.store.runtime.pop("guest_until", None)
        return None

    async def async_set_guest(self, hours: float | None) -> None:
        """hours None/0 = off; -1 = until tomorrow 8:00."""
        now = dt_util.now()
        if not hours:
            self.store.runtime.pop("guest_until", None)
        else:
            if hours < 0:
                until = (now + timedelta(days=1)).replace(hour=8, minute=0, second=0, microsecond=0)
            else:
                until = now + timedelta(hours=hours)
            self.store.runtime["guest_until"] = until.isoformat()
        self.store.async_delay_save_runtime()
        self.update_presence()
        for room in self.rooms.values():
            await room.async_evaluate()
        async_dispatcher_send(self.hass, SIGNAL_HOUSE)

    # ------------------------------------------------ notification buttons
    NOTIFY_ACTIONS = {
        "window_drop": [("nodrop", "Kein Fenster offen")],
        "away": [("guest", "Doch jemand da")],
        "returning": [("notreturning", "Komme nicht heim")],
        "manual": [("toplan", "Zurück zum Plan")],
    }

    def notify_actions(self, kind: str, area_id: str | None, data: dict) -> list[dict]:
        acts = list(self.NOTIFY_ACTIONS.get(kind, []))
        if kind == "season_hint":
            acts = [("season_on", "Heizsaison einschalten")] if data.get("advice") == "start" else [("season_off", "Heizsaison beenden")]
        return [{"action": f"SMARTHEAT|{cmd}|{area_id or '-'}", "title": title} for cmd, title in acts]

    async def _on_notify_action(self, event) -> None:
        action = str(event.data.get("action", ""))
        if not action.startswith("SMARTHEAT|"):
            return
        _, cmd, area_id = (action.split("|") + ["", ""])[:3]
        room = self.rooms.get(area_id) if area_id and area_id != "-" else None
        _LOGGER.info("SmartHeat: Knopf in der Benachrichtigung: %s %s", cmd, area_id)
        if cmd == "nodrop" and room:
            await room.async_dismiss_drop()
        elif cmd == "toplan" and room:
            await room.async_clear_override()
        elif cmd == "guest":
            await self.async_set_guest(-1)
        elif cmd == "notreturning":
            self._return_blocked_until = dt_util.now() + timedelta(minutes=90)
            if self.presence == "returning":
                self.presence, self.returning, self._returning_since = "away", None, None
                self._log_presence(dt_util.now(), "away", "„Komme nicht heim“ gedrückt")
                for r in self.rooms.values():
                    await r.async_evaluate()
        elif cmd in ("season_on", "season_off"):
            ent = self.store.settings.get("season_entity")
            if ent:
                await self.hass.services.async_call("homeassistant", "turn_on" if cmd == "season_on" else "turn_off",
                                                    {"entity_id": ent}, blocking=True)
        async_dispatcher_send(self.hass, SIGNAL_HOUSE)

    # ----------------------------------------------- heating share per room
    def cost_split(self, days: int = 30) -> dict:
        """Rough split of the oil used in the last days by heating minutes per room."""
        rooms = {}
        for area_id, room in self.rooms.items():
            minutes = sum(d.get("heating", 0) for d in room.last_days(days))
            rooms[area_id] = minutes
        total = sum(rooms.values())
        e_days = sorted(self.energy.data.get("days", {}).items())[-days:]
        litres = sum(d.get("oil", 0.0) for _, d in e_days) if self.store.settings.get("oil_entities") else None
        price = float(self.store.settings.get("oil_price") or 0) or None
        out = []
        for area_id, minutes in sorted(rooms.items(), key=lambda x: -x[1]):
            share = minutes / total if total else 0.0
            out.append({"area_id": area_id, "minutes": minutes, "share": round(share, 3),
                        "litres": round(litres * share, 1) if litres else None,
                        "cost": round(litres * share * price, 2) if litres and price else None})
        return {"days": days, "total_minutes": total, "litres": round(litres, 1) if litres else None, "rooms": out}

    # ------------------------------------------------------- connected rooms
    @property
    def links(self) -> list[dict]:
        return normalize_links(self.store.settings.get("room_links"), set(self.rooms))

    def linked_window_open(self, area_id: str) -> str | None:
        """Area id of an openly connected room with an open window/door, else None."""
        for other in sorted(window_group(area_id, self.links)):
            room = self.rooms.get(other)
            if room and room.window_open:
                return other
        return None

    async def async_evaluate_linked(self, area_id: str) -> None:
        for other in window_group(area_id, self.links):
            room = self.rooms.get(other)
            if room:
                await room.async_evaluate()

    def link_conflicts(self) -> list[dict]:
        targets = {}
        for area_id, room in self.rooms.items():
            d = room.decision
            if d and d.control and d.hvac == "heat" and d.reason in ("schedule", "night", "preheat"):
                targets[area_id] = d.temp
        return target_conflicts(self.links, targets)

    # ------------------------------------------------------------ tado cloud
    def _tado_day(self) -> dict:
        today = dt_util.now().date().isoformat()
        d = self.store.runtime.get("tado_writes")
        if not d or d.get("date") != today:
            d = {"date": today, "n": 0, "skipped": 0, "polls": 0}
            self.store.runtime["tado_writes"] = d
        return d

    def tado_budget(self) -> int:
        s = self.store.settings
        return 2000 if s.get("tado_auto_assist") else int(s.get("tado_daily_writes", 40))

    def tado_budget_allows(self, important: bool, calls: int) -> bool:
        """Small changes stop at 70 % of the daily budget, important ones (on/off,
        ≥ 1 °C) may use it fully and a reserve of 25 % on top."""
        d = self._tado_day()
        budget = self.tado_budget()
        limit = budget * 1.25 if important else budget * 0.7
        if d["n"] + calls > limit:
            d["skipped"] += 1
            return False
        return True

    def tado_count(self, calls: int) -> None:
        self._tado_day()["n"] += calls
        self.store.async_delay_save_runtime()

    def tado_cloud_entities(self) -> list[str]:
        return [t["entity_id"] for r in self.rooms.values() for t in r.cfg.get("thermostats", [])
                if t.get("kind") == "tado"]

    async def _tado_poll(self, now: datetime) -> None:
        """Optional: refresh tado data at a calm interval instead of the integration's 5 minutes."""
        minutes = int(self.store.settings.get("tado_poll_minutes") or 0)
        ents = self.tado_cloud_entities()
        if minutes <= 0 or not ents:
            return
        last = self.store.runtime.get("tado_polled")
        if last and now - dt_util.parse_datetime(last) < timedelta(minutes=minutes):
            return
        self.store.runtime["tado_polled"] = now.isoformat()
        self._tado_day()["polls"] += 1
        try:
            await self.hass.services.async_call("homeassistant", "update_entity", {"entity_id": ents[:1]}, blocking=False)
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("SmartHeat: tado refresh failed: %s", err)

    def tado_status(self) -> dict | None:
        ents = self.tado_cloud_entities()
        if not ents:
            return None
        d = self._tado_day()
        budget = self.tado_budget()
        return {"thermostats": len(ents), "writes_today": d["n"], "skipped_today": d["skipped"],
                "polls_today": d["polls"], "budget": budget, "auto_assist": bool(self.store.settings.get("tado_auto_assist")),
                "limited": d["n"] >= budget * 0.7, "poll_minutes": int(self.store.settings.get("tado_poll_minutes") or 0)}

    def _log_presence(self, now: datetime, state: str, detail: str) -> None:
        log = self.store.runtime.setdefault("presence_log", [])
        log.append({"t": now.isoformat(), "state": state, "detail": detail})
        del log[:-30]
        self.store.async_delay_save_runtime()

    def _arrived(self, now: datetime) -> None:
        """Somebody is home again: settings changed on a thermostat while nobody was here
        (late reports, device schedule) are dropped – back to the plan."""
        for area_id, ov in list(self.store.runtime.get("overrides", {}).items()):
            if ov and ov.get("while_away") and ov.get("source") == "device" and not ov.get("boost"):
                self.store.set_override(area_id, None)
                room = self.rooms.get(area_id)
                if room:
                    self.hass.async_create_task(room.async_evaluate())

    def _planned_vacation(self) -> tuple[datetime | None, datetime | None]:
        s = self.store.settings
        start = dt_util.parse_datetime(s["vacation_start"]) if s.get("vacation_start") else None
        end = dt_util.parse_datetime(s["vacation_end"]) if s.get("vacation_end") else None
        return (dt_util.as_local(start) if start else None, dt_util.as_local(end) if end else None)

    def vacation_entity_on(self) -> bool:
        eid = self.store.settings.get("vacation_entity")
        st = self.hass.states.get(eid) if eid else None
        return bool(st and st.state == "on")

    def vacation_info(self, now: datetime | None = None) -> dict | None:
        """Active vacation: {"end": datetime|None, "source": "plan"|"entity"} or None.

        The helper (input_boolean / switch) wins: while it is on, it is vacation.
        If a planned return date lies in the future, SmartHeat still heats up in time for it.
        """
        now = now or dt_util.now()
        start, end = self._planned_vacation()
        planned_end = end if end and end > now else None
        if self.vacation_entity_on():
            return {"end": planned_end, "source": "entity"}
        if start and end and start <= now < end:
            return {"end": end, "source": "plan"}
        return None

    def vacation_until(self, now: datetime | None = None) -> datetime | None:
        """End of the active vacation; open-ended (helper without date) = far future."""
        now = now or dt_util.now()
        info = self.vacation_info(now)
        if not info:
            return None
        return info["end"] or now + timedelta(days=365)

    @callback
    def _track_vacation_entity(self) -> None:
        if self._vac_unsub:
            self._vac_unsub()
            self._vac_unsub = None
        s = self.store.settings
        ids = [e for e in (s.get("vacation_entity"), s.get("season_entity"), s.get("free_day_entity"),
                           s.get("profile_entity")) if e]
        if ids:
            self._vac_unsub = async_track_state_change_event(self.hass, ids, self._on_helper)

    async def _on_helper(self, event) -> None:
        if event.data.get("entity_id") == self.store.settings.get("profile_entity"):
            for room in list(self.rooms.values()):
                await room.async_push_device_schedules()
        if event.data.get("entity_id") == self.store.settings.get("free_day_entity"):
            self._free_checked = None
            await self.async_update_free_days()
        await self._on_person(event)

    # ------------------------------------------------------------- heating season
    def season_active(self) -> bool:
        eid = self.store.settings.get("season_entity")
        st = self.hass.states.get(eid) if eid else None
        if st is None or st.state not in ("on", "off"):
            return True
        return st.state == "on"

    def out_of_season(self) -> bool:
        return not self.season_active() or self.summer_active

    # ------------------------------------------------------------- valve exercise
    def exercise_active(self, now: datetime | None = None) -> bool:
        until = self.store.runtime.get("exercise", {}).get("until")
        if not until:
            return False
        return (now or dt_util.now()) < dt_util.parse_datetime(until)

    def bleed_active(self, now: datetime | None = None) -> bool:
        """Bleeding the radiators: all valves fully open, also in rooms switched off."""
        return self.exercise_active(now) and self.store.runtime.get("exercise", {}).get("reason") == "bleed"

    async def async_start_exercise(self, reason: str = "auto") -> None:
        now = dt_util.now()
        bleed = reason == "bleed"
        minutes = float(self.store.settings["bleed_minutes" if bleed else "valve_exercise_minutes"])
        prev = self.store.runtime.get("exercise", {})
        self.store.runtime["exercise"] = {
            "until": (now + timedelta(minutes=minutes)).isoformat(), "reason": reason,
            # bleeding is not the monthly valve exercise: keep its date
            "last": prev.get("last") if bleed else now.isoformat(),
            **({"bleed_last": now.isoformat()} if bleed else {"bleed_last": prev.get("bleed_last")}),
        }
        self.store.async_delay_save_runtime()
        if bleed:
            self.hass.bus.async_fire(f"{DOMAIN}_event", {"type": "bleed", "area_id": None, "minutes": minutes})
        else:
            self.async_fire_event("valve_exercise", None, minutes=minutes)
        for room in list(self.rooms.values()):
            await room.async_evaluate()
        async_dispatcher_send(self.hass, SIGNAL_HOUSE)

        @callback
        def _done(_now) -> None:
            self.hass.async_create_task(self._tick(None))

        self._unsubs.append(async_call_later(self.hass, minutes * 60 + 5, _done))

    async def async_stop_exercise(self) -> None:
        """End the valve exercise / bleeding early: rooms go back to their plan."""
        ex = self.store.runtime.get("exercise", {})
        if not self.exercise_active():
            return
        ex["until"] = dt_util.now().isoformat()
        self.store.async_delay_save_runtime()
        for room in list(self.rooms.values()):
            await room.async_evaluate()
        async_dispatcher_send(self.hass, SIGNAL_HOUSE)

    def next_exercise(self, now: datetime | None = None) -> datetime | None:
        s = self.store.settings
        if not s["valve_exercise_enabled"]:
            return None
        now = now or dt_util.now()
        h, m = (int(x) for x in s["valve_exercise_time"].split(":"))
        day = max(1, min(28, int(s["valve_exercise_day"])))
        cand = now.replace(day=day, hour=h, minute=m, second=0, microsecond=0)
        last = self.store.runtime.get("exercise", {}).get("last")
        done_this_month = last and dt_util.parse_datetime(last).strftime("%Y%m") == now.strftime("%Y%m")
        if cand <= now and (done_this_month or cand.date() < now.date()):
            year, month = (now.year + 1, 1) if now.month == 12 else (now.year, now.month + 1)
            cand = cand.replace(year=year, month=month)
        return cand

    async def _check_exercise(self, now: datetime) -> None:
        s = self.store.settings
        if not s["valve_exercise_enabled"] or not self.out_of_season() or self.exercise_active(now):
            return
        last = self.store.runtime.get("exercise", {}).get("last")
        last_dt = dt_util.parse_datetime(last) if last else None
        h, m = (int(x) for x in s["valve_exercise_time"].split(":"))
        due_time = now.hour * 60 + now.minute >= h * 60 + m
        due_day = now.day == max(1, min(28, int(s["valve_exercise_day"])))
        overdue = last_dt is None or now - last_dt > timedelta(days=32)
        if due_time and (due_day or overdue) and not (last_dt and now - last_dt < timedelta(days=20)):
            await self.async_start_exercise()

    # ------------------------------------------------------------- profiles
    def active_profile(self) -> str:
        s = self.store.settings
        profiles = s.get("profiles") or ["Normal"]
        eid = s.get("profile_entity")
        st = self.hass.states.get(eid) if eid else None
        if st and st.state in profiles:
            return st.state
        return s.get("active_profile") if s.get("active_profile") in profiles else profiles[0]

    # ------------------------------------------------------------- weather forecast
    async def _forecast(self, weather: str, kind: str) -> list[dict]:
        try:
            resp = await self.hass.services.async_call(
                "weather", "get_forecasts", {"entity_id": weather, "type": kind},
                blocking=True, return_response=True,
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("SmartHeat: keine Wettervorhersage (%s) von %s: %s", kind, weather, err)
            return []
        return list((resp or {}).get(weather, {}).get("forecast", []) or [])

    async def async_update_forecast(self, now: datetime) -> None:
        if self._forecast_at and now - self._forecast_at < timedelta(minutes=60):
            return
        self._forecast_at = now
        weather = self.weather_entity()
        if not weather:
            self.sunny_hours, self.daily_forecast = set(), []
            self.update_outlook(now)
            return
        hourly = await self._forecast(weather, "hourly")
        daily = await self._forecast(weather, "daily")
        local = lambda d: dt_util.as_local(d) if d.tzinfo else d  # noqa: E731
        self.daily_forecast = daily or aggregate_hourly(hourly, local)
        sunny = set()
        if self.store.settings.get("sun_enabled"):
            for f in hourly:
                t = dt_util.parse_datetime(str(f.get("datetime", "")))
                if not t or dt_util.as_local(t).date() != now.date():
                    continue
                cloud = f.get("cloud_coverage")
                cond = f.get("condition")
                if (cloud is not None and cloud <= 40) or cond in ("sunny", "clear", "partlycloudy"):
                    sunny.add(dt_util.as_local(t).hour)
        self.sunny_hours = sunny
        self.update_outlook(now)

    def update_outlook(self, now: datetime) -> None:
        """Oil forecast for the next days + heating season hint."""
        from .energy import litres_per_hdd  # noqa: PLC0415
        s = self.store.settings
        local = lambda d: dt_util.as_local(d) if d.tzinfo else d  # noqa: E731
        lph = litres_per_hdd(self.energy.data.get("days", {})) if s.get("oil_entities") else None
        self.outlook = daily_outlook(self.daily_forecast, float(s["hdd_base"]), lph, now.date(), local)
        self._check_season_hint()

    def season_advice(self) -> str | None:
        s = self.store.settings
        if not s.get("season_hint") or not s.get("season_entity") or self.hass.states.get(s["season_entity"]) is None:
            return None
        return season_advice(self.season_active(), self.outlook, self.outdoor_avg,
                             float(s["season_start_below"]), float(s["season_stop_above"]))

    def _check_season_hint(self) -> None:
        advice = self.season_advice()
        rt = self.store.runtime
        if advice is None:
            rt.pop("season_hint", None)
            return
        if rt.get("season_hint") == advice:
            return
        rt["season_hint"] = advice
        nxt = self.outlook[:3]
        lows = [d["low"] for d in nxt if d["low"] is not None]
        self.async_fire_event("season_hint", None, advice=advice,
                              mean=round(sum(d["mean"] for d in nxt) / len(nxt), 1),
                              low=min(lows) if lows else None)

    def raining(self) -> bool:
        weather = self.weather_entity()
        st = self.hass.states.get(weather) if weather else None
        return bool(st and st.state in WET)

    def _check_rain(self) -> None:
        warned: list = self.store.runtime.setdefault("rain_warned", [])
        if not self.store.settings.get("rain_warning"):
            warned.clear()
            return
        wet = self.raining()
        for area_id, room in list(self.rooms.items()):
            is_open = room._window_raw_open
            if wet and is_open and area_id not in warned:
                warned.append(area_id)
                st = self.hass.states.get(self.weather_entity())
                self.async_fire_event("rain_window", area_id, snow=bool(st and st.state.startswith("snowy")))
            elif area_id in warned and not (wet and is_open):
                warned.remove(area_id)

    def sunny_now(self, now: datetime) -> bool:
        """Sunny day and we are in the sunny part of it (10–16 h, at least 3 sunny hours)."""
        midday = {h for h in self.sunny_hours if 10 <= h < 16}
        return len(midday) >= 3 and 10 <= now.hour < 16 and now.hour in self.sunny_hours

    # ------------------------------------------------------------- floors & balance
    def floors(self) -> list[dict]:
        try:
            from homeassistant.helpers import floor_registry as fr  # noqa: PLC0415
            freg = fr.async_get(self.hass)
            floors = {f.floor_id: f for f in freg.async_list_floors()}
        except ImportError:
            floors = {}
        areas = ar.async_get(self.hass)
        out: dict = {}
        for area_id in self.rooms:
            a = areas.async_get_area(area_id)
            fid = getattr(a, "floor_id", None) if a else None
            f = floors.get(fid)
            out.setdefault(fid, {"floor_id": fid, "name": f.name if f else "Ohne Etage",
                                 "level": getattr(f, "level", None) if f else 999, "rooms": []})["rooms"].append(area_id)
        return sorted(out.values(), key=lambda x: (x["level"] if x["level"] is not None else 500, x["name"]))

    def slow_rooms(self) -> list[dict]:
        """Rooms that warm up much slower than the others (hint for hydraulic balancing)."""
        learned = {a: r.heat_rate()[0] for a, r in self.rooms.items() if r.heat_rate()[1]}
        if len(learned) < 3:
            return []
        values = sorted(learned.values())
        median = values[len(values) // 2]
        return [{"area_id": a, "rate": round(v, 2), "median": round(median, 2)}
                for a, v in learned.items() if v < 0.5 * median]

    # ------------------------------------------------------------- weekly report
    def weekly_report_text(self) -> str:
        from homeassistant.helpers import area_registry as _ar  # noqa: PLC0415
        lines, total = [], 0
        for area_id, room in self.rooms.items():
            days = room.last_days(7)
            heat = sum(d["heating"] for d in days)
            win = sum(d["window"] for d in days)
            total += heat
            area = _ar.async_get(self.hass).async_get_area(area_id)
            name = area.name if area else area_id
            lines.append(f"{name}: {heat // 60} h {heat % 60:02d} min geheizt, Fenster {win} min offen")
        problems = sum(len(r.health) for r in self.rooms.values())
        head = f"Letzte 7 Tage: {total // 60} h {total % 60:02d} min Heizzeit im ganzen Haus."
        tail = f" {problems} Sensor-Problem(e) offen – Details im Heizungs-Panel." if problems else " Alle Sensoren arbeiten."
        energy = []
        if self.store.settings.get("oil_entities"):
            st = self.energy.status()
            week = sum(d.get("oil", 0.0) for k, d in sorted(self.energy.data.get("days", {}).items())[-7:])
            energy.append(f"Heizöl: {round(week)} l in 7 Tagen, noch {round(st['level'] or 0)} l im Tank.")
            if st.get("forecast_litres") is not None:
                energy.append(f"Laut Wettervorhersage kommende {st['forecast_days']} Tage etwa {round(st['forecast_litres'])} l.")
        return head + "\n" + "\n".join(lines) + "\n" + "".join(e + "\n" for e in energy) + tail.strip()

    def _check_weekly_report(self, now: datetime) -> None:
        s = self.store.settings
        if not any("weekly_report" in t.get("events", []) for t in s.get("notify_targets", [])):
            return
        days = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
        if days[now.weekday()] != s.get("weekly_report_day", "sun"):
            return
        h, m = (int(x) for x in s.get("weekly_report_time", "18:00").split(":"))
        if now.hour * 60 + now.minute < h * 60 + m:
            return
        if self.store.runtime.get("weekly_report_sent") == now.date().isoformat():
            return
        self.store.runtime["weekly_report_sent"] = now.date().isoformat()
        self.store.async_delay_save_runtime()
        self.async_fire_event("weekly_report", None, text=self.weekly_report_text())

    # ------------------------------------------------------------- free days
    async def async_update_free_days(self) -> None:
        s = self.store.settings
        eid = s.get("free_day_entity")
        now = dt_util.now()
        if self._free_checked and now - self._free_checked < timedelta(minutes=30) and self._free_checked.date() == now.date():
            return
        self._free_checked = now
        free: dict = {}
        if eid.startswith("binary_sensor.") if eid else False:
            st = self.hass.states.get(eid)
            if st and st.state == "off":
                free[now.date()] = "kein Arbeitstag"
        elif eid and eid.startswith("calendar."):
            start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            try:
                resp = await self.hass.services.async_call(
                    "calendar", "get_events",
                    {"entity_id": eid, "start_date_time": start.isoformat(),
                     "end_date_time": (start + timedelta(days=3)).isoformat()},
                    blocking=True, return_response=True,
                )
            except Exception as err:  # noqa: BLE001
                _LOGGER.warning("SmartHeat: Kalender %s nicht lesbar: %s", eid, err)
                resp = {}
            words = [w.strip().lower() for w in s.get("free_day_keywords", "").split(",") if w.strip()]
            for ev in (resp or {}).get(eid, {}).get("events", []):
                summary = str(ev.get("summary", ""))
                ev_start, ev_end = str(ev.get("start", "")), str(ev.get("end", ""))
                all_day = len(ev_start) == 10
                if words and not any(w in summary.lower() for w in words):
                    continue
                if not words and not all_day:
                    continue
                d0 = dt_util.parse_date(ev_start[:10])
                d1 = dt_util.parse_date(ev_end[:10]) if all_day else d0 + timedelta(days=1)
                d = d0
                while d and d1 and d < d1:
                    free[d] = summary or "freier Tag"
                    d += timedelta(days=1)
        profile = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"].index(s.get("free_day_profile") or "sun")
        self.free_days = free
        self.day_remap = {d: profile for d in free}

    # ------------------------------------------------------------- outdoor
    def _read(self, entity_id: str, attr: str | None = None) -> float | None:
        st = self.hass.states.get(entity_id) if entity_id else None
        if st is None or st.state in ("unavailable", "unknown"):
            return None
        try:
            return float(st.attributes.get(attr) if attr else st.state)
        except (TypeError, ValueError):
            return None

    def weather_entity(self) -> str | None:
        configured = self.store.settings.get("weather_entity")
        if configured:
            return configured
        ids = sorted(self.hass.states.async_entity_ids("weather"))
        return ids[0] if ids else None

    @callback
    def update_outdoor(self) -> None:
        s = self.store.settings
        weather = self.weather_entity()
        temp = self._read(s.get("outdoor_temp_entity"))
        source = s.get("outdoor_temp_entity") if temp is not None else None
        if temp is None and self.boiler.found:
            # outdoor sensor of the boiler control (CAN bus) – a real local sensor, before the forecast
            temp = self.boiler.num("aussen") if self.boiler.online() else None
            source = self.boiler.ents.get("aussen") if temp is not None else None
        if temp is None and weather:
            temp = self._read(weather, "temperature")
            source = weather if temp is not None else None
        hum = self._read(s.get("outdoor_humidity_entity"))
        if hum is None and weather:
            hum = self._read(weather, "humidity")
        self.outdoor_temp, self.outdoor_humidity, self.outdoor_source = temp, hum, source
        if temp is None:
            return
        # ~2 h exponential smoothing for summer switch-off (called every minute)
        self.outdoor_avg = temp if self.outdoor_avg is None else self.outdoor_avg + (temp - self.outdoor_avg) / 120
        self.store.runtime["outdoor_avg"] = round(self.outdoor_avg, 2)
        limit = float(s["summer_temp"])
        if not s["summer_enabled"]:
            self.summer_active = False
        elif self.summer_active and self.outdoor_avg < limit - 1:
            self.summer_active = False
        elif not self.summer_active and self.outdoor_avg >= limit:
            self.summer_active = True

    @property
    def cold_boost(self) -> float:
        s = self.store.settings
        if not s["cold_boost_enabled"] or self.outdoor_temp is None:
            return 0.0
        return float(s["cold_boost_delta"]) if self.outdoor_temp <= float(s["cold_boost_below"]) else 0.0

    def house_status(self) -> dict:
        rooms = [r.status() for r in self.rooms.values()]
        temps = [r["current_temperature"] for r in rooms if r["current_temperature"] is not None]
        return {
            "outdoor_temp": self.outdoor_temp,
            "outdoor_humidity": self.outdoor_humidity,
            "outdoor_source": self.outdoor_source,
            "outdoor_avg": round(self.outdoor_avg, 1) if self.outdoor_avg is not None else None,
            "summer_active": self.summer_active,
            "cold_boost": self.cold_boost,
            "rooms_heating": sum(1 for r in rooms if r["heating"]),
            "avg_temperature": round(sum(temps) / len(temps), 1) if temps else None,
            # time in which at least one room heated (not the sum over all rooms)
            "heating_minutes_today": round(self.energy.data.get("days", {}).get(dt_util.now().date().isoformat(), {})
                                           .get("house_heat_min", 0)),
            "room_heating_minutes_today": sum(r["today"]["heating"] for r in rooms),
            "ventilate": [r["area_id"] for r in rooms if r["ventilation"] and r["ventilation"]["recommended"]],
            "presence": self.presence if self.store.settings["presence_enabled"] else None,
            "presence_log": list(self.store.runtime.get("presence_log", []))[-15:],
            "away_since": self._away_since.isoformat() if self._away_since else None,
            "returning": (
                {"name": self.returning.name, "distance": round(self.returning.distance, 1),
                 "eta": round(self.returning.eta_minutes) if self.returning.eta_minutes else None}
                if self.returning else None
            ),
            "season_active": self.season_active(),
            "boiler": self.boiler.status(),
            "out_of_season": self.out_of_season(),
            "exercise_active": self.exercise_active(),
            "exercise_reason": self.store.runtime.get("exercise", {}).get("reason") if self.exercise_active() else None,
            "exercise_until": self.store.runtime.get("exercise", {}).get("until") if self.exercise_active() else None,
            "bleed_last": self.store.runtime.get("exercise", {}).get("bleed_last"),
            "exercise_last": self.store.runtime.get("exercise", {}).get("last"),
            "exercise_next": (n.isoformat() if (n := self.next_exercise()) else None),
            "free_today": self.free_days.get(dt_util.now().date()),
            "problems": sum(len(r.health) for r in self.rooms.values()) + sum(1 for r in self.rooms.values() if r.no_heat),
            "profile": self.active_profile(),
            "profiles": self.store.settings.get("profiles") or ["Normal"],
            "sunny_today": sorted(self.sunny_hours),
            "outlook": self.outlook,
            "tado": self.tado_status(),
            "ac": self.ac.status() if self.store.settings.get("ac_units") else None,
            "guest_until": (g.isoformat() if (g := self.guest_until()) and g.year - dt_util.now().year < 1 else
                            ("helper" if g else None)),
            "links": self.links,
            "link_conflicts": self.link_conflicts(),
            "season_advice": self.season_advice(),
            "raining": self.raining(),
            "rain_rooms": list(self.store.runtime.get("rain_warned", [])),
            "floors": self.floors(),
            "slow_rooms": self.slow_rooms(),
            "energy": self.energy.status(),
            "pv": self.pv.status(),
            "storage": self.storage.status(),
            "free_days": {d.isoformat(): r for d, r in self.free_days.items()},
            "vacation": (
                {"end": vi["end"].isoformat() if vi["end"] else None, "source": vi["source"]}
                if (vi := self.vacation_info()) else None
            ),
            "vacation_until": (v.isoformat() if (v := self.vacation_until()) else None),
            "persons": [
                {"entity_id": p, "name": st.name, "home": st.state == "home", "state": st.state}
                for p in self.persons() if (st := self.hass.states.get(p))
            ],
            "mould": [r["area_id"] for r in rooms if r["mould"] and r["mould"]["level"] == "high"],
        }

    async def async_start(self) -> None:
        await self.store.async_load()
        self.whats_new = await self.hass.async_add_executor_job(_read_whats_new)
        await self.async_update_free_days()
        self.outdoor_avg = self.store.runtime.get("outdoor_avg")
        self.update_outdoor()
        areas = {a.id for a in ar.async_get(self.hass).async_list_areas()}
        for area_id in list(self.store.rooms):
            if area_id not in areas:
                _LOGGER.warning("SmartHeat: Raum %s existiert in HA nicht mehr", area_id)
            await self._start_room(area_id)
        self._unsubs.append(
            async_track_time_interval(self.hass, self._tick, timedelta(seconds=60))
        )
        self._track_vacation_entity()
        persons = self.hass.states.async_entity_ids("person")
        if persons:
            self._unsubs.append(async_track_state_change_event(self.hass, persons, self._on_person))
        self._unsubs.append(self.hass.bus.async_listen("mobile_app_notification_action", self._on_notify_action))
        self._track_ac_units()
        self.update_presence()
        await self._watch_z2m()

    # ---- Zigbee2MQTT: every message of a device counts as a sign of life
    # (Home Assistant does not record unchanged values again, so a thermostat at a steady
    # temperature looked silent although it answered every request)
    @callback
    def z2m_message(self, topic: str) -> None:
        base = str(self.store.settings.get("z2m_base_topic") or "zigbee2mqtt").rstrip("/") + "/"
        if not topic.startswith(base):
            return
        name = topic[len(base):]
        if not name or name.startswith("bridge") or name.rsplit("/", 1)[-1] in ("set", "get", "availability"):
            return
        self.z2m_seen[name] = dt_util.utcnow()

    async def _watch_z2m(self) -> None:
        self.z2m_seen = getattr(self, "z2m_seen", {})
        if "mqtt" not in self.hass.config.components:
            return
        try:
            from homeassistant.components import mqtt  # noqa: PLC0415
            base = str(self.store.settings.get("z2m_base_topic") or "zigbee2mqtt").rstrip("/")

            @callback
            def _msg(msg) -> None:
                self.z2m_message(msg.topic)

            self._unsubs.append(await mqtt.async_subscribe(self.hass, f"{base}/#", _msg, qos=0))
        except Exception as err:  # noqa: BLE001 - only a better sign of life
            _LOGGER.debug("SmartHeat: no Zigbee2MQTT watch: %s", err)

    async def async_stop(self) -> None:
        if getattr(self, "_ac_unsub", None):
            self._ac_unsub()
            self._ac_unsub = None
        if self._vac_unsub:
            self._vac_unsub()
            self._vac_unsub = None
        for unsub in self._unsubs:
            unsub()
        for room in self.rooms.values():
            await room.async_stop()
        self.rooms.clear()

    async def _start_room(self, area_id: str) -> None:
        room = RoomController(self.hass, self, area_id)
        self.rooms[area_id] = room
        await room.async_start()

    async def _tick(self, _now) -> None:
        """Runs every minute."""
        now = dt_util.now()
        self.update_outdoor()
        self.update_presence()
        await self.async_update_free_days()          # cached, refreshes every 30 minutes
        await self.async_update_forecast(now)        # cached, refreshes every 60 minutes
        await self._check_exercise(now)
        await self.pv.async_tick(now)
        await self.ac.async_tick(now)
        self.energy.tick(now, self.pv.rod_on(), bool(self.store.runtime.get("rod_by_pv")) and self.pv.rod_on(),
                         sum(1 for c in self.pv.state.on if c.startswith("ac:")))
        for room in list(self.rooms.values()):
            await room.async_tick()
        self._check_rain()
        await self._tado_poll(now)
        self._check_weekly_report(now)
        await self.notifier.async_flush()
        async_dispatcher_send(self.hass, SIGNAL_HOUSE)

    async def async_save_room(self, area_id: str, cfg: dict, push_schedule: bool = True) -> RoomController:
        is_new = area_id not in self.store.rooms
        self.store.rooms[area_id] = cfg
        await self.store.async_save()
        if area_id in self.rooms:
            await self.rooms[area_id].async_stop()
        await self._start_room(area_id)
        if is_new:
            async_dispatcher_send(self.hass, SIGNAL_ROOMS_CHANGED, area_id)
        if push_schedule:
            await self.rooms[area_id].async_push_device_schedules()
        return self.rooms[area_id]

    async def async_delete_room(self, area_id: str) -> None:
        if area_id in self.rooms:
            await self.rooms.pop(area_id).async_stop()
        self.store.rooms.pop(area_id, None)
        self.store.set_override(area_id, None)
        await self.store.async_save()
        async_dispatcher_send(self.hass, SIGNAL_ROOMS_CHANGED, area_id)

    async def async_save_settings(self, settings: dict) -> None:
        old_profile = self.active_profile()
        self.store.settings.update(settings)
        self._forecast_at = None
        await self.store.async_save()
        self.update_outdoor()
        self._track_vacation_entity()
        if "ac_units" in settings:
            self._track_ac_units()
        self._free_checked = None
        await self.async_update_free_days()
        self.update_presence()
        await self.async_update_forecast(dt_util.now())
        profile_changed = self.active_profile() != old_profile
        for room in self.rooms.values():
            await room.async_evaluate()
            if profile_changed:
                await room.async_push_device_schedules()

    @callback
    def async_fire_event(self, kind: str, area_id: str | None, **data) -> None:
        """Event on the HA bus (for own automations) + push notification."""
        self.hass.bus.async_fire(f"{DOMAIN}_event", {"type": kind, "area_id": area_id, **data})
        self.hass.async_create_task(self.notifier.async_handle(kind, area_id, data))
        if kind == "window_closed":
            self.hass.async_create_task(
                self.notifier.async_clear(["window_long", "ventilation_done", "ventilation_recommended", "rain_window"], area_id)
            )

    def notification_resolved(self, kind: str, area_id: str | None, data: dict) -> bool:
        """Is the reason for a queued notification gone?"""
        room = self.rooms.get(area_id) if area_id else None
        if area_id and room is None:
            return True
        eid = data.get("entity_id")
        if kind in ("window_long", "ventilation_done"):
            return not room._window_raw_open
        if kind == "window_drop":
            return not room.drop_active()
        if kind == "ventilation_recommended":
            return not (room.advice and room.advice.recommended)
        if kind == "mould_risk":
            return not (room.mould and room.mould.level == "high")
        if kind == "sensor_problem":
            return eid not in room.health
        if kind == "no_heat":
            return room.no_heat is None
        if kind == "wood_refill":
            # wood was added (stove heats again, no reminder any more); the oil burner taking over does not count
            return bool(self.boiler.found and self.boiler.wood_on() and not self.boiler.on("holz_nachlegen"))
        if kind == "thermostat_silent":
            return not room.link_problem(eid)
        if kind == "valve_problem":
            return not room.valve_alarm(eid)
        if kind == "offline":
            st = self.hass.states.get(eid)
            return bool(st and st.state not in ("unavailable", "unknown"))
        if kind == "battery_low":
            b = room._battery(eid)
            return b is None or b > float(self.store.settings["battery_low"])
        if kind == "push_failed":
            p = self.store.runtime.get("device_push", {}).get(eid, {})
            return p.get("status") in ("confirmed", "sent")
        if kind == "valve_exercise":
            return not self.exercise_active()
        if kind == "oil_low":
            return self.energy.data.get("warned") is None
        if kind == "oil_mismatch":
            return (self.energy.data.get("oil_check") or {}).get("state") != "mismatch"
        if kind == "boiler_mixer":
            return not self.boiler.on("mischer_alarm")
        if kind == "boiler_offline":
            return self.boiler.online()
        if kind == "boiler_error":
            return self.boiler.status().get("error") is None
        if kind == "hot_water_low":
            return not self.storage.data.get("low_warned")
        if kind == "legionella_due":
            return not self.storage.legionella_due()
        if kind == "rain_window":
            return not (room._window_raw_open and self.raining())
        if kind == "season_hint":
            return self.season_advice() != data.get("advice")
        return False

    async def _on_person(self, _event) -> None:
        self.update_presence()
        await self.notifier.async_flush()
        for room in list(self.rooms.values()):
            await room.async_evaluate()


def _read_whats_new() -> dict | None:
    """First section of CHANGELOG.md: {"version", "items"}."""
    try:
        text = (Path(__file__).parent / "CHANGELOG.md").read_text(encoding="utf-8")
    except OSError:
        return None
    m = re.search(r"^## (\S+)\s*\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    if not m:
        return None
    items = [line[2:].strip() for line in m.group(2).splitlines() if line.startswith("- ")]
    return {"version": m.group(1), "items": items}


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    manager = SmartHeatManager(hass, entry)
    hass.data.setdefault(DOMAIN, {})["manager"] = manager
    await manager.async_start()

    if not hass.data[DOMAIN].get("static_registered"):
        await hass.http.async_register_static_paths([
            StaticPathConfig(STATIC_URL, str(Path(__file__).parent / "frontend"), cache_headers=False)
        ])
        async_register_websocket(hass)
        _register_services(hass)
        from .assist import async_setup_assist  # noqa: PLC0415
        try:
            hass.data[DOMAIN]["assist"] = await async_setup_assist(hass)
        except Exception as err:  # noqa: BLE001
            hass.data[DOMAIN]["assist"] = f"Fehler: {err}"
        frontend.add_extra_js_url(hass, f"{STATIC_URL}/smartheat-card.js?v={_file_version('smartheat-card.js')}")
        hass.data[DOMAIN]["static_registered"] = True

    version = entry.version if hasattr(entry, "version") else 1
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL,
        webcomponent_name="smartheat-panel",
        module_url=f"{STATIC_URL}/{PANEL_JS}?v={_file_version()}",
        sidebar_title="Heizung",
        sidebar_icon="mdi:radiator",
        require_admin=False,
        config={"version": version},
    )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


def _register_services(hass: HomeAssistant) -> None:
    """Actions for own automations, e.g. a boost button or the vacation helper."""
    import voluptuous as vol  # noqa: PLC0415
    from homeassistant.exceptions import ServiceValidationError  # noqa: PLC0415
    from homeassistant.helpers import config_validation as cv  # noqa: PLC0415

    def _rooms(call):
        m = hass.data[DOMAIN].get("manager")
        areas = call.data.get("area") or []
        areas = [areas] if isinstance(areas, str) else list(areas)
        floors = call.data.get("floor") or []
        floors = [floors] if isinstance(floors, str) else list(floors)
        if floors and m:
            for f in m.floors():
                if f["floor_id"] in floors:
                    areas += f["rooms"]
        rooms = [m.rooms[a] for a in dict.fromkeys(areas) if m and a in m.rooms]
        if not rooms:
            raise ServiceValidationError("Keiner der gewählten Räume ist in SmartHeat eingerichtet.")
        return rooms

    async def boost(call):
        for room in _rooms(call):
            await room.async_boost(call.data.get("temperature"), call.data.get("minutes"))

    async def reset(call):
        for room in _rooms(call):
            await room.async_clear_override()

    async def vacation_start(call):
        m = hass.data[DOMAIN]["manager"]
        end = call.data.get("end")
        settings = {"vacation_start": dt_util.now().isoformat(),
                    "vacation_end": dt_util.as_local(end).isoformat() if end else (dt_util.now() + timedelta(days=365)).isoformat()}
        if call.data.get("temperature") is not None:
            settings["vacation_temp"] = float(call.data["temperature"])
        await m.async_save_settings(settings)

    async def valve_exercise(call):
        await hass.data[DOMAIN]["manager"].async_start_exercise("manual")

    async def vacation_stop(call):
        await hass.data[DOMAIN]["manager"].async_save_settings({"vacation_start": "", "vacation_end": ""})

    area = vol.Any(cv.string, [cv.string])
    hass.services.async_register(DOMAIN, "boost", boost, vol.Schema({
        vol.Optional("area"): area, vol.Optional("floor"): area,
        vol.Optional("temperature"): vol.Coerce(float), vol.Optional("minutes"): vol.Coerce(int)}))
    hass.services.async_register(DOMAIN, "reset", reset, vol.Schema({vol.Optional("area"): area, vol.Optional("floor"): area}))

    async def set_profile(call):
        m = hass.data[DOMAIN]["manager"]
        name = str(call.data["profile"])
        if name not in (m.store.settings.get("profiles") or ["Normal"]):
            raise ServiceValidationError(f"Heizprofil „{name}“ gibt es nicht.")
        await m.async_save_settings({"active_profile": name})

    hass.services.async_register(DOMAIN, "set_profile", set_profile, vol.Schema({vol.Required("profile"): cv.string}))
    hass.services.async_register(DOMAIN, "vacation_start", vacation_start, vol.Schema({
        vol.Optional("end"): cv.datetime, vol.Optional("temperature"): vol.Coerce(float)}))
    hass.services.async_register(DOMAIN, "vacation_stop", vacation_stop, vol.Schema({}))
    hass.services.async_register(DOMAIN, "valve_exercise", valve_exercise, vol.Schema({}))

    async def bleed(call):
        m = hass.data[DOMAIN]["manager"]
        if call.data.get("stop"):
            await m.async_stop_exercise()
        else:
            await m.async_start_exercise("bleed")

    hass.services.async_register(DOMAIN, "bleed", bleed, vol.Schema({vol.Optional("stop", default=False): cv.boolean}))

    async def guest_mode(call):
        await hass.data[DOMAIN]["manager"].async_set_guest(call.data.get("hours", -1))

    hass.services.async_register(DOMAIN, "guest_mode", guest_mode, vol.Schema({vol.Optional("hours"): vol.Coerce(float)}))


def _file_version(name: str = PANEL_JS) -> str:
    path = Path(__file__).parent / "frontend" / name
    try:
        return str(int(path.stat().st_mtime))
    except OSError:
        return "0"


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    manager: SmartHeatManager = hass.data[DOMAIN].pop("manager")
    await manager.async_stop()
    frontend.async_remove_panel(hass, PANEL_URL)
    return ok
