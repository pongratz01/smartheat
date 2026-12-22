"""Room controller: evaluates one room and drives its thermostats."""
from __future__ import annotations

from dataclasses import replace

import asyncio
import json
from collections import deque
import logging
from datetime import datetime, timedelta
from statistics import mean
from typing import TYPE_CHECKING

from homeassistant.const import STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
from homeassistant.util import dt as dt_util

from .climate_calc import absolute_humidity, airing_check, comfort_word, mould_risk, ventilation_advice
from .const import (
    BACKUP_KINDS,
    DEFAULT_HEAT_RATE,
    DEFAULT_NIGHT,
    KIND_SONOFF,
    KIND_TADO,
    SIGNAL_UPDATE,
)
from .device_schedule import payload_confirmed, sonoff_legacy_payload, to_aqara_e1, to_sonoff_trvzb
from .overshoot import brake_setpoint, brake_wanted, learned_lead, observe, update_lead
from .engine import Decision, RoomInputs, decide
from .health import ROLE_LABEL, Issue, check as health_check, device_last_seen, last_seen_iso
from .helpers import area_entities, entity_device_id
from .links import neighbours
from .schedule import default_schedule, scheduled_state

if TYPE_CHECKING:
    from . import SmartHeatManager

_LOGGER = logging.getLogger(__name__)
OWN_WRITE_GRACE = timedelta(seconds=30)
TEMP_HOLD = timedelta(minutes=90)          # keep the last room value through short sensor outages
EXT_VALUE_DELAY = 15                       # s between "use external sensor" and the first value
EXT_KEEPALIVE = timedelta(minutes=10)      # Aqara E1 falls back to its own sensor after ~2 h silence
EXT_IGNORED_AFTER = timedelta(minutes=20)  # device shows something else than we sent -> start over
# Zigbee thermostats (Aqara E1) sometimes report an older setpoint minutes later.
# A value SmartHeat itself sent within this time is never a manual change.
ECHO_WINDOW = timedelta(minutes=20)
# after "back to plan" the device needs a moment to take the new value
CLEAR_GRACE = timedelta(minutes=3)
VERIFY_TIMEOUT = 60


def default_room(area_id: str) -> dict:
    return {
        "area_id": area_id,
        "enabled": True,
        "mode": "auto",
        "thermostats": [],
        "window_sensors": None,        # None = automatic from area
        "temperature_sensors": None,   # None = automatic from area
        "humidity_sensors": None,
        "window_open_delay": None,     # None = global default
        "window_close_delay": None,
        "window_action": "off",
        "schedule": default_schedule(),
        "night_setback": dict(DEFAULT_NIGHT),
        "humidity_max": None,          # None = global default
        "use_presence": True,          # lower when nobody is home
        "window_drop_detect": False,   # detect open windows by a sudden temperature drop
        "co2_sensors": None,           # None = automatic from area
        "ac_entity": None,             # air conditioner (climate) used with solar surplus
        "ac_pv": True,
        "ac_power": None,
        "sunny": False,                # south-facing: a bit lower on sunny days
        "profiles": {},                # profile name -> schedule (Normal = "schedule")
        "overshoot_protect": True,     # close the valve early (learned after-heating)
        "max_temp": None,              # never warmer than this (manual, boost, sun …)
        "base_heat": False,            # uncontrolled heat (e.g. floor heating running 24 h)
    }


MODE_DE = {"heat": "Heizen", "auto": "Automatik", "off": "Aus", "cool": "Kühlen", "heat_cool": "Heizen/Kühlen"}


def _same_mode(actual: str | None, wanted: str | None, kind: str | None = None) -> bool:
    """'auto' and 'heat' both heat to the set temperature – a Sonoff with its own
    schedule switches between them by itself, that is no difference.
    Not for tado: there 'auto' means "follows the tado app schedule"."""
    if actual == wanted:
        return True
    if kind in (KIND_TADO, "tado_local"):
        return False
    return {actual, wanted} <= {"auto", "heat"}


class ThermostatState:
    """What SmartHeat last sent to one thermostat."""

    def __init__(self) -> None:
        self.hvac: str | None = None
        self.temp: float | None = None
        self.sent_at: datetime | None = None
        self.pending_handle = None
        self.mismatch_since: datetime | None = None
        self.recent: list[tuple[datetime, float]] = []   # values SmartHeat sent lately
        self.auto_tries = 0                               # Sonoff refused "auto" this often

    def remember(self, now: datetime, temp: float | None) -> None:
        if temp is not None:
            self.recent.append((now, float(temp)))
        self.recent = [(t, v) for t, v in self.recent if now - t < ECHO_WINDOW][-20:]

    def sent_recently(self, now: datetime, temp: float) -> bool:
        return any(now - t < ECHO_WINDOW and abs(v - temp) < 0.05 for t, v in self.recent)


class RoomController:
    def __init__(self, hass: HomeAssistant, manager: SmartHeatManager, area_id: str) -> None:
        self.hass = hass
        self.manager = manager
        self.area_id = area_id
        self._unsubs: list = []
        self._window_timer = None
        self._window_raw_open = False
        self._raw_open_since: datetime | None = None
        self.window_open = False           # effective (after delay)
        self.window_open_since: datetime | None = None
        self.decision: Decision | None = None
        self.scheduled = None
        self.tstates: dict[str, ThermostatState] = {}
        self.window_entities: list[str] = []
        self.temp_entities: list[str] = []
        self.humidity_entities: list[str] = []
        self.co2_entities: list[str] = []
        self._calib_at: dict[str, datetime] = {}
        self.last_error: str | None = None
        self.mould = None
        self.advice = None
        self._inferred: dict[str, bool] = {}
        self._window_long_sent = False
        self._no_manual_until: datetime | None = None
        self.window_from: str | None = None    # area whose open window pauses this room
        self._idle_since: datetime | None = None
        self._brake = False                 # valve closed early (learned after-heating)
        self._cycle = None                  # overshoot observation
        self._offline_since: dict[str, datetime] = {}
        self._offline_sent: set[str] = set()
        self._battery_sent: set[str] = set()
        self._temp_hist: deque = deque(maxlen=120)
        self.health: dict[str, Issue] = {}
        self._ext_timers: dict = {}
        self._noheat: dict | None = None
        self.no_heat: dict | None = None
        self._links: dict[str, dict] = {}            # thermostats that do not answer
        self._valve: dict[str, dict] = {}            # thermostats reporting a valve problem (Aqara)
        self._vd_next: dict[str, datetime] = {}      # next check of the Aqara valve detection switch
        self._comp: dict[str, dict] = {}             # setpoint compensation: thermostat reads warmer than room
        self._drop_until: datetime | None = None
        self._drop_ignore_until: datetime | None = None
        self._episode: dict | None = None
        self._last_vent_event: datetime | None = None
        self._airing: dict | None = None             # window open: airing session
        self._rec_since: datetime | None = None      # recommendation holding since
        rest = manager.store.runtime.get("vent_rest", {}).get(area_id)
        self._vent_rest_until: datetime | None = dt_util.parse_datetime(rest) if rest else None
        self._aired_notified = False

    # ------------------------------------------------------------------ config
    @property
    def cfg(self) -> dict:
        return self.manager.store.rooms[self.area_id]

    @property
    def settings(self) -> dict:
        return self.manager.store.settings

    @property
    def thermostat_ids(self) -> list[str]:
        return [t["entity_id"] for t in self.cfg.get("thermostats", [])]

    def _setting(self, key: str):
        value = self.cfg.get(key)
        return self.settings[key] if value is None else value

    @property
    def schedule(self) -> dict:
        """Heating times of the active profile (falls back to the normal schedule)."""
        name = self.manager.active_profile()
        return (self.cfg.get("profiles") or {}).get(name) or self.cfg["schedule"]

    @property
    def override(self) -> dict | None:
        return self.manager.store.runtime.get("overrides", {}).get(self.area_id)

    # --------------------------------------------------------------- lifecycle
    async def async_start(self) -> None:
        self._resolve_entities()
        tracked = set(self.thermostat_ids) | set(self.window_entities) | set(self.temp_entities) | set(self.humidity_entities) | set(self.co2_entities)
        if tracked:
            self._unsubs.append(
                async_track_state_change_event(self.hass, list(tracked), self._on_state_change)
            )
        self._window_raw_open = self._any_window_open()
        self._raw_open_since = dt_util.now() if self._window_raw_open else None
        # After a restart an already open window counts as open immediately.
        self.window_open = self._window_raw_open
        if self.window_open:
            self.window_open_since = dt_util.now()
        self._check_drop()
        await self.async_evaluate()

    async def async_stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        if self._window_timer:
            self._window_timer()
            self._window_timer = None
        for cancel in self._ext_timers.values():
            cancel()
        self._ext_timers.clear()
        for ts in self.tstates.values():
            if ts.pending_handle:
                ts.pending_handle()

    def _resolve_entities(self) -> None:
        thermo_devices = {d for d in (entity_device_id(self.hass, e) for e in self.thermostat_ids) if d}
        cfg = self.cfg
        self.window_entities = (
            cfg["window_sensors"] if cfg.get("window_sensors") is not None
            else area_entities(self.hass, self.area_id, "windows", set())
        )
        self.temp_entities = (
            cfg["temperature_sensors"] if cfg.get("temperature_sensors") is not None
            else area_entities(self.hass, self.area_id, "temperature", thermo_devices)
        )
        self.humidity_entities = (
            cfg["humidity_sensors"] if cfg.get("humidity_sensors") is not None
            else area_entities(self.hass, self.area_id, "humidity", set())
        )
        self.co2_entities = (
            cfg["co2_sensors"] if cfg.get("co2_sensors") is not None
            else area_entities(self.hass, self.area_id, "co2", set())
        )

    # ------------------------------------------------------------- measurements
    def _numeric(self, entity_ids: list[str], attr: str | None = None) -> float | None:
        values = []
        for eid in entity_ids:
            st = self.hass.states.get(eid)
            if not st or st.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                continue
            raw = st.attributes.get(attr) if attr else st.state
            try:
                values.append(float(raw))
            except (TypeError, ValueError):
                continue
        return round(mean(values), 1) if values else None

    def _healthy(self, entity_ids: list[str]) -> list[str]:
        """Sensors without a problem that would falsify the regulation."""
        bad = {e for e, i in getattr(self, "health", {}).items() if i.kind in ("unavailable", "stale", "implausible")}
        return [e for e in entity_ids if e not in bad]

    def _sensor_now(self) -> float | None:
        """Live value of the room's own (healthy) temperature sensors."""
        return self._numeric(self._healthy(self.temp_entities))

    def room_temperature_source(self) -> tuple[float | None, str | None]:
        """(room temperature, source): "sensor" live, "held" last good value (sensor briefly
        gone – cloud hiccup, restart), "linked" openly connected rooms, else (None, None).
        The thermostat's own value next to the radiator is only the very last resort."""
        now = dt_util.now()
        memo = self.manager.store.runtime.setdefault("room_temp", {})
        value = self._sensor_now()
        if value is not None:
            last = memo.get(self.area_id)
            at = dt_util.parse_datetime(last["at"]) if last and last.get("at") else None
            if not last or last.get("v") != value or at is None or now - at > timedelta(minutes=5):
                memo[self.area_id] = {"v": value, "at": now.isoformat()}
            return value, "sensor"
        if not self.temp_entities:
            return None, None
        # hold only through real gaps (unavailable after a restart, cloud hiccup) – a sensor that
        # health already judged stale/implausible is not trusted any longer
        gone = all((st := self.hass.states.get(e)) is None or st.state in (STATE_UNAVAILABLE, STATE_UNKNOWN)
                   for e in self.temp_entities)
        last = memo.get(self.area_id)
        at = dt_util.parse_datetime(last["at"]) if last and last.get("at") else None
        if gone and at is not None and now - at <= TEMP_HOLD:
            return last["v"], "held"
        vals = []
        for link in neighbours(self.area_id, self.manager.links):
            other = self.manager.rooms.get(link["other"]) if link["kind"] == "open" else None
            if other is not None and (v := other._sensor_now()) is not None:
                vals.append(v)
        if vals:
            return round(mean(vals), 1), "linked"
        return None, None

    @property
    def room_sensor_temperature(self) -> float | None:
        return self.room_temperature_source()[0]

    @property
    def current_temperature(self) -> float | None:
        return self.room_sensor_temperature or self._numeric(self.thermostat_ids, "current_temperature")

    @property
    def current_humidity(self) -> float | None:
        return self._numeric(self._healthy(self.humidity_entities)) or self._numeric(self.thermostat_ids, "current_humidity")

    def _any_window_open(self) -> bool:
        return any(
            (st := self.hass.states.get(eid)) is not None and st.state == STATE_ON
            for eid in self.window_entities
        )

    # ------------------------------------------------------------------ events
    @callback
    def _on_state_change(self, event: Event) -> None:
        eid = event.data["entity_id"]
        if eid in self.window_entities:
            self._handle_window()
        elif eid in self.thermostat_ids:
            self._handle_thermostat_change(event)
        if eid in self.temp_entities or (not self.temp_entities and eid in self.thermostat_ids):
            if self._check_drop():
                self.hass.async_create_task(self.async_evaluate())
        self._notify()

    def _handle_window(self) -> None:
        raw = self._any_window_open()
        if raw == self._window_raw_open:
            return
        self._window_raw_open = raw
        self._raw_open_since = dt_util.now() if raw else None
        self._aired_notified = False
        self._window_long_sent = False
        if self._window_timer:
            self._window_timer()
            self._window_timer = None
        if raw == self.window_open:
            return  # e.g. closed again before the open delay elapsed
        delay = float(self._setting("window_open_delay" if raw else "window_close_delay")) * 60

        @callback
        def _apply(_now) -> None:
            self._window_timer = None
            self.window_open = raw
            self.window_open_since = dt_util.now() if raw else None
            self.hass.async_create_task(self.async_evaluate())
            self.hass.async_create_task(self.manager.async_evaluate_linked(self.area_id))
            self.manager.async_fire_event(
                "window_open" if raw else "window_closed", self.area_id
            )

        self._window_timer = async_call_later(self.hass, delay, _apply)

    def _handle_thermostat_change(self, event: Event) -> None:
        """Detect a manual change made on the device or in another app."""
        old, new = event.data.get("old_state"), event.data.get("new_state")
        if not old or not new or not self.decision or not self.decision.control:
            return
        therm = next((t for t in self.cfg.get("thermostats", []) if t["entity_id"] == new.entity_id), {})
        if therm.get("kind") in (KIND_TADO, "tado_local") and new.state == "auto" and old.state != "auto":
            # the tado overlay ended and tado follows its own app schedule again: not a person
            _LOGGER.debug("%s: %s back on the tado schedule – re-asserting", self.area_id, new.entity_id)
            self._reassert(new.entity_id)
            return
        new_t, old_t = new.attributes.get("temperature"), old.attributes.get("temperature")
        if new_t is None or new_t == old_t or new.state == "off":
            return
        ts = self.tstates.get(new.entity_id)
        fired = dt_util.as_local(event.time_fired) if getattr(event, "time_fired", None) else dt_util.now()
        if ts and ts.temp is not None and abs(float(new_t) - ts.temp) < 0.05:
            return
        if ts and ts.sent_at and abs(fired - ts.sent_at) < OWN_WRITE_GRACE:
            # right after our own write the device may still show an older value:
            # look again shortly and send once more if it did not take the new one
            self._check_later(new.entity_id)
            return
        if self.decision.reason in ("window", "room_off"):
            return
        reason = None
        if old.state in (STATE_UNAVAILABLE, STATE_UNKNOWN) or old_t is None:
            # the device (re)appears – after a restart Zigbee2MQTT reports its stored values a bit
            # later than SmartHeat starts (e.g. our own lower "valve closed early" set point)
            reason = "came online"
        elif ts and ts.sent_recently(fired, float(new_t)):
            # a late report of something SmartHeat sent earlier (e.g. away temperature)
            reason = "echo"
        elif self._no_manual_until and fired < self._no_manual_until:
            reason = "just reset"
        elif self._device_schedule_switch(new.entity_id, float(new_t), fired):
            # the thermostat's own backup schedule switched: not a user action
            reason = "device schedule"
        if reason:
            _LOGGER.debug("%s: %s reports %s (%s) – not a manual change, re-asserting",
                          self.area_id, new.entity_id, new_t, reason)
            self._reassert(new.entity_id)
            return
        mode = self.settings["manual_override"]
        if mode == "ignore":
            self._reassert(new.entity_id)
            return
        _LOGGER.info("SmartHeat %s: manual change on %s to %s °C", self.area_id, new.entity_id, new_t)
        self.hass.async_create_task(self.async_set_override(float(new_t), source="device"))

    def _check_later(self, entity_id: str) -> None:
        @callback
        def _check(_now) -> None:
            ts = self.tstates.get(entity_id)
            st = self.hass.states.get(entity_id)
            if not ts or not st or ts.temp is None:
                return
            cur = st.attributes.get("temperature")
            if cur is not None and abs(float(cur) - ts.temp) >= 0.05:
                self._reassert(entity_id)

        async_call_later(self.hass, OWN_WRITE_GRACE.total_seconds() + 5, _check)

    def _reassert(self, entity_id: str) -> None:
        """Send SmartHeat's value again right away."""
        ts = self.tstates.get(entity_id)
        if ts:
            ts.temp = None
            ts.sent_at = None
        self.hass.async_create_task(self.async_evaluate())

    def _device_schedule_switch(self, entity_id: str, temp: float, when: datetime) -> bool:
        """The value matches what the device's own backup schedule sets around now."""
        if not self._is_backup(entity_id):
            return False
        from .device_schedule import device_schedule_temps  # noqa: PLC0415
        local = dt_util.as_local(when)
        minute = local.hour * 60 + local.minute
        for p in self.device_schedule_payloads():
            if p["entity_id"] != entity_id:
                continue
            therm = next((t for t in self.cfg.get("thermostats", []) if t["entity_id"] == entity_id), {})
            offset = float(therm.get("offset", 0))
            temps = device_schedule_temps(p["kind"], p["payload"], local.weekday(), minute)
            return any(abs(temp - t) < 0.05 or abs(temp - (t + offset)) < 0.05 for t in temps)
        return False

    def _is_backup(self, entity_id: str) -> bool:
        for t in self.cfg.get("thermostats", []):
            if t["entity_id"] == entity_id:
                return bool(t.get("device_backup")) and t.get("kind") in BACKUP_KINDS
        return False

    # --------------------------------------------------------------- overrides
    async def async_boost(self, temp: float | None = None, minutes: int | None = None) -> None:
        await self.async_set_override(
            float(temp if temp is not None else self.settings["boost_temp"]),
            int(minutes if minutes is not None else self.settings["boost_minutes"]),
            boost=True,
        )

    async def async_set_override(self, temp: float, minutes: int | None = -1, boost: bool = False,
                                 source: str = "app") -> None:
        """minutes: -1 = per settings, None = until next switch point, 0 = permanent."""
        now = dt_util.now()
        if minutes == -1:
            minutes = (
                int(self.settings["manual_override_minutes"])
                if self.settings["manual_override"] == "duration" else None
            )
        if minutes is None:
            sched = self.scheduled or scheduled_state(self.schedule, self.cfg.get("night_setback"), now)
            until = sched.next_change
        elif minutes == 0:
            until = None
        else:
            until = now + timedelta(minutes=minutes)
        self.manager.store.set_override(self.area_id, {
            "temp": temp, "until": until.isoformat() if until else None, "set_at": now.isoformat(),
            "boost": boost, "source": source,
            # changed on the device while nobody was home -> dropped on arrival
            "while_away": self.manager.presence != "home",
        })
        await self.async_evaluate()

    async def async_clear_override(self) -> None:
        self.manager.store.set_override(self.area_id, None)
        self._no_manual_until = dt_util.now() + CLEAR_GRACE
        for ts in self.tstates.values():      # send the plan value now, even if sent before
            ts.temp = None
            ts.sent_at = None
        await self.async_evaluate()

    # --------------------------------------------------------------- evaluation
    async def async_evaluate(self) -> None:
        now = dt_util.now()
        cfg = self.cfg
        self.scheduled = scheduled_state(self.schedule, cfg.get("night_setback"), now, self.manager.day_remap)
        # a window/door open in an openly connected room (e.g. the front door in the hall)
        self.window_from = None if self.window_open else self.manager.linked_window_open(self.area_id)
        # radiators lower while an AC heats: with solar power ("pv") or because it is cheaper ("ac")
        ac_why = "pv" if self.manager.pv.ac_active(self.area_id) else self.manager.ac.reduces_radiators(self.area_id)
        # "ac_pause": the AC only pauses (warm enough) – radiators stay low, but nothing heats right now
        self.ac_pause = ac_why == "ac_pause"
        if self.ac_pause:
            ac_why = "ac"
        ov = self.override
        ov_temp = ov_until = None
        if ov:
            ov_until = dt_util.parse_datetime(ov["until"]) if ov.get("until") else None
            if ov_until and now >= ov_until:
                self.manager.store.set_override(self.area_id, None)
            else:
                ov_temp = float(ov["temp"])
        inputs = RoomInputs(
            enabled=cfg.get("enabled", True),
            room_mode=cfg.get("mode", "auto"),
            window_open=(self.window_open or self.drop_active(now) or bool(self.window_from))
            and self.manager.season_active(),
            window_action=cfg.get("window_action", "off"),
            frost_temp=float(self.settings["frost_temp"]),
            scheduled=self.scheduled,
            override_temp=ov_temp,
            override_until=ov_until,
            summer=self.manager.summer_active,
            cold_boost=self.manager.cold_boost,
            current_temp=self.current_temperature,
            heat_rate=self.heat_rate()[0],
            preheat_max_minutes=(
                float(self.settings["preheat_max_minutes"]) if self.settings["preheat_enabled"] else 0
            ),
            vacation_until=(vac := self.manager.vacation_until(now)),
            vacation_temp=float(self.settings["vacation_temp"]),
            vacation_return_temp=(
                scheduled_state(self.schedule, cfg.get("night_setback"), vac, self.manager.day_remap).temp
                if vac and (self.manager.vacation_info(now) or {}).get("end") else None
            ),
            away=self.manager.presence == "away" and cfg.get("use_presence", True),
            away_temp=float(self.settings["away_temp"]),
            season_off=not self.manager.season_active(),
            exercise=self.manager.exercise_active(now) and bool(self.thermostat_ids),
            bleed=self.manager.bleed_active(now) and bool(self.thermostat_ids),
            exercise_temp=35.0,
            pv_reduce=float(self.settings["pv_trv_reduce"]) if ac_why else 0.0,
            pv_reduce_reason=ac_why or "pv",
            sun_reduce=(
                float(self.settings["sun_reduce"])
                if self.cfg.get("sunny") and self.manager.sunny_now(now) else 0.0
            ),
        )
        self.decision = decide(inputs, now)
        mx = cfg.get("max_temp")
        if mx is not None and self.decision.temp is not None and self.decision.temp > float(mx):
            self.decision = replace(self.decision, temp=float(mx))
        self._analyse_air(now)
        self._brake = self._brake_wanted()
        self._log_decision(now)
        if self.decision.control:
            for therm in cfg.get("thermostats", []):
                await self._apply(therm, self.decision, now)
        self._notify()

    # ------------------------------------------------------------ every minute
    async def async_tick(self) -> None:
        now = dt_util.now()
        await self.async_evaluate()
        self._observe_overshoot(now)
        self._learn_base_heat(now)
        counters = self._counters(now)
        if self.status_heating():
            counters["heating"] += 1
        d, cur = self.decision, self.current_temperature
        if d and d.control and d.hvac == "heat" and d.temp is not None and cur is not None and cur >= d.temp + 0.5:
            counters["over"] = counters.get("over", 0) + 1
        if self._window_raw_open:
            counters["window"] += 1
        self._learn(now)
        if self._check_drop():
            await self.async_evaluate()
        self._check_alerts(now)
        self._check_health(now)
        await self._check_links(now)
        await self._check_valves(now)
        await self._valve_detection_off(now)
        self._check_no_heat(now)
        await self._auto_calibrate(now)
        await self._feed_external_temperature(now)
        self.manager.store.async_delay_save_runtime()

    # ---- open window detected by a sudden temperature drop
    def drop_active(self, now: datetime | None = None) -> bool:
        now = now or dt_util.now()
        return bool(self._drop_until and now < self._drop_until and not self.window_entities_open_known())

    async def async_dismiss_drop(self, hours: float = 2.0) -> None:
        """'No window open – keep heating': end the pause and don't ask again for a while."""
        now = dt_util.now()
        self._drop_until = None
        self._temp_hist.clear()
        self._drop_ignore_until = now + timedelta(hours=hours)
        await self.manager.notifier.async_clear(["window_drop"], self.area_id)
        await self.async_evaluate()

    def window_entities_open_known(self) -> bool:
        """A real window sensor says open – then the sensor logic handles it."""
        return self._window_raw_open

    def _check_drop(self) -> bool:
        """Record the room temperature; return True if a new drop was detected."""
        if not self.cfg.get("window_drop_detect") or not self.manager.season_active():
            return False
        now = dt_util.now()
        temp = self._numeric(self.temp_entities) if self.temp_entities else self._numeric(self.thermostat_ids, "current_temperature")
        if temp is None:
            return False
        self._temp_hist.append((now, temp))
        window = timedelta(minutes=float(self.settings["drop_detect_minutes"]))
        recent = [t for ts, t in self._temp_hist if now - ts <= window]
        if self._drop_until and now < self._drop_until:
            return False
        if self._drop_ignore_until and now < self._drop_ignore_until:
            return False                    # just confirmed "no window open"
        if recent and max(recent) - temp >= float(self.settings["drop_detect_delta"]):
            self._drop_until = now + timedelta(minutes=float(self.settings["drop_pause_minutes"]))
            self._temp_hist.clear()
            self.manager.async_fire_event("window_drop", self.area_id, drop=round(max(recent) - temp, 1))
            return True
        return False

    # ---- sensor health
    def _check_health(self, now: datetime) -> None:
        if not self.settings["health_enabled"]:
            self.health = {}
            return
        season = self.manager.season_active()
        # reference for "room sensor implausible": not the Z2M radiator thermostats – their own sensor
        # sits at the radiator (5–7 K too warm) and with an external sensor they only echo the room sensor
        ref_ids = [t["entity_id"] for t in self.cfg.get("thermostats", []) if t.get("kind") not in BACKUP_KINDS]
        ref = self._numeric(ref_ids, "current_temperature") if ref_ids and not self.status_heating() else None
        roles = [(e, "window") for e in self.window_entities] + [(e, "temperature") for e in self.temp_entities]
        roles += [(e, "humidity") for e in self.humidity_entities] + [(e, "thermostat") for e in self.thermostat_ids]
        found: dict[str, Issue] = {}
        for eid, role in roles:
            res = health_check(self.hass, eid, role, self.settings, now,
                               ref if role == "temperature" else None, season)
            if res is None:
                continue
            kind, text = res
            if role == "thermostat" and kind in ("unavailable", "battery"):
                continue  # already reported as "offline" / "battery_low"
            prev = self.health.get(eid)
            issue = Issue(eid, role, kind, text, prev.since if prev and prev.kind == kind else now)
            found[eid] = issue
            if not prev or prev.kind != kind:
                st = self.hass.states.get(eid)
                self.manager.async_fire_event(
                    "sensor_problem", self.area_id, entity_id=eid, role=role, problem=kind,
                    name=st.name if st else eid, text=text, role_label=ROLE_LABEL.get(role, role),
                )
        resolved = set(self.health) - set(found)
        self.health = found
        if resolved:
            self.hass.async_create_task(self.async_evaluate())

    def sensor_overview(self) -> list[dict]:
        out = []
        for role, ids in (("thermostat", self.thermostat_ids), ("window", self.window_entities),
                          ("temperature", self.temp_entities), ("humidity", self.humidity_entities)):
            for eid in ids:
                st = self.hass.states.get(eid)
                issue = self.health.get(eid)
                out.append({
                    "entity_id": eid, "role": role, "role_label": ROLE_LABEL[role],
                    "name": st.name if st else eid,
                    "state": st.state if st else None,
                    "unit": st.attributes.get("unit_of_measurement") if st else None,
                    "last_seen": last_seen_iso(self.hass, eid),
                    "issue": issue.as_dict() if issue else None,
                    "excluded": bool(issue and issue.kind in ("unavailable", "stale", "implausible") and role in ("temperature", "humidity")),
                })
        return out

    # ---- automatic thermostat calibration (local_temperature_calibration)
    def _calibration_entity(self, thermostat_id: str) -> str | None:
        dev = entity_device_id(self.hass, thermostat_id)
        if not dev:
            return None
        for e in er.async_entries_for_device(er.async_get(self.hass), dev):
            if e.entity_id.startswith("number.") and "local_temperature_calibration" in (e.unique_id or ""):
                return e.entity_id
        return None

    async def _auto_calibrate(self, now: datetime) -> None:
        room_t = self.room_sensor_temperature
        if room_t is None or self.status_heating():
            return
        for t in self.cfg.get("thermostats", []):
            if not t.get("auto_calibrate") or t.get("external_sensor"):
                continue
            eid = t["entity_id"]
            last = self._calib_at.get(eid)
            if last and now - last < timedelta(minutes=30):
                continue
            num = self._calibration_entity(eid)
            st, nst = self.hass.states.get(eid), self.hass.states.get(num) if num else None
            if not st or not nst:
                continue
            try:
                shown = float(st.attributes.get("current_temperature"))
                offset = float(nst.state)
            except (TypeError, ValueError):
                continue
            step_ = float(nst.attributes.get("step") or 0.1)
            lo, hi = float(nst.attributes.get("min", -5)), float(nst.attributes.get("max", 5))
            wanted = min(hi, max(lo, round((offset + room_t - shown) / step_) * step_))
            self._calib_at[eid] = now
            if abs(wanted - offset) >= 0.3:
                await self.hass.services.async_call("number", "set_value", {"entity_id": num, "value": round(wanted, 1)}, blocking=True)
                self.manager.store.runtime.setdefault("calibration", {})[eid] = {"offset": round(wanted, 1), "at": now.isoformat()}

    # ---- thermostat does not answer (radio, battery): ask it again, then tell – never "not warm" then
    def _thermo_seen(self, eid: str) -> datetime | None:
        """Last message from the device: Zigbee2MQTT's last_seen if enabled, else the newest report in HA."""
        st = self.hass.states.get(eid)
        raw = st.attributes.get("last_seen") if st is not None else None
        if raw not in (None, ""):
            try:
                if isinstance(raw, (int, float)) or str(raw).isdigit():
                    return dt_util.utc_from_timestamp(float(raw) / (1000 if float(raw) > 1e11 else 1))
                t = dt_util.parse_datetime(str(raw))
                if t is not None:
                    t = t if t.tzinfo else t.replace(tzinfo=dt_util.DEFAULT_TIME_ZONE)
                    therm = next((x for x in self.cfg.get("thermostats", []) if x["entity_id"] == eid), {})
                    msg = (getattr(self.manager, "z2m_seen", None) or {}).get(therm.get("z2m_name") or "")
                    return max(t, msg) if msg is not None else t
            except (TypeError, ValueError):
                pass
        seen, _ = device_last_seen(self.hass, eid)
        therm = next((t for t in self.cfg.get("thermostats", []) if t["entity_id"] == eid), {})
        msg = (getattr(self.manager, "z2m_seen", None) or {}).get(therm.get("z2m_name") or "")
        if msg is not None and (seen is None or msg > seen):
            seen = msg                      # any message from the device, also with unchanged values
        return seen

    def link_problem(self, eid: str | None = None) -> bool:
        """A thermostat was asked and did not answer (or is unavailable)."""
        if eid is not None:
            return bool((self._links.get(eid) or {}).get("silent"))
        return any(v.get("silent") for v in self._links.values())

    @staticmethod
    def _askable(therm: dict) -> bool:
        """Aqara E1: Zigbee2MQTT cannot read its values on request (local_temperature has no /get)."""
        return therm.get("kind") != "aqara_e1"

    async def _nudge(self, therm: dict) -> None:
        """Ask the device for a fresh value: wakes up a stuck report and proves the radio link."""
        eid, name = therm["entity_id"], therm.get("z2m_name")
        try:
            if name and self.hass.services.has_service("mqtt", "publish"):
                await self._publish(f"{self.settings['z2m_base_topic']}/{name}/get", {"local_temperature": ""})
            else:
                await self.hass.services.async_call("homeassistant", "update_entity", {"entity_id": eid}, blocking=False)
        except Exception as err:  # noqa: BLE001 - only a request
            _LOGGER.debug("SmartHeat could not ask %s: %s", eid, err)

    async def _check_links(self, now: datetime) -> None:
        if not self.cfg.get("enabled", True):
            self._links = {}
            return
        limit = timedelta(minutes=float(self.settings["thermostat_silent_minutes"]))
        ask_after = min(limit / 2, timedelta(minutes=60))
        retry = timedelta(minutes=30)
        known = set()
        for therm in self.cfg.get("thermostats", []):
            eid = therm["entity_id"]
            known.add(eid)
            st = self.hass.states.get(eid)
            if st is None:
                continue
            if self._is_cloud(therm, st):
                continue                       # cloud: polled anyway, asking would cost tado's daily budget
            info = self._links.get(eid)
            if st.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                self._links[eid] = {**(info or {}), "silent": True, "unavailable": True}
                continue
            seen = self._thermo_seen(eid)
            if seen is None or now - seen < ask_after:
                if info and info.get("tries"):
                    _LOGGER.info("SmartHeat: %s answers again", eid)
                self._links.pop(eid, None)
                continue
            if info is None or info.get("unavailable"):
                info = self._links[eid] = {"tries": 0, "next": None, "warned": False, "silent": False}
            info["last_seen"] = seen.isoformat()
            if not self._askable(therm):
                # cannot be asked: only its own messages count (E1 sends one at least every hour)
                info["silent"] = now - seen >= limit
                if now - seen >= limit + timedelta(minutes=60) and not info["warned"]:
                    info["warned"] = True
                    self.manager.async_fire_event("thermostat_silent", self.area_id, entity_id=eid,
                                                  name=self._thermo_name(eid), last_seen=seen.isoformat(), tries=0)
                continue
            if info["next"] is None or now >= info["next"]:
                await self._nudge(therm)
                info["tries"] += 1
                info["asked"] = now
                info["next"] = now + retry
            elif now - info["asked"] >= timedelta(minutes=10):
                info["silent"] = True         # asked and no answer: the radio link is the problem
            if info["silent"] and now - seen >= limit and info["tries"] >= 2 and not info["warned"]:
                info["warned"] = True
                self.manager.async_fire_event("thermostat_silent", self.area_id, entity_id=eid,
                                              name=self._thermo_name(eid), last_seen=seen.isoformat(),
                                              tries=info["tries"])
        for eid in set(self._links) - known:
            self._links.pop(eid, None)

    def _thermo_name(self, eid: str) -> str:
        st = self.hass.states.get(eid)
        return (st.attributes.get("friendly_name") if st is not None else None) or eid

    def link_status(self) -> list[dict]:
        return [{"entity_id": e, "name": self._thermo_name(e), "last_seen": v.get("last_seen"),
                 "tries": v.get("tries", 0), "unavailable": bool(v.get("unavailable"))}
                for e, v in self._links.items() if v.get("silent")]

    def _device_entity(self, eid: str, key: str, domain: str) -> str | None:
        """Sibling entity of a thermostat (Zigbee2MQTT: unique_id '<ieee>_<key>_zigbee2mqtt')."""
        reg = er.async_get(self.hass)
        ent = reg.async_get(eid)
        if ent is None or not ent.device_id:
            return None
        for e in er.async_entries_for_device(reg, ent.device_id):
            uid = str(e.unique_id or "")
            if e.domain == domain and (uid.endswith(f"_{key}_zigbee2mqtt") or uid.endswith(f"_{key}")):
                return e.entity_id
        return None

    def _thermo_value(self, eid: str, key: str, domain: str):
        """Value of a thermostat property: own entity (Zigbee2MQTT) or attribute of the climate entity."""
        sib = self._device_entity(eid, key, domain)
        st = self.hass.states.get(sib) if sib else None
        if st is not None and st.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return st.state
        cst = self.hass.states.get(eid)
        return cst.attributes.get(key) if cst is not None else None

    def radiator_temp(self) -> float | None:
        """Temperature measured by the thermostat itself at the valve (Aqara E1: device_temperature).
        Far above the room = hot water arrives, the radiator is warm."""
        best = None
        for therm in self.cfg.get("thermostats", []):
            for key in ("device_temperature", "internal_temperature"):
                try:
                    v = float(self._thermo_value(therm["entity_id"], key, "sensor"))
                except (TypeError, ValueError):
                    continue
                best = v if best is None else max(best, v)
        return best

    @staticmethod
    def _truthy(v) -> bool:
        return v in (True, "true", "True", "ON", "on")

    def valve_alarm(self, eid: str | None = None) -> bool:
        """The thermostat itself reports a valve / control problem (Aqara E1 valve detection, "Problem")."""
        ids = [eid] if eid else [t["entity_id"] for t in self.cfg.get("thermostats", [])]
        return any(self._truthy(self._thermo_value(e, "valve_alarm", "binary_sensor")) for e in ids)

    def valve_problems(self) -> list[dict]:
        return [{"entity_id": e, "name": self._thermo_name(e), **{k: v.get(k) for k in ("since", "calibrated_at")}}
                for e, v in self._valve.items() if v.get("reported")]

    async def _check_valves(self, now: datetime) -> None:
        """Aqara valve detection: tell what is wrong, recalibrate once a day automatically."""
        for therm in self.cfg.get("thermostats", []):
            eid = therm["entity_id"]
            if not self.valve_alarm(eid):
                info = self._valve.get(eid)
                if info and (info.get("clear_since") is None):
                    info["clear_since"] = now
                if info and now - info["clear_since"] >= timedelta(minutes=30):
                    self._valve.pop(eid, None)          # gone for half an hour: over
                continue
            info = self._valve.setdefault(eid, {"since": now.isoformat(), "reported": False})
            info["clear_since"] = None
            since = dt_util.parse_datetime(info["since"])
            if now - since < timedelta(minutes=20) or info["reported"]:
                continue
            info["reported"] = True
            calibrated = None
            if therm.get("z2m_name") and self.settings.get("auto_calibrate", True):
                last = self.store_get("calibrated_at", eid)
                if last is None or now - dt_util.parse_datetime(last) >= timedelta(hours=24):
                    try:
                        await self._publish(f"{self.settings['z2m_base_topic']}/{therm['z2m_name']}/set",
                                            {"calibrate": "calibrate"})
                        calibrated = now.isoformat()
                        info["calibrated_at"] = calibrated
                        self.store_set("calibrated_at", eid, calibrated)
                    except Exception as err:  # noqa: BLE001
                        _LOGGER.debug("SmartHeat could not start calibration of %s: %s", eid, err)
            self.manager.async_fire_event("valve_problem", self.area_id, entity_id=eid, name=self._thermo_name(eid),
                                          since=info["since"], calibrated=calibrated, radiator=self.radiator_temp())

    async def _valve_detection_off(self, now: datetime) -> None:
        """Aqara E1 "Valve detection" raises false alarms when a room heats up slowly (e.g. after the
        night setback). SmartHeat checks the radiator itself (temperature at the valve) – so keep the
        thermostat's own detection switched off: checked every 30 minutes, switched off again if needed."""
        if not self.settings.get("aqara_valve_detection_off", True):
            return
        for therm in self.cfg.get("thermostats", []):
            eid, name = therm["entity_id"], therm.get("z2m_name")
            if therm.get("kind") != "aqara_e1" or not name:
                continue
            if now < self._vd_next.get(eid, now - timedelta(seconds=1)):
                continue
            self._vd_next[eid] = now + timedelta(minutes=30)
            state = self._thermo_value(eid, "valve_detection", "switch")
            if not self._truthy(state):
                continue                       # off (or unknown: nothing to switch)
            try:
                await self._publish(f"{self.settings['z2m_base_topic']}/{name}/set", {"valve_detection": "OFF"})
                _LOGGER.info("SmartHeat: valve detection of %s switched off", eid)
            except Exception as err:  # noqa: BLE001
                _LOGGER.debug("SmartHeat could not switch off valve detection of %s: %s", eid, err)

    def store_get(self, key: str, eid: str):
        return (self.manager.store.runtime.get(key) or {}).get(eid)

    def store_set(self, key: str, eid: str, value) -> None:
        self.manager.store.runtime.setdefault(key, {})[eid] = value
        self.manager.store.async_delay_save_runtime()

    # ---- radiator does not get warm
    def _check_no_heat(self, now: datetime) -> None:
        d = self.decision
        cur = self.current_temperature
        demand = bool(
            d and d.control and d.hvac == "heat" and d.temp is not None and cur is not None
            and d.temp - cur >= 1.0 and d.reason not in ("window", "exercise") and not self._window_raw_open
            and self.status_heating_hard()                            # Tado at its own target only trickles
            and self.manager.boiler.heat_available() is not False     # circuit pump off: no hot water anyway
            and not self.manager.boiler.setback()                     # setback mode: lower flow on purpose
            and not self.link_problem()               # thermostat does not answer: its "heating" is only a guess
            and not self._valve                       # thermostat reports a valve problem: own, precise message
        )
        rad = self.radiator_temp()
        if demand and rad is not None and cur is not None and rad - cur >= 8:
            demand = False      # radiator is warm (sensor at the valve far above the room): just a slow room
        if not demand:
            self._noheat = None
            if self.no_heat and cur is not None and d and d.temp is not None and cur >= d.temp - 0.5:
                self.no_heat = None
            return
        if self._noheat is None:
            self._noheat = {"start": now, "t0": cur, "sent": False}
            return
        if cur - self._noheat["t0"] >= 0.3:
            self._noheat = {"start": now, "t0": cur, "sent": False}
            self.no_heat = None
            return
        minutes = (now - self._noheat["start"]).total_seconds() / 60
        if minutes >= float(self.settings["no_heat_minutes"]) and not self._noheat["sent"]:
            self._noheat["sent"] = True
            self.no_heat = {"since": self._noheat["start"].isoformat(), "minutes": round(minutes), "temp": cur, "target": d.temp,
                            "radiator": rad, "valve_alarm": self.valve_alarm()}
            self.manager.async_fire_event("no_heat", self.area_id, minutes=round(minutes), temp=cur, target=d.temp,
                                          radiator=rad, valve_alarm=self.valve_alarm())

    # ---- alerts for notifications
    def _check_alerts(self, now: datetime) -> None:
        since = self._raw_open_since
        limit = float(self.settings["window_long_minutes"])
        if since and limit > 0 and not self._window_long_sent and now - since >= timedelta(minutes=limit):
            self._window_long_sent = True
            self.manager.async_fire_event("window_long", self.area_id, minutes=round((now - since).total_seconds() / 60))
        for t in self.cfg.get("thermostats", []):
            eid = t["entity_id"]
            st = self.hass.states.get(eid)
            name = st.name if st else eid
            if st is None or st.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                first = self._offline_since.setdefault(eid, now)
                if now - first >= timedelta(hours=1) and eid not in self._offline_sent:
                    self._offline_sent.add(eid)
                    self.manager.async_fire_event("offline", self.area_id, entity_id=eid, name=name)
            else:
                self._offline_since.pop(eid, None)
                self._offline_sent.discard(eid)
            battery = self._battery(eid)
            if battery is not None and battery <= float(self.settings["battery_low"]):
                if eid not in self._battery_sent:
                    self._battery_sent.add(eid)
                    self.manager.async_fire_event("battery_low", self.area_id, entity_id=eid, name=name, battery=round(battery))
            elif battery is not None and battery > float(self.settings["battery_low"]) + 5:
                self._battery_sent.discard(eid)

    def _battery(self, entity_id: str) -> float | None:
        st = self.hass.states.get(entity_id)
        if st and st.attributes.get("battery") is not None:
            try:
                return float(st.attributes["battery"])
            except (TypeError, ValueError):
                pass
        dev = entity_device_id(self.hass, entity_id)
        if not dev:
            return None
        for e in er.async_entries_for_device(er.async_get(self.hass), dev):
            if e.entity_id.startswith("sensor.") and (e.device_class or e.original_device_class) == "battery":
                bst = self.hass.states.get(e.entity_id)
                try:
                    return float(bst.state) if bst else None
                except (TypeError, ValueError):
                    return None
        return None

    # ---- room sensor -> thermostat (external temperature input)
    async def _feed_external_temperature(self, now: datetime, force: bool = False) -> None:
        """Send the room temperature to Aqara E1 / Sonoff TRVZB.

        The order matters: a thermostat drops temperature values while it is (or has just been)
        switched to its internal sensor. So the switch goes out on its own, the value follows a
        few seconds later – and again whenever the device shows something else than we sent.
        """
        room_temp = self.room_sensor_temperature
        ext = self.manager.store.runtime.setdefault("external", {})
        for t in self.cfg.get("thermostats", []):
            eid, kind, name = t["entity_id"], t.get("kind"), t.get("z2m_name")
            last = ext.get(eid) or {}
            if kind not in BACKUP_KINDS or not name:
                continue
            topic = f"{self.settings['z2m_base_topic']}/{name}/set"
            select = {"sensor": "external"} if kind == "aqara_e1" else {"temperature_sensor_select": "remote_temperature"}
            internal = {"sensor": "internal"} if kind == "aqara_e1" else {"temperature_sensor_select": "local_temperature"}
            if not t.get("external_sensor") or room_temp is None:
                if last.get("active"):
                    # no room value at all any more: the device must not regulate on a stale one
                    try:
                        await self._publish(topic, internal)
                    except Exception as err:  # noqa: BLE001
                        _LOGGER.debug("external sensor reset failed: %s", err)
                    ext[eid] = {"active": False, "reset_at": now.isoformat()}
                continue
            value = round(room_temp, 1)
            sel_at = dt_util.parse_datetime(last["select_at"]) if last.get("select_at") else None
            on_internal = self._device_on_internal(eid, kind)
            has_select = self._sensor_select_entity(eid) is not None
            # what does the device regulate on? (in external mode it reports the value we sent)
            st = self.hass.states.get(eid)
            try:
                dev = float(st.attributes.get("current_temperature")) if st else None
            except (TypeError, ValueError):
                dev = None
            sent = last.get("value")
            ignored_since = dt_util.parse_datetime(last["ignored_since"]) if last.get("ignored_since") else None
            if last.get("active") and sent is not None and dev is not None and abs(dev - sent) > 1.0:
                ignored_since = ignored_since or now
            else:
                ignored_since = None
            ignored = ignored_since is not None and now - ignored_since >= EXT_IGNORED_AFTER
            need_select = (
                not last.get("active") or on_internal or ignored
                or (not has_select and (sel_at is None or now - sel_at > timedelta(hours=6)))
            )
            if need_select and (sel_at is None or now - sel_at >= timedelta(minutes=5) or not last.get("active")):
                try:
                    await self._publish(topic, select)
                except Exception as err:  # noqa: BLE001
                    _LOGGER.debug("external sensor select failed: %s", err)
                    continue
                if ignored:
                    _LOGGER.info("SmartHeat: %s zeigt %.1f °C statt der gesendeten %.1f °C – Raumfühler neu aktiviert",
                                 eid, dev, sent)
                ext[eid] = {**last, "active": True, "select_at": now.isoformat(), "value": None, "at": None,
                            "ignored_since": None, "resets": (last.get("resets", 0) + 1) if ignored else last.get("resets", 0)}
                # the value follows once the device has switched (writes before are dropped)
                if (old := self._ext_timers.pop(eid, None)) is not None:
                    old()
                @callback
                def _value_later(_now, _t=t) -> None:
                    self._ext_timers.pop(_t["entity_id"], None)
                    self.hass.async_create_task(self._send_external_value(_t))

                self._ext_timers[eid] = async_call_later(self.hass, EXT_VALUE_DELAY, _value_later)
                continue
            at = dt_util.parse_datetime(last["at"]) if last.get("at") else None
            due = (
                force or sent is None or abs(sent - value) >= 0.1 or at is None or now - at >= EXT_KEEPALIVE
                or (ignored_since is not None and at is not None and now - at >= timedelta(minutes=3))
            )
            ext[eid] = {**last, "ignored_since": ignored_since.isoformat() if ignored_since else None}
            if due:
                await self._send_external_value(t)

    async def _send_external_value(self, t: dict) -> None:
        room_temp = self.room_sensor_temperature
        ext = self.manager.store.runtime.setdefault("external", {})
        last = ext.get(t["entity_id"]) or {}
        if room_temp is None or not last.get("active") or not t.get("external_sensor"):
            return
        topic = f"{self.settings['z2m_base_topic']}/{t['z2m_name']}/set"
        now = dt_util.now()
        try:
            await self._publish(topic, {"external_temperature_input": round(room_temp, 1)})
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("external temperature publish failed: %s", err)
            return
        ext[t["entity_id"]] = {**last, "value": round(room_temp, 1), "at": now.isoformat()}

    def _sensor_select_entity(self, eid: str) -> str | None:
        """Zigbee2MQTT select entity of the thermostat that chooses internal/external sensor."""
        reg = er.async_get(self.hass)
        ent = reg.async_get(eid)
        if not ent or not ent.device_id:
            return None
        for e in er.async_entries_for_device(reg, ent.device_id):
            if e.domain != "select":
                continue
            key = f"{e.unique_id or ''} {e.entity_id}".lower()
            if ("_sensor_" in key or key.endswith("_sensor") or "temperature_sensor_select" in key) and "calibrat" not in key:
                return e.entity_id
        return None

    def _device_on_internal(self, eid: str, kind: str | None) -> bool:
        """The thermostat's own 'sensor' select (Zigbee2MQTT) says it uses its internal sensor."""
        sel = self._sensor_select_entity(eid)
        st = self.hass.states.get(sel) if sel else None
        return bool(st and st.state in ("internal", "local_temperature"))

    def sensor_gap(self) -> dict | None:
        """Room sensor clearly colder than what the thermostat measures at the radiator while the
        room is below target and the thermostat does not heat: it thinks it is warm enough."""
        room_t = self.room_sensor_temperature
        d = self.decision
        if room_t is None or not d or not d.control or d.hvac != "heat" or d.temp is None or self.status_heating():
            return None
        if room_t >= d.temp - 0.5 or self._brake:
            return None
        for t in self.cfg.get("thermostats", []):
            st = self.hass.states.get(t["entity_id"])
            trv = st.attributes.get("current_temperature") if st else None
            try:
                trv = float(trv)
            except (TypeError, ValueError):
                continue
            if trv - room_t >= 2.0 and trv >= d.temp - 0.2:
                ext = (self.manager.store.runtime.get("external", {}).get(t["entity_id"]) or {})
                return {"entity_id": t["entity_id"], "trv": round(trv, 1), "room": round(room_t, 1),
                        "external": bool(t.get("external_sensor")), "external_active": bool(ext.get("active")),
                        "can_external": t.get("kind") in BACKUP_KINDS and bool(t.get("z2m_name")),
                        "can_calibrate": self._calibration_entity(t["entity_id"]) is not None}
        return None

    def _counters(self, now: datetime) -> dict:
        all_c = self.manager.store.runtime.setdefault("counters", {})
        c = all_c.get(self.area_id)
        today = now.date().isoformat()
        if not c or c.get("date") != today:
            if c:
                hist = self.manager.store.runtime.setdefault("history", {}).setdefault(self.area_id, [])
                hist.append({k: c.get(k, 0) for k in ("date", "heating", "window", "over")})
                del hist[:-21]
            c = {"date": today, "heating": 0, "window": 0, "over": 0}
            all_c[self.area_id] = c
        return c

    def last_days(self, days: int = 7) -> list[dict]:
        """Daily counters of the last ``days`` days including today."""
        hist = list(self.manager.store.runtime.get("history", {}).get(self.area_id, []))
        today = self._counters(dt_util.now())
        return (hist + [today])[-days:]

    def thermostat_heating(self, entity_id: str) -> tuple[bool, bool]:
        """(heating?, inferred?) for one thermostat.

        Sonoff and Tado report hvac_action. The Aqara E1 does not report a running
        state via Zigbee2MQTT, so heating is inferred from its own setpoint and
        measured temperature (with 0.2 °C hysteresis).
        """
        st = self.hass.states.get(entity_id)
        if st is None or st.state in (STATE_UNAVAILABLE, STATE_UNKNOWN, "off"):
            self._inferred.pop(entity_id, None)
            return False, False
        action = st.attributes.get("hvac_action")
        if action is not None:
            return action in ("heating", "preheating"), False
        try:
            target = float(st.attributes.get("temperature"))
            current = float(st.attributes.get("current_temperature"))
        except (TypeError, ValueError):
            return False, True
        was = self._inferred.get(entity_id, False)
        now_heating = current < target - (0.0 if was else 0.2)
        self._inferred[entity_id] = now_heating
        return now_heating, True

    def status_heating(self) -> bool:
        return any(self.thermostat_heating(eid)[0] for eid in self.thermostat_ids)

    def status_heating_hard(self) -> bool:
        """A thermostat heats *and* is still clearly below its own target. A thermostat that already
        measures (almost) its target – e.g. a Tado reading warmer than the room – only opens a little:
        then a slow room is no radiator fault."""
        for eid in self.thermostat_ids:
            if not self.thermostat_heating(eid)[0]:
                continue
            st = self.hass.states.get(eid)
            try:
                if float(st.attributes.get("current_temperature")) < float(st.attributes.get("temperature")) - 0.5:
                    return True
            except (TypeError, ValueError, AttributeError):
                return True                    # no reading: trust "heating"
        return False

    def sensor_comp(self, therm: dict, state, decision, now: datetime) -> float:
        """The thermostat measures warmer than the room sensor (sits at the radiator) and stops too early:
        raise its setpoint by that difference (0.5 K steps, at most 2 K, changed at most every 30 min)."""
        eid = therm["entity_id"]
        old = self._comp.get(eid, {"v": 0.0, "at": None})
        room_t = self.room_sensor_temperature
        if (not self.settings.get("sensor_compensation", True) or therm.get("external_sensor")
                or therm.get("auto_calibrate") or room_t is None or decision.temp is None
                or decision.reason in ("window", "exercise", "frost", "room_off", "season_off")):
            self._comp.pop(eid, None)
            return 0.0
        try:
            own = float(state.attributes.get("current_temperature"))
        except (TypeError, ValueError):
            return old["v"]
        if old["at"] is not None and now - old["at"] < timedelta(minutes=30):
            return old["v"]
        v = old["v"]
        if room_t > decision.temp + 0.3 and v > 0:
            v -= 0.5                                         # room too warm: back off
        elif room_t < decision.temp - 0.3:
            want = min(2.0, max(0.0, round((own - room_t) * 2) / 2))
            if abs(want - v) >= 0.5:
                v = want
        if v != old["v"] or old["at"] is None:
            self._comp[eid] = {"v": v, "at": now}
        return v

    # ---- heat-up learning
    @staticmethod
    def _bucket(t_out: float | None) -> str:
        if t_out is None:
            return "mild"
        return "cold" if t_out < 3 else "mild" if t_out < 10 else "warm"

    def heat_rate(self) -> tuple[float, bool]:
        """(°C per hour, learned?) for the current outdoor temperature."""
        rates = self.manager.store.runtime.get("heat_rates", {}).get(self.area_id, {})
        b = rates.get(self._bucket(self.manager.outdoor_temp))
        if b and b.get("n", 0) >= 1:
            return b["rate"], True
        known = [v["rate"] for v in rates.values() if v.get("n", 0) >= 1]
        if known:
            return sum(known) / len(known), True
        return DEFAULT_HEAT_RATE, False

    def _learn(self, now: datetime) -> None:
        d = self.decision
        cur = self.current_temperature
        wanted = bool(d and d.control and d.hvac == "heat" and d.temp is not None and d.reason != "window")
        ep = self._episode
        if ep is None:
            if wanted and cur is not None and d.temp - cur >= 1.0:
                self._episode = {"start": now, "t0": cur, "target": d.temp, "out": self.manager.outdoor_temp}
            return
        if not wanted or abs(d.temp - ep["target"]) > 0.6 or now - ep["start"] > timedelta(hours=6) or cur is None:
            self._episode = None
            return
        if cur >= ep["target"] - 0.3:
            minutes = (now - ep["start"]).total_seconds() / 60
            dt = cur - ep["t0"]
            self._episode = None
            if minutes < 15 or dt < 0.5:
                return
            rate = min(8.0, max(0.3, dt / (minutes / 60)))
            rates = self.manager.store.runtime.setdefault("heat_rates", {}).setdefault(self.area_id, {})
            b = rates.setdefault(self._bucket(ep["out"]), {"rate": rate, "n": 0})
            b["rate"] = round(rate if b["n"] == 0 else 0.7 * b["rate"] + 0.3 * rate, 2)
            b["n"] += 1
            _LOGGER.debug("%s learned heat rate %.2f °C/h", self.area_id, rate)

    def _ac_unit_status(self) -> dict | None:
        for unit in self.manager.ac.units():
            if self.area_id in unit["rooms"]:
                d = self.manager.ac.decisions.get(unit["id"]) or {}
                st = self.hass.states.get(unit["entity"])
                # what the device really does – the panel must never claim "heats" for a switched-off AC
                running = bool(st and st.state not in ("off", STATE_UNAVAILABLE, STATE_UNKNOWN))
                return {"id": unit["id"], "name": unit["name"], "reason": d.get("reason"), "mode": d.get("mode"),
                        "target": d.get("target"), "running": running, "device_mode": st.state if st else None,
                        "pause": bool(getattr(self, "ac_pause", False))}
        return None

    # ---- what SmartHeat did in this room and why (shown in the panel)
    def _log_decision(self, now: datetime) -> None:
        d = self.decision
        if not d:
            return
        key = (d.reason, d.temp, d.hvac, bool(self._brake), self.window_from, getattr(self, "ac_pause", False))
        if key == getattr(self, "_last_log_key", None):
            return
        self._last_log_key = key
        log = self.manager.store.runtime.setdefault("room_log", {}).setdefault(self.area_id, [])
        if log and log[-1].get("reason") == d.reason and log[-1].get("temp") == d.temp and \
                log[-1].get("brake") == bool(self._brake) and log[-1].get("from") == self.window_from and \
                bool(log[-1].get("ac_pause")) == bool(getattr(self, "ac_pause", False)):
            return
        log.append({"t": now.isoformat(), "reason": d.reason, "temp": d.temp, "hvac": d.hvac,
                    "brake": bool(self._brake), "from": self.window_from,
                    "cur": round(self.current_temperature, 1) if self.current_temperature is not None else None,
                    **({"ac_pause": True} if getattr(self, "ac_pause", False) and d.reason == "ac" else {})})
        del log[:-40]
        self.manager.store.async_delay_save_runtime()

    def decision_log(self) -> list[dict]:
        return list(self.manager.store.runtime.get("room_log", {}).get(self.area_id, []))

    # ---- uncontrolled base heat (floor heating that always runs)
    def _learn_base_heat(self, now: datetime) -> None:
        """Temperature the room keeps on its own while the radiator is closed."""
        cur = self.current_temperature
        quiet = (cur is not None and not self.status_heating() and not self._window_raw_open
                 and not self.window_open and not self.window_from and self.manager.season_active())
        if not self.cfg.get("base_heat") or not quiet:
            self._idle_since = None
            return
        self._idle_since = self._idle_since or now
        if now - self._idle_since < timedelta(minutes=60):
            return                          # radiator still warm from the last heating
        all_b = self.manager.store.runtime.setdefault("base_heat", {})
        b = all_b.get(self.area_id)
        if not b:
            all_b[self.area_id] = {"temp": round(cur, 2), "n": 1}
        else:
            b["temp"] = round(b["temp"] + (cur - b["temp"]) / 240, 3)   # ~ 4 h memory
            b["n"] = b["n"] + 1
        self.manager.store.async_delay_save_runtime()

    def _base_heat_status(self) -> dict | None:
        if not self.cfg.get("base_heat"):
            return None
        b = self.manager.store.runtime.get("base_heat", {}).get(self.area_id) or {}
        temp = b.get("temp")
        learned = b.get("n", 0) >= 180
        below = []
        if learned and temp is not None:
            seen = set()
            for day, items in (self.schedule or {}).items():
                for it in items or []:
                    t = float(it.get("temp", 99))
                    if t < temp - 0.5 and t not in seen:
                        seen.add(t)
                        below.append(t)
        return {"temp": round(temp, 1) if temp is not None else None, "learned": learned,
                "minutes": b.get("n", 0), "useless_temps": sorted(below)}

    # ---- after-heating ("Nachlauf") learning
    def _overshoot_status(self) -> dict:
        lead, learned = learned_lead(self.overshoot_data())
        data = self.overshoot_data() or {}
        over7 = sum(day.get("over", 0) for day in self.last_days(7))
        return {"enabled": bool(self.settings.get("overshoot_protect", True) and self.cfg.get("overshoot_protect", True)),
                "lead": lead, "learned": learned, "cycles": data.get("n", 0), "last": data.get("last"),
                "braking": self._brake, "over_minutes_7d": over7}

    def _brake_eligible(self) -> bool:
        d = self.decision
        if not self.settings.get("overshoot_protect", True) or not self.cfg.get("overshoot_protect", True):
            return False
        if not d or not d.control or d.hvac != "heat" or d.temp is None:
            return False
        if d.reason in ("exercise", "window", "room_off", "season_off", "disabled"):
            return False
        ov = self.override
        return not (ov and ov.get("boost"))

    def overshoot_data(self) -> dict | None:
        return self.manager.store.runtime.get("overshoot", {}).get(self.area_id)

    def _brake_wanted(self) -> bool:
        cur = self.current_temperature
        if cur is None or not self._brake_eligible():
            return False
        if cur >= self.decision.temp + 1.0:
            return False        # far too warm anyway (e.g. lowered while away): the thermostat is closed
        lead, _ = learned_lead(self.overshoot_data())
        return brake_wanted(cur, self.decision.temp, lead, self._brake)

    def _observe_overshoot(self, now: datetime) -> None:
        cur = self.current_temperature
        d = self.decision
        if cur is None or not self._brake_eligible() or self.window_open:
            self._cycle = None
            return
        closed_now = self._brake or cur >= d.temp
        self._cycle, rise = observe(self._cycle, now, cur, d.temp, closed_now)
        if rise is not None:
            all_d = self.manager.store.runtime.setdefault("overshoot", {})
            all_d[self.area_id] = update_lead(all_d.get(self.area_id), rise)
            self.manager.store.async_delay_save_runtime()
            _LOGGER.debug("%s: after-heating %.2f K, lead now %.2f", self.area_id, rise, all_d[self.area_id]["lead"])

    # ---- humidity / ventilation
    @property
    def co2(self) -> float | None:
        return self._numeric(self._healthy(self.co2_entities))

    def _analyse_air(self, now: datetime) -> None:
        t_in, rh_in = self.current_temperature, self.current_humidity
        co2 = self.co2
        if t_in is None or (rh_in is None and co2 is None):
            self.mould = self.advice = None
            return
        t_out, rh_out = self.manager.outdoor_temp, self.manager.outdoor_humidity
        prev_mould = self.mould.level if self.mould else "low"
        self.mould = mould_risk(t_in, rh_in, t_out, self.settings["insulation"]) if rh_in is not None else None
        rh_max = float(self.cfg.get("humidity_max") or self.settings["humidity_max"])
        prev_rec = bool(self.advice and self.advice.recommended)
        self.advice = ventilation_advice(t_in, rh_in, t_out, rh_out, rh_max, self.mould, co2, float(self.settings["co2_max"]))

        if self.mould is not None and self.mould.level == "high" and prev_mould != "high":
            self.manager.async_fire_event("mould_risk", self.area_id, surface_rh=self.mould.surface_rh)
        self._ventilation_flow(now, t_in, rh_in, co2, rh_max)

    def _ventilation_flow(self, now: datetime, t_in: float, rh_in: float | None, co2: float | None, rh_max: float) -> None:
        """Recommend airing – not over and over again.

        * a recommendation must hold for 15 minutes before a message goes out
        * after airing there is a rest (default 2 h): walls and furniture give
          moisture back, the values need time to settle
        * at most N recommendations per room and day
        * while the window is open SmartHeat checks the values and says
          "genug gelüftet" when the air is really exchanged – or "bitte schließen"
          when the room cools down too much or longer airing doesn't help.
        """
        s = self.settings
        rec = bool(self.advice and self.advice.recommended)
        # -- window open: airing session
        if self._window_raw_open:
            sess = self._airing
            if sess is None:
                sess = self._airing = {"start": now, "t_start": t_in, "planned": (self.advice.minutes if self.advice and self.advice.minutes else 10),
                                       "was_recommended": rec, "sent": False}
            minutes = (now - sess["start"]).total_seconds() / 60
            chk = airing_check(sess["t_start"], minutes, sess["planned"], t_in, rh_in, rh_max, co2, float(s["co2_max"]))
            sess["rh_after"] = chk.rh_after
            if chk.result and not sess["sent"] and (sess["was_recommended"] or chk.result != "done" or minutes >= sess["planned"]):
                sess["sent"] = True
                self._aired_notified = True
                self.manager.async_fire_event("ventilation_done", self.area_id, minutes=round(minutes), result=chk.result,
                                              rh_after=chk.rh_after, drop=round(sess["t_start"] - t_in, 1))
            self._rec_since = None
            return
        # -- window closed again: rest after a real airing
        if self._airing is not None:
            sess, self._airing = self._airing, None
            if (now - sess["start"]) >= timedelta(minutes=3):
                self._vent_rest_until = now + timedelta(hours=float(s["ventilation_rest_hours"]))
                self.manager.store.runtime.setdefault("vent_rest", {})[self.area_id] = self._vent_rest_until.isoformat()
        if not rec:
            self._rec_since = None
            return
        self._rec_since = self._rec_since or now
        if now - self._rec_since < timedelta(minutes=15):
            return                                   # must hold a while (sensor jumps, shower steam passing)
        if self._vent_rest_until and now < self._vent_rest_until:
            return
        day = now.date().isoformat()
        cnt = self.manager.store.runtime.setdefault("vent_count", {})
        mine = cnt.get(self.area_id) or {}
        if mine.get("date") != day:
            mine = {"date": day, "n": 0}
        if mine["n"] >= int(s["ventilation_max_per_day"]):
            return
        if self._last_vent_event and now - self._last_vent_event < timedelta(hours=float(s["ventilation_rest_hours"])):
            return
        self._last_vent_event = now
        mine["n"] += 1
        cnt[self.area_id] = mine
        self.manager.store.async_delay_save_runtime()
        self.manager.async_fire_event("ventilation_recommended", self.area_id,
                                      minutes=self.advice.minutes, humidity=rh_in, co2=co2,
                                      reason=self.advice.reason, again=mine["n"] > 1)

    def ventilation_rest_until(self) -> datetime | None:
        if self._vent_rest_until and self._vent_rest_until > dt_util.now():
            return self._vent_rest_until
        return None

    @property
    def _window_opened_at(self) -> datetime | None:
        return self._raw_open_since

    def _target_hvac(self, therm: dict, state, decision: Decision) -> str:
        modes = state.attributes.get("hvac_modes", []) or []
        if decision.hvac == "off":
            return "off" if "off" in modes else (modes[0] if modes else "off")
        if therm.get("kind") == KIND_SONOFF and therm.get("device_backup") and "auto" in modes:
            return "auto"
        if "heat" in modes:
            return "heat"
        return next((m for m in modes if m != "off"), "heat")

    @staticmethod
    def _is_cloud(therm: dict, state) -> bool:
        return therm.get("kind") == KIND_TADO or str(
            state.attributes.get("attribution", "")).lower().startswith("data provided by tado")

    async def _apply(self, therm: dict, decision: Decision, now: datetime, force: bool = False) -> None:
        eid = therm["entity_id"]
        state = self.hass.states.get(eid)
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return
        ts = self.tstates.setdefault(eid, ThermostatState())
        hvac = self._target_hvac(therm, state, decision)
        temp = None
        is_cloud = self._is_cloud(therm, state)
        # every tado cloud command counts against tado's small daily limit: closing early
        # costs two commands per cycle, so only with Auto-Assist
        thrifty = is_cloud and not self.settings.get("tado_auto_assist")
        if therm.get("schedule") and decision.reason in ("schedule", "night"):
            own = scheduled_state(therm["schedule"], self.cfg.get("night_setback"), now, self.manager.day_remap)
            decision = Decision(decision.control, decision.hvac, own.temp, decision.reason, own.next_change)
        if hvac != "off" and decision.temp is not None and self._brake and not thrifty and self.current_temperature is not None:
            # almost warm: close the valve now, the radiator keeps heating for a while
            decision = Decision(decision.control, decision.hvac,
                                brake_setpoint(self.current_temperature, decision.temp,
                                               low=float(self.settings["frost_temp"])),
                                decision.reason, decision.until)
        if hvac == "auto" and (decision.reason not in ("schedule", "night") or self._brake or ts.auto_tries >= 3):
            # Sonoff backup: in "auto" it follows its own uploaded schedule, and writing a setpoint
            # switches it to manual ("heat") – which SmartHeat then switched back to "auto" again
            # every 15 minutes. So "auto" only to follow the plan; anything else (boost, brake, away,
            # or a device that keeps refusing auto / runs another schedule) in plain "heat".
            hvac = "heat"
        if hvac != "off" and decision.temp is not None:
            lo = float(state.attributes.get("min_temp", 4))
            hi = float(state.attributes.get("max_temp", 35))
            step = float(state.attributes.get("target_temp_step") or 0.5)
            comp = self.sensor_comp(therm, state, decision, now) if hvac == "heat" else 0.0
            temp = min(hi, max(lo, round((decision.temp + float(therm.get("offset", 0)) + comp) / step) * step))

        actual_hvac = state.state
        actual_temp = state.attributes.get("temperature")
        # the Sonoff backup wants "auto" (own schedule if HA is down); if the device keeps
        # going back to "heat" after a few tries, accept that instead of fighting forever
        strict = hvac == "auto" and therm.get("kind") == KIND_SONOFF and ts.auto_tries < 3
        mode_ok = actual_hvac == hvac if strict else _same_mode(actual_hvac, hvac, therm.get("kind"))
        if hvac == "heat" and actual_hvac == "auto" and therm.get("kind") == KIND_SONOFF and therm.get("device_backup"):
            mode_ok = False     # boost/brake: leave its own schedule, or that overwrites the setpoint
        if strict and ts.hvac == "auto" and ts.sent_at and not force and (
                actual_hvac == "heat" or (actual_temp is not None and temp is not None and abs(float(actual_temp) - temp) >= 0.05)):
            # refused auto, or its own schedule shows another temperature
            if now - ts.sent_at >= timedelta(minutes=float(self.settings["resync_minutes"])):
                ts.auto_tries += 1
        matches = mode_ok and (temp is None or (actual_temp is not None and abs(float(actual_temp) - temp) < 0.05))
        same_as_sent = ts.hvac == hvac and ts.temp == temp
        if matches:
            if ts.temp != temp:
                ts.remember(now, temp)
            ts.hvac, ts.temp = hvac, temp
            ts.mismatch_since = None
            return
        if ts.mismatch_since is None:
            ts.mismatch_since = now
        if same_as_sent and not force and ts.sent_at:
            # Sent before but the device does not report it: resend after a while.
            resync = float(self.settings["resync_minutes"])
            if thrifty:
                resync = max(resync, 60.0)   # cloud state arrives late anyway
            if now - ts.sent_at < timedelta(minutes=resync):
                return
        if is_cloud:
            important = not mode_ok or temp is None or actual_temp is None or abs(float(actual_temp) - temp) >= 1.0
            calls = (1 if not mode_ok else 0) + (1 if temp is not None else 0)
            if not self.manager.tado_budget_allows(important, calls):
                return
        min_interval = float(self.settings["cloud_min_interval"]) if is_cloud else 0
        if min_interval and ts.sent_at and (now - ts.sent_at).total_seconds() < min_interval:
            if ts.pending_handle is None:
                wait = min_interval - (now - ts.sent_at).total_seconds() + 1

                @callback
                def _later(_now) -> None:
                    ts.pending_handle = None
                    self.hass.async_create_task(self.async_evaluate())

                ts.pending_handle = async_call_later(self.hass, wait, _later)
            return

        ts.hvac, ts.temp, ts.sent_at = hvac, temp, now
        ts.remember(now, temp)
        if is_cloud:
            self.manager.tado_count((1 if not mode_ok else 0) + (1 if temp is not None else 0))
        try:
            if not mode_ok:
                await self._call("set_hvac_mode", {"entity_id": eid, "hvac_mode": hvac})
            if temp is not None and not (hvac == "auto" and therm.get("kind") == KIND_SONOFF):
                await self._call("set_temperature", {"entity_id": eid, "temperature": temp})
            self.last_error = None
        except Exception as err:  # noqa: BLE001 - keep the room running
            self.last_error = f"{eid}: {err}"
            _LOGGER.warning("SmartHeat could not control %s: %s", eid, err)

    async def _call(self, service: str, data: dict) -> None:
        await self.hass.services.async_call("climate", service, data, blocking=True)

    # ------------------------------------------------------- device schedules
    def device_schedule_payloads(self) -> list[dict]:
        cfg = self.cfg
        out = []
        for therm in cfg.get("thermostats", []):
            kind = therm.get("kind")
            if kind not in BACKUP_KINDS:
                continue
            schedule = therm.get("schedule") or self.schedule
            night = cfg.get("night_setback")
            if kind == KIND_SONOFF:
                payload, warnings = to_sonoff_trvzb(schedule, night)
            else:
                payload, warnings = to_aqara_e1(schedule, night)
            out.append({
                "entity_id": therm["entity_id"],
                "kind": kind,
                "enabled": bool(therm.get("device_backup")),
                "z2m_name": therm.get("z2m_name"),
                "topic": f"{self.settings['z2m_base_topic']}/{therm.get('z2m_name')}/set",
                "payload": payload,
                "warnings": warnings,
            })
        return out

    def _has_entity_key(self, entity_id: str, key: str) -> bool:
        """True if the thermostat's device has an entity whose unique_id contains key."""
        dev = entity_device_id(self.hass, entity_id)
        if not dev:
            return False
        reg = er.async_get(self.hass)
        return any(key in (e.unique_id or "") for e in er.async_entries_for_device(reg, dev))

    async def async_push_device_schedules(self, only: str | None = None) -> list[dict]:
        results = []
        has_mqtt = self.hass.services.has_service("mqtt", "publish")
        pushes = self.manager.store.runtime.setdefault("device_push", {})
        for item in self.device_schedule_payloads():
            if only and item["entity_id"] != only:
                continue
            if not item["enabled"]:
                continue
            eid = item["entity_id"]
            if not item["z2m_name"]:
                item["result"] = "Der Gerätename aus Zigbee2MQTT fehlt (unter „Erweitert“ eintragen)."
                pushes[eid] = {"at": dt_util.now().isoformat(), "status": "failed",
                               "message": item["result"], "warnings": item["warnings"]}
            elif not has_mqtt:
                item["result"] = "MQTT ist in Home Assistant nicht eingerichtet."
                pushes[eid] = {"at": dt_util.now().isoformat(), "status": "failed",
                               "message": item["result"], "warnings": item["warnings"]}
            else:
                await self._publish(item["topic"], item["payload"])
                if item["kind"] == KIND_SONOFF and not self._has_entity_key(eid, "weekly_schedule_monday"):
                    # older Zigbee2MQTT: composite format
                    await self._publish(item["topic"], sonoff_legacy_payload(item["payload"]))
                item["result"] = "gesendet"
                pushes[eid] = {"at": dt_util.now().isoformat(), "status": "pending",
                               "message": "Warte auf Bestätigung vom Thermostat …",
                               "warnings": item["warnings"]}
                self.hass.async_create_background_task(
                    self._verify_push(item), f"smartheat verify {eid}"
                )
            results.append(item)
        self.manager.store.async_delay_save_runtime()
        self._notify()
        return results

    async def _publish(self, topic: str, payload: dict) -> None:
        await self.hass.services.async_call(
            "mqtt", "publish", {"topic": topic, "payload": json.dumps(payload)}, blocking=True
        )

    async def _mqtt_subscribe(self, topic: str, cb):
        """Subscribe to an MQTT topic; returns an unsubscribe callable or None."""
        try:
            from homeassistant.components import mqtt  # noqa: PLC0415
            return await mqtt.async_subscribe(self.hass, topic, cb)
        except Exception as err:  # noqa: BLE001 - mqtt not available
            _LOGGER.debug("SmartHeat: cannot subscribe to %s: %s", topic, err)
            return None

    async def _verify_push(self, item: dict, timeout: float = VERIFY_TIMEOUT, retry: bool = True) -> None:
        eid, kind, name = item["entity_id"], item["kind"], item["z2m_name"]
        base = self.settings["z2m_base_topic"]
        done = asyncio.Event()
        outcome: dict = {}

        @callback
        def _on_state(msg) -> None:
            try:
                data = json.loads(msg.payload)
            except (ValueError, TypeError):
                return
            if not isinstance(data, dict):
                return
            res = payload_confirmed(kind, item["payload"], data)
            if res is True:
                outcome.update(status="confirmed", message="Vom Thermostat bestätigt.")
                done.set()
            elif res is False:
                outcome.update(status="failed", message="Das Thermostat meldet einen anderen Zeitplan zurück.")

        @callback
        def _on_log(msg) -> None:
            try:
                data = json.loads(msg.payload)
            except (ValueError, TypeError):
                return
            text = str(data.get("message", "")) if isinstance(data, dict) else ""
            if data.get("level") == "error" and name in text and "schedule" in text:
                outcome.update(status="failed", message=f"Zigbee2MQTT meldet einen Fehler: {text}")
                done.set()

        unsubs = [u for u in (
            await self._mqtt_subscribe(f"{base}/{name}", _on_state),
            await self._mqtt_subscribe(f"{base}/bridge/logging", _on_log),
        ) if u]
        if not unsubs:
            outcome.update(status="sent", message="Gesendet. Eine Bestätigung ist ohne MQTT-Integration nicht möglich.")
        else:
            try:
                await asyncio.wait_for(done.wait(), timeout)
            except TimeoutError:
                pass
            finally:
                for u in unsubs:
                    u()
            if not outcome:
                outcome.update(status="unconfirmed", message=(
                    "Keine Rückmeldung vom Thermostat. Es schläft eventuell – "
                    + ("neuer Versuch in 10 Minuten." if retry else "bitte später erneut übertragen.")
                ))
        entry = self.manager.store.runtime.setdefault("device_push", {}).get(eid, {})
        entry.update(outcome, checked=dt_util.now().isoformat())
        if outcome["status"] == "failed" or (outcome["status"] == "unconfirmed" and not retry):
            st = self.hass.states.get(eid)
            self.manager.async_fire_event("push_failed", self.area_id, entity_id=eid,
                                          name=st.name if st else eid, message=outcome["message"])
        self.manager.store.runtime["device_push"][eid] = entry
        self.manager.store.async_delay_save_runtime()
        self._notify()
        if outcome["status"] == "unconfirmed" and retry and self.area_id in self.manager.rooms:
            @callback
            def _retry(_now) -> None:
                if self.manager.rooms.get(self.area_id) is self:
                    self.hass.async_create_task(self._retry_push(eid))
            self._unsubs.append(async_call_later(self.hass, 600, _retry))

    async def _retry_push(self, eid: str) -> None:
        for item in self.device_schedule_payloads():
            if item["entity_id"] == eid and item["enabled"] and item["z2m_name"]:
                await self._publish(item["topic"], item["payload"])
                await self._verify_push(item, retry=False)

    def _mismatch_text(self, entity_id: str, st) -> str | None:
        """Explain if a thermostat has not taken over the desired value for 10+ minutes."""
        ts = self.tstates.get(entity_id)
        if not ts or not ts.mismatch_since or st is None:
            return None
        if dt_util.now() - ts.mismatch_since < timedelta(minutes=10):
            return None
        if st.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return "Thermostat ist nicht erreichbar."
        if ts.hvac == "off" and st.state != "off":
            return "Thermostat sollte aus sein, ist aber an."
        if ts.hvac != "off" and st.state == "off":
            return "Thermostat sollte heizen, ist aber ausgeschaltet."
        dev = st.attributes.get("temperature")
        temp_ok = ts.temp is None or (dev is not None and abs(float(dev) - ts.temp) < 0.05)
        therm = next((t for t in self.cfg.get("thermostats", []) if t["entity_id"] == entity_id), {})
        if not _same_mode(st.state, ts.hvac, therm.get("kind")):
            return (f"Thermostat steht auf „{MODE_DE.get(st.state, st.state)}“ statt "
                    f"„{MODE_DE.get(ts.hvac, ts.hvac)}“.")
        if not temp_ok and dev is not None:
            return f"Thermostat steht auf {float(dev):.1f} °C statt {ts.temp:.1f} °C.".replace(".", ",")
        # everything fits by now – the warning was stale
        ts.mismatch_since = None
        return None

    # ------------------------------------------------------------------ status
    def status(self) -> dict:
        d = self.decision
        ov = self.override
        therms = []
        for t in self.cfg.get("thermostats", []):
            st = self.hass.states.get(t["entity_id"])
            push = self.manager.store.runtime.get("device_push", {}).get(t["entity_id"])
            therms.append({
                **{k: t.get(k) for k in ("entity_id", "kind", "z2m_name", "device_backup")},
                "name": st.name if st else t["entity_id"],
                "available": bool(st and st.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN)),
                "hvac": st.state if st else None,
                "target": st.attributes.get("temperature") if st else None,
                "current": st.attributes.get("current_temperature") if st else None,
                "action": st.attributes.get("hvac_action") if st else None,
                "heating": self.thermostat_heating(t["entity_id"])[0],
                "heating_inferred": self.thermostat_heating(t["entity_id"])[1],
                "mismatch": self._mismatch_text(t["entity_id"], st),
                "early_close": bool(self._brake and self.decision and self.decision.temp is not None
                                    and self.tstates.get(t["entity_id"]) and self.tstates[t["entity_id"]].temp is not None
                                    and self.tstates[t["entity_id"]].temp < self.decision.temp),
                "external": self.manager.store.runtime.get("external", {}).get(t["entity_id"]),
                "battery": self._battery(t["entity_id"]),
                "device_push": push,
            })
        return {
            "area_id": self.area_id,
            "enabled": self.cfg.get("enabled", True),
            "mode": self.cfg.get("mode", "auto"),
            "current_temperature": self.current_temperature,
            "temperature_source": self.room_temperature_source()[1] or ("thermostat" if self.current_temperature is not None else None),
            "current_humidity": self.current_humidity,
            "target": d.temp if d and d.hvac != "off" else None,
            "hvac": d.hvac if d else None,
            "reason": d.reason if d else None,
            "until": d.until.isoformat() if d and d.until else None,
            "next_temp": self.scheduled.next_temp if self.scheduled else None,
            "window_open": self.window_open,
            "window_raw_open": self._window_raw_open,
            "window_open_since": self.window_open_since.isoformat() if self.window_open_since else None,
            "window_entities": self.window_entities,
            "temperature_entities": self.temp_entities,
            "humidity_entities": self.humidity_entities,
            "override": ov,
            "thermostats": therms,
            "heating": any(t["heating"] for t in therms),
            "error": self.last_error,
            "boost": d.boost if d else 0,
            "preheat_minutes": d.preheat_minutes if d else None,
            "heat_rate": self.heat_rate()[0],
            "heat_rate_learned": self.heat_rate()[1],
            "overshoot": self._overshoot_status(),
            "humidity_word": comfort_word(self.current_humidity),
            "humidity_max": float(self.cfg.get("humidity_max") or self.settings["humidity_max"]),
            "absolute_humidity": (
                round(absolute_humidity(self.current_temperature, self.current_humidity), 1)
                if self.current_temperature is not None and self.current_humidity is not None else None
            ),
            "mould": (
                None if self.mould is None else {"level": self.mould.level, "surface_temp": self.mould.surface_temp,
                 "surface_rh": self.mould.surface_rh, "dew_point": self.mould.dew_point}
                if self.mould else None
            ),
            "ventilation": (
                {"recommended": self.advice.recommended, "level": self.advice.level,
                 "reason": self.advice.reason, "minutes": self.advice.minutes,
                 "rh_after": self.advice.rh_after, "outdoor_known": self.manager.outdoor_humidity is not None,
                 "rest_until": r.isoformat() if (r := self.ventilation_rest_until()) else None,
                 "airing": ({"since": self._airing["start"].isoformat(), "planned": self._airing["planned"],
                             "rh_after": self._airing.get("rh_after"), "done": self._airing["sent"]}
                            if self._airing else None)}
                if self.advice else None
            ),
            "window_raw_open_since": self._raw_open_since.isoformat() if self._raw_open_since else None,
            "window_by_drop": self.drop_active(),
            "window_from": self.window_from,
            "sensor_gap": self.sensor_gap(),
            "log": self.decision_log()[-20:],
            "base_heat": self._base_heat_status(),
            "health": [i.as_dict() for i in self.health.values()],
            "no_heat": self.no_heat,
            "silent_thermostats": self.link_status(),
            "valve_problems": self.valve_problems(),
            "sensor_comp": {e: v["v"] for e, v in self._comp.items() if v.get("v")},
            "co2": self.co2,
            "co2_entities": self.co2_entities,
            "pv_ac": self.manager.pv.ac_active(self.area_id),
            "ac_unit": self._ac_unit_status(),
            "profile": self.manager.active_profile(),
            "drop_until": self._drop_until.isoformat() if self.drop_active() else None,
            "today": {k: v for k, v in self._counters(dt_util.now()).items() if k != "date"},
        }

    @callback
    def _notify(self) -> None:
        async_dispatcher_send(self.hass, SIGNAL_UPDATE, self.area_id)
