"""Air conditioners per floor/room group: heat (support, cheaper, solar) and cool.

The pure decisions live in ac.py. This part reads Home Assistant, sends the
commands and keeps out of the way when somebody uses the AC by hand.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .ac import HEAT_MODES, UnitInputs, decide_unit, heat_cost_ac, heat_cost_oil
from .house_energy import _float

_LOGGER = logging.getLogger(__name__)

HANDS_OFF = timedelta(hours=3)        # after somebody changed the AC by hand
OWN_GRACE = timedelta(minutes=2)


def normalize_units(raw: list | None, known_rooms: set[str] | None = None) -> list[dict]:
    out, seen = [], set()
    for i, u in enumerate(raw or []):
        if not isinstance(u, dict) or not str(u.get("entity") or "").startswith("climate."):
            continue
        uid = str(u.get("id") or f"u{i + 1}")
        if uid in seen:
            uid = f"{uid}_{i}"
        seen.add(uid)
        rooms = [r for r in (u.get("rooms") or []) if known_rooms is None or r in known_rooms]
        out.append({
            "id": uid, "entity": u["entity"], "name": str(u.get("name") or "") or u["entity"],
            "rooms": rooms,
            "heat_mode": u.get("heat_mode") if u.get("heat_mode") in HEAT_MODES else "support",
            "cool": bool(u.get("cool", True)), "pv": bool(u.get("pv", True)),
            "power": float(u.get("power") or 900),
        })
    return out


class AcController:
    def __init__(self, hass: HomeAssistant, manager) -> None:
        self.hass = hass
        self.manager = manager
        self.decisions: dict[str, dict] = {}
        self._gap_since: dict[str, datetime] = {}

    @property
    def settings(self) -> dict:
        return self.manager.store.settings

    @property
    def rt(self) -> dict:
        return self.manager.store.runtime.setdefault("ac", {})

    def units(self) -> list[dict]:
        return normalize_units(self.settings.get("ac_units"), set(self.manager.rooms))

    # ---------------------------------------------------------------- inputs
    def power_price(self) -> float | None:
        s = self.settings
        v = _float(self.hass, s.get("power_price_entity")) if s.get("power_price_entity") else None
        return v if v is not None else (float(s["power_price"]) if s.get("power_price") else None)

    def costs(self) -> dict:
        s = self.settings
        out = self.manager.outdoor_temp
        oil = heat_cost_oil(float(s.get("oil_price") or 0) or None, float(s["boiler_efficiency"]))
        ac = heat_cost_ac(self.power_price(), out, float(s["ac_cop7"]))
        return {"oil": round(oil, 3) if oil else None, "ac": round(ac, 3) if ac else None,
                "cheaper": bool(oil and ac and ac < oil * 0.9)}

    def _room_values(self, unit: dict) -> tuple[float | None, float | None, bool]:
        curs, targets, window = [], [], False
        for area_id in unit["rooms"]:
            room = self.manager.rooms.get(area_id)
            if room is None:
                continue
            if room._window_raw_open or room.window_open or room.window_from:
                window = True
            if room.current_temperature is not None:
                curs.append(room.current_temperature)
            d = room.decision
            if d and d.control and d.hvac == "heat" and d.temp is not None and d.reason not in ("exercise", "season_off"):
                # while the AC is the main heat source the radiators run lower – use the real target
                targets.append(d.temp + (float(self.settings["pv_trv_reduce"]) if d.reason == "pv" else 0.0))
        avg = lambda v: round(sum(v) / len(v), 2) if v else None  # noqa: E731
        return avg(curs), avg(targets), window

    def _cool_allowed_now(self, now: datetime) -> bool:
        s = self.settings
        if s.get("ac_cool_night", True):
            return True
        h = now.hour + now.minute / 60
        start, end = 22.0, 6.0
        return not (h >= start or h < end)

    def inputs(self, unit: dict, now: datetime) -> UnitInputs:
        s = self.settings
        avg_cur, avg_target, window = self._room_values(unit)
        uid = unit["id"]
        gap = (avg_target - avg_cur) if avg_target is not None and avg_cur is not None else None
        if gap is not None and gap >= float(s["ac_support_gap"]):
            self._gap_since.setdefault(uid, now)
        else:
            self._gap_since.pop(uid, None)
        long_enough = uid in self._gap_since and now - self._gap_since[uid] >= timedelta(minutes=float(s["ac_support_minutes"]))
        return UnitInputs(
            heating_season=not self.manager.out_of_season(),
            avg_cur=avg_cur, avg_target=avg_target, window_open=window,
            someone_home=self.manager.presence in ("home", "returning") or not s.get("presence_enabled"),
            pv_on=unit["pv"] and f"acu:{uid}" in self.manager.pv.state.on,
            outdoor=self.manager.outdoor_temp, heat_mode=unit["heat_mode"], cheaper=self.costs()["cheaper"],
            support_gap=float(s["ac_support_gap"]), gap_long_enough=long_enough,
            cool_enabled=unit["cool"] and bool(s.get("ac_cool_enabled", True)),
            cool_start=float(s["ac_cool_start"]), cool_target=float(s["ac_cool_target"]),
            cool_pv=bool(s.get("ac_cool_pv", True)), cool_allowed_now=self._cool_allowed_now(now),
            min_outdoor_heat=float(s["ac_min_outdoor"]),
            running=(self.rt.get(uid) or {}).get("running"),
            pv_boost=float(s["pv_ac_boost"]),
        )

    def pv_allowed(self, unit: dict) -> bool:
        """May the PV controller switch this unit on?"""
        if not unit["pv"] or self._hands_off(unit["id"]):
            return False
        i = self.inputs(unit, dt_util.now())
        i.pv_on = True
        d = decide_unit(i)
        return d.reason in ("pv", "cool_pv", "cool")

    # ---------------------------------------------------------------- control
    def _hands_off(self, uid: str) -> bool:
        until = (self.rt.get(uid) or {}).get("hands_off")
        return bool(until and dt_util.parse_datetime(until) > dt_util.now())

    def reduces_radiators(self, area_id: str) -> bool:
        """Radiators go lower while the AC is the main heat source (sun or cheaper)."""
        for unit in self.units():
            if area_id in unit["rooms"] and (self.decisions.get(unit["id"]) or {}).get("reason") in ("pv", "cheaper"):
                return True
        return False

    async def async_tick(self, now: datetime) -> None:
        units = self.units()
        for unit in units:
            await self._handle(unit, now)
        for uid in list(self.decisions):
            if uid not in {u["id"] for u in units}:
                self.decisions.pop(uid, None)

    async def _handle(self, unit: dict, now: datetime) -> None:
        uid, eid = unit["id"], unit["entity"]
        st = self.hass.states.get(eid)
        rt = self.rt.setdefault(uid, {})
        if st is None or st.state in ("unavailable", "unknown"):
            self.decisions[uid] = {"reason": None, "mode": None, "unavailable": True}
            return
        # somebody changed the AC by hand while SmartHeat runs it -> hands off for a while
        if rt.get("running") and rt.get("sent_at"):
            sent_at = dt_util.parse_datetime(rt["sent_at"])
            want_mode = rt["running"].split(":")[0]
            changed = st.state != want_mode or (
                rt.get("temp") is not None and st.attributes.get("temperature") is not None
                and abs(float(st.attributes["temperature"]) - float(rt["temp"])) >= 0.5)
            if changed and now - sent_at <= OWN_GRACE:
                return                      # our own command may still be on its way – look again next minute
            if changed:
                _LOGGER.info("SmartHeat: %s wurde von Hand verstellt – SmartHeat hält sich 3 Stunden raus", eid)
                rt.clear()
                rt["hands_off"] = (now + HANDS_OFF).isoformat()
                self.decisions[uid] = {"reason": "manual", "mode": st.state}
                self.manager.store.async_delay_save_runtime()
                return
        if self._hands_off(uid):
            self.decisions[uid] = {"reason": "manual", "mode": st.state}
            return
        if not rt.get("running") and st.state not in ("off",):
            # running by hand (not started by SmartHeat): leave it alone
            self.decisions[uid] = {"reason": "manual", "mode": st.state}
            return
        d = decide_unit(self.inputs(unit, now))
        self.decisions[uid] = {"reason": d.reason, "mode": d.mode, "target": d.target}
        if d.mode is None:
            if rt.get("running"):
                await self._call("set_hvac_mode", {"entity_id": eid, "hvac_mode": "off"})
                rt.clear()
                self.manager.store.async_delay_save_runtime()
                await self._evaluate_rooms(unit)
            return
        want = f"{d.mode}:{d.reason}"
        modes = st.attributes.get("hvac_modes") or []
        if d.mode not in modes:
            self.decisions[uid]["error"] = f"Gerät kann nicht „{d.mode}“"
            return
        need_mode = st.state != d.mode
        need_temp = st.attributes.get("temperature") is None or abs(float(st.attributes["temperature"]) - d.target) >= 0.25
        if need_mode:
            await self._call("set_hvac_mode", {"entity_id": eid, "hvac_mode": d.mode})
        if need_temp or need_mode:
            await self._call("set_temperature", {"entity_id": eid, "temperature": d.target})
        changed = rt.get("running") != want
        if need_mode or need_temp or changed:
            rt.update({"running": want, "temp": d.target, "sent_at": now.isoformat()})
            self.manager.store.async_delay_save_runtime()
        if changed:
            await self._evaluate_rooms(unit)
            self.manager.hass.bus.async_fire("smartheat_event", {"type": "ac", "unit": uid, "mode": d.mode, "reason": d.reason})
        self._count(unit, d.mode, d.reason, now)

    def _count(self, unit: dict, mode: str, reason: str | None, now: datetime) -> None:
        days = self.manager.store.runtime.setdefault("ac_days", {})
        key = now.date().isoformat()
        day = days.setdefault(key, {})
        k = "cool" if mode == "cool" else ("heat_pv" if reason == "pv" else "heat")
        day[k] = day.get(k, 0) + 1
        day[f"{k}_kwh"] = round(day.get(f"{k}_kwh", 0.0) + unit["power"] / 60000, 3)
        for old in sorted(days)[:-60]:
            days.pop(old, None)

    async def _evaluate_rooms(self, unit: dict) -> None:
        for area_id in unit["rooms"]:
            room = self.manager.rooms.get(area_id)
            if room:
                await room.async_evaluate()

    async def _call(self, service: str, data: dict) -> None:
        try:
            await self.hass.services.async_call("climate", service, data, blocking=True)
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("SmartHeat Klima: climate.%s fehlgeschlagen: %s", service, err)

    def status(self) -> dict:
        units = []
        now = dt_util.now()
        for u in self.units():
            avg_cur, avg_target, window = self._room_values(u)
            st = self.hass.states.get(u["entity"])
            d = self.decisions.get(u["id"]) or {}
            units.append({**u, "avg": avg_cur, "avg_target": avg_target, "window": window,
                          "state": st.state if st else None,
                          "set_temp": st.attributes.get("temperature") if st else None,
                          "reason": d.get("reason"), "mode": d.get("mode"), "target": d.get("target"),
                          "error": d.get("error"), "hands_off": (self.rt.get(u["id"]) or {}).get("hands_off")})
        days = self.manager.store.runtime.get("ac_days", {})
        today = days.get(now.date().isoformat(), {})
        return {"units": units, "costs": self.costs(), "today": today,
                "days": [{"date": k, **v} for k, v in sorted(days.items())[-30:]],
                "cooling_season": self.manager.out_of_season()}
