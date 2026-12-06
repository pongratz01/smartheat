"""Air conditioners per floor/room group: heat (support, cheaper, solar) and cool.

The pure decisions live in ac.py. This part reads Home Assistant, sends the
commands and keeps out of the way when somebody uses the AC by hand.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .ac import (HEAT_MODES, UnitInputs, counter_delta, decide_unit, heat_cost_ac, heat_cost_oil,
                 learn_power, pick_kwh)
from .house_energy import _float
from .schedule import DAYS, fmt_hm, parse_hm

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
            "offset": (None if u.get("offset") in (None, "", "auto") else max(0.0, min(6.0, float(u["offset"])))),
            "beep": bool(u.get("beep", True)),           # switch the AC's beep off after switching on
            "beep_entity": str(u.get("beep_entity") or ""),
            # measured power / energy of the device: "" = find on the device, "none" = do not use
            "power_entity": str(u.get("power_entity") or ""),
            "energy_entity": str(u.get("energy_entity") or ""),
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
                targets.append(d.temp + (float(self.settings["pv_trv_reduce"]) if d.reason in ("pv", "ac") else 0.0))
        avg = lambda v: round(sum(v) / len(v), 2) if v else None  # noqa: E731
        return avg(curs), avg(targets), window

    def _cool_allowed_now(self, now: datetime) -> bool:
        s = self.settings
        if s.get("ac_cool_night", True):
            return True
        h = now.hour + now.minute / 60
        start, end = 22.0, 6.0
        return not (h >= start or h < end)

    def heat_window(self, day) -> tuple[int, int] | None:
        """(from, until) in minutes for a date – free days (holidays) use their profile day."""
        idx = self.manager.day_remap.get(day, day.weekday())
        w = (self.settings.get("ac_heat_times") or {}).get(DAYS[idx]) or {}
        try:
            return parse_hm(w["from"]), parse_hm(w["until"])
        except (KeyError, TypeError, ValueError):
            return None

    def heat_allowed_now(self, now: datetime) -> bool:
        """Heating with the AC only in the day window of the weekday – not while asleep."""
        m = now.hour * 60 + now.minute
        today = self.heat_window(now.date())
        if today is None or today[0] == today[1]:
            return True
        start, end = today
        if start <= m and (m < end or end < start):
            return True                                  # until after midnight counts from the evening
        yday = self.heat_window(now.date() - timedelta(days=1))
        return bool(yday and yday[1] < yday[0] and m < yday[1])

    def heat_from_next(self, now: datetime) -> str | None:
        """Start of today's window, or tomorrow's when today's is over (for the panel)."""
        m = now.hour * 60 + now.minute
        w = self.heat_window(now.date())
        if w and m < w[0]:
            return fmt_hm(w[0])
        w = self.heat_window(now.date() + timedelta(days=1))
        return fmt_hm(w[0]) if w else None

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
            heat_allowed_now=self.heat_allowed_now(now),
            wood_on=self.wood_blocks(),
        )

    def wood_blocks(self) -> bool:
        """The wood stove heats: free heat, so the ACs do not heat in addition."""
        return bool(self.settings.get("ac_wood_block", True)) and self.manager.storage.wood_active()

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

    def reduces_radiators(self, area_id: str) -> str | None:
        """Radiators go lower while the AC is the main heat source: "pv" (solar) or "ac" (cheaper)."""
        for unit in self.units():
            if area_id in unit["rooms"]:
                d = self.decisions.get(unit["id"]) or {}
                running = (self.rt.get(unit["id"]) or {}).get("running") or ""
                if not running and self._cheaper_pause(unit):
                    return "ac_pause"       # short pause of the AC – the radiators stay low meanwhile
                if d.get("waiting") or d.get("error") or not running.startswith("heat"):
                    continue                # only while the AC really heats – otherwise the radiators do it
                reason = d.get("reason")
                if reason == "pv":
                    return "pv"
                if reason == "cheaper":
                    return "ac"
        return None

    def _cheaper_pause(self, unit: dict) -> bool:
        """The AC stopped because the rooms were warm enough ("cheaper" mode) and will start
        again by itself: the radiators keep low instead of jumping up for every pause (oil and
        a cloud command each time). They take over as soon as the rooms are clearly too cold or
        the AC is no longer the cheaper heat."""
        uid = unit["id"]
        if self.rt.get(f"{uid}_stopped_reason") != "cheaper" or self._hands_off(uid):
            return False
        st = self.hass.states.get(unit["entity"])
        if st is None or st.state != "off":
            return False
        i = self.inputs(unit, dt_util.now())
        if (not i.heating_season or not i.heat_allowed_now or i.wood_on or i.window_open or not i.someone_home or not i.cheaper
                or unit["heat_mode"] != "cheaper" or i.avg_cur is None or i.avg_target is None
                or (i.outdoor is not None and i.outdoor < i.min_outdoor_heat)):
            return False
        return i.avg_cur >= i.avg_target - 0.5

    async def async_tick(self, now: datetime) -> None:
        units = self.units()
        for unit in units:
            await self._handle(unit, now)
            self._meter(unit, now)
        for uid in list(self.decisions):
            if uid not in {u["id"] for u in units}:
                self.decisions.pop(uid, None)

    # ------------------------------------------------------------ device helpers
    @staticmethod
    def _step(st) -> float:
        step = st.attributes.get("target_temp_step")
        try:
            return max(0.5, float(step)) if step else 1.0     # most ACs: whole degrees
        except (TypeError, ValueError):
            return 1.0

    def _setpoint(self, unit: dict, st, mode: str, target: float, avg_cur: float | None) -> float:
        """Value for the AC. Its own sensor sits up under the ceiling and reads warmer than
        the rooms – in heat mode SmartHeat adds that difference (measured when starting),
        otherwise the AC would think it is warm enough and never run."""
        offset = 0.0
        if mode == "heat":
            if unit.get("offset") is not None:
                offset = float(unit["offset"])
            else:
                ac_cur = st.attributes.get("current_temperature")
                if ac_cur is not None and avg_cur is not None:
                    offset = max(0.0, min(5.0, float(ac_cur) - avg_cur))
                else:
                    offset = 2.0
        step = self._step(st)
        value = round((target + offset) / step) * step
        lo = float(st.attributes.get("min_temp") or 16)
        hi = float(st.attributes.get("max_temp") or 30)
        return max(lo, min(hi, value))

    # ------------------------------------------------------------ measured power / energy
    @property
    def meter(self) -> dict:
        return self.manager.store.runtime.setdefault("ac_meter", {})

    def meter_entities(self, unit: dict) -> tuple[str | None, str | None]:
        """Power (W) and energy counter (kWh) sensors of the AC – Midea: "Echtzeit-Leistung"
        and "Gesamtenergieverbrauch" – found on the same device unless set by hand."""
        cache = self.rt.setdefault("_meter_ents", {})
        if unit["entity"] not in cache or not any(cache[unit["entity"]]):
            # not found yet: look again (after a restart the device's sensors may come later)
            cache[unit["entity"]] = self._find_meters(unit["entity"])
        found_p, found_e = cache[unit["entity"]]
        p = None if unit.get("power_entity") == "none" else (unit.get("power_entity") or found_p or None)
        e = None if unit.get("energy_entity") == "none" else (unit.get("energy_entity") or found_e or None)
        return p, e

    def _find_meters(self, entity_id: str) -> list:
        from homeassistant.helpers import entity_registry as er  # noqa: PLC0415
        reg = er.async_get(self.hass)
        ent = reg.async_get(entity_id)
        if not ent or not ent.device_id:
            return ["", ""]
        best_p, best_e = (0, ""), (0, "")
        for e in er.async_entries_for_device(reg, ent.device_id):
            if e.domain != "sensor" or e.disabled_by:
                continue
            st = self.hass.states.get(e.entity_id)
            attrs = st.attributes if st else {}
            dc = (e.device_class or e.original_device_class or attrs.get("device_class") or "")
            unit = (attrs.get("unit_of_measurement") or e.unit_of_measurement or "")
            text = f"{e.entity_id} {e.original_name or ''} {e.name or ''} {e.translation_key or ''}".lower()
            if dc == "power" or unit in ("W", "kW"):
                score = 1 + 2 * any(k in text for k in ("realtime", "real_time", "echtzeit", "current_power", "leistung"))
                best_p = max(best_p, (score, e.entity_id))
            elif dc == "energy" or unit in ("kWh", "Wh"):
                score = 1 + 2 * any(k in text for k in ("total", "gesamt")) \
                    - 1 * any(k in text for k in ("current", "aktuell", "this_time", "today"))
                best_e = max(best_e, (score, e.entity_id))
        return [best_p[1], best_e[1]]

    def _reading(self, eid: str | None, kilo: bool) -> float | None:
        """Sensor value in W (kilo=False) or kWh (kilo=True), whatever unit the device uses."""
        st = self.hass.states.get(eid) if eid else None
        if st is None:
            return None
        try:
            v = float(st.state)
        except (TypeError, ValueError):
            return None
        u = st.attributes.get("unit_of_measurement")
        if kilo and u == "Wh":
            v /= 1000
        elif not kilo and u == "kW":
            v *= 1000
        return v

    def power_of(self, unit: dict) -> float:
        """Power for solar surplus and estimates: learned from the device once known, else as set."""
        m = self.meter.get(unit["id"]) or {}
        if m.get("pw") and m.get("n", 0) >= 20:
            return float(m["pw"])
        return float(unit["power"])

    def _meter(self, unit: dict, now: datetime) -> None:
        uid = unit["id"]
        p_eid, e_eid = self.meter_entities(unit)
        m = self.meter.setdefault(uid, {})
        running = (self.rt.get(uid) or {}).get("running") or ""
        st = self.hass.states.get(unit["entity"])
        if running:
            k = "cool" if running.startswith("cool") else ("heat_pv" if running.endswith(":pv") else "heat")
        else:
            k = "other" if st is not None and st.state not in ("off", "unavailable", "unknown") else "standby"
        day = self.manager.store.runtime.setdefault("ac_days", {}).setdefault(now.date().isoformat(), {})
        u = day.setdefault("units", {}).setdefault(uid, {})
        watts = self._reading(p_eid, kilo=False)
        m["w"] = watts
        if watts is not None:
            u[f"p_{k}"] = round(u.get(f"p_{k}", 0.0) + watts / 60000, 4)
            u[f"pm_{k}"] = u.get(f"pm_{k}", 0) + 1
            if k.startswith("heat") and watts > 80:
                m["pw"], m["n"] = learn_power(m.get("pw"), m.get("n", 0), watts)
        kwh = self._reading(e_eid, kilo=True)
        d = counter_delta(m.get("e"), kwh)
        if d:
            u[f"c_{k}"] = round(u.get(f"c_{k}", 0.0) + d, 4)
        if kwh is not None:
            m["e"] = kwh

    def measured(self, day: dict, uid: str | None = None) -> dict | None:
        """Measured electricity of one day (all units or one): kWh per use and cost."""
        units = day.get("units") or {}
        if uid is not None:
            units = {uid: units[uid]} if uid in units else {}
        if not units:
            return None
        out = {"heat": 0.0, "heat_pv": 0.0, "cool": 0.0, "other": 0.0, "standby": 0.0}
        sources = set()
        for x in units.values():
            for k in out:
                kwh, src = pick_kwh(x.get(f"c_{k}", 0.0), x.get(f"p_{k}", 0.0), x.get(f"pm_{k}", 0))
                out[k] += kwh
                if src != "none":
                    sources.add(src)
        if not sources:
            return None
        total = round(sum(out.values()), 2)
        price = self.power_price()
        return {**{k: round(v, 2) for k, v in out.items()}, "total": total,
                "cost": round(total * price, 2) if price else None,
                "source": "counter" if sources == {"counter"} else ("power" if sources == {"power"} else "mixed")}

    def _beep_entity(self, unit: dict) -> str | None:
        """The AC's 'Signalton' switch (Midea: prompt tone) – found on the same device."""
        if unit.get("beep") is False:
            return None
        if unit.get("beep_entity"):
            return unit["beep_entity"]
        cache = self.rt.setdefault("_beep", {})
        if unit["entity"] in cache:
            return cache[unit["entity"]] or None
        from homeassistant.helpers import entity_registry as er  # noqa: PLC0415
        reg = er.async_get(self.hass)
        ent = reg.async_get(unit["entity"])
        found = ""
        if ent and ent.device_id:
            for e in er.async_entries_for_device(reg, ent.device_id):
                if e.domain != "switch":
                    continue
                text = f"{e.entity_id} {e.original_name or ''} {e.name or ''} {e.translation_key or ''}".lower()
                if any(k in text for k in ("beep", "prompt", "signalton", "signal_ton", "buzzer", "tone", "piep")):
                    found = e.entity_id
                    break
        cache[unit["entity"]] = found
        return found or None

    async def _silence(self, unit: dict) -> None:
        eid = self._beep_entity(unit)
        st = self.hass.states.get(eid) if eid else None
        if st is not None and st.state == "on":
            try:
                await self.hass.services.async_call("switch", "turn_off", {"entity_id": eid}, blocking=True)
            except Exception as err:  # noqa: BLE001
                _LOGGER.debug("SmartHeat Klima: Signalton aus fehlgeschlagen: %s", err)

    async def async_on_ac_change(self, unit: dict, old, new) -> None:
        """Whoever switched the AC on: switch its beep off again (it comes back on with power)."""
        if new is None or new.state in ("off", "unavailable", "unknown"):
            return
        if old is None or old.state in ("off", "unavailable", "unknown"):
            await self._silence(unit)

    # ---------------------------------------------------------------- the loop
    async def _handle(self, unit: dict, now: datetime) -> None:
        s = self.settings
        uid, eid = unit["id"], unit["entity"]
        st = self.hass.states.get(eid)
        rt = self.rt.setdefault(uid, {})
        if st is None or st.state in ("unavailable", "unknown"):
            self.decisions[uid] = {"reason": None, "mode": None, "unavailable": True}
            return
        step = self._step(st)
        # somebody changed the AC by hand while SmartHeat runs it -> hands off for a while
        if rt.get("running") and rt.get("sent_at"):
            sent_at = dt_util.parse_datetime(rt["sent_at"])
            want_mode = rt["running"].split(":")[0]
            dev_t = st.attributes.get("temperature")
            changed = st.state != want_mode or (
                rt.get("temp") is not None and dev_t is not None
                and abs(float(dev_t) - float(rt["temp"])) > step / 2 + 0.01)
            if changed and now - sent_at <= OWN_GRACE:
                return                      # our own command may still be on its way
            if changed:
                _LOGGER.info("SmartHeat: %s wurde von Hand verstellt (%s, %s °C) – SmartHeat hält sich 3 Stunden raus",
                             eid, st.state, dev_t)
                rt.clear()
                self.rt.pop(f"{uid}_stopped_reason", None)
                rt["hands_off"] = (now + HANDS_OFF).isoformat()
                self.decisions[uid] = {"reason": "manual", "mode": st.state}
                self.manager.store.async_delay_save_runtime()
                return
        if self._hands_off(uid):
            self.decisions[uid] = {"reason": "manual", "mode": st.state}
            return
        if not rt.get("running") and st.state != "off":
            # switched on by somebody else (remote, app): leave it alone
            self.decisions[uid] = {"reason": "foreign", "mode": st.state}
            return
        inputs = self.inputs(unit, now)
        d = decide_unit(inputs)
        last = dt_util.parse_datetime(rt["sent_at"]) if rt.get("sent_at") else None
        started = dt_util.parse_datetime(rt["started"]) if rt.get("started") else None
        stopped = dt_util.parse_datetime(self.rt.get(f"{uid}_stopped")) if self.rt.get(f"{uid}_stopped") else None
        min_run = timedelta(minutes=float(s["ac_min_run"]))
        min_pause = timedelta(minutes=float(s["ac_min_pause"]))
        if d.mode is None:
            self.decisions[uid] = {"reason": None, "mode": None, "target": None}
            if rt.get("running"):
                # keep it running for the minimum time – on/off every few minutes wears it out
                quiet = inputs.heating_season and not inputs.heat_allowed_now and rt["running"].startswith("heat")
                wood = inputs.heating_season and inputs.wood_on and rt["running"].startswith("heat")
                if not inputs.window_open and not quiet and not wood and started and now - started < min_run:
                    self.decisions[uid] = {"reason": rt["running"].split(":")[1], "mode": rt["running"].split(":")[0],
                                           "target": rt.get("target"), "finishing": True}
                    return
                await self._silence(unit)
                await self._call("set_hvac_mode", {"entity_id": eid, "hvac_mode": "off"})
                self._cmd(uid, now)
                self.rt[f"{uid}_stopped_reason"] = ("quiet" if quiet else
                                                    rt["running"].split(":")[1] if ":" in rt["running"] else None)
                rt.clear()
                self.rt[f"{uid}_stopped"] = now.isoformat()
                self.manager.store.async_delay_save_runtime()
                await self._evaluate_rooms(unit)
            return
        self.decisions[uid] = {"reason": d.reason, "mode": d.mode, "target": d.target}
        modes = st.attributes.get("hvac_modes") or []
        if d.mode not in modes:
            self.decisions[uid]["error"] = f"Gerät kann nicht „{d.mode}“"
            return
        want = f"{d.mode}:{d.reason}"
        if not rt.get("running"):
            if stopped and now - stopped < min_pause:
                self.decisions[uid]["waiting"] = True     # short pause after the last run
                return
            setpoint = self._setpoint(unit, st, d.mode, d.target, inputs.avg_cur)
            await self._silence(unit)
            await self._call("set_hvac_mode", {"entity_id": eid, "hvac_mode": d.mode})
            await self._call("set_temperature", {"entity_id": eid, "temperature": setpoint})
            await self._silence(unit)
            self._cmd(uid, now, 2)
            rt.update({"running": want, "temp": setpoint, "target": d.target, "sent_at": now.isoformat(),
                       "started": now.isoformat()})
            self.manager.store.async_delay_save_runtime()
            await self._evaluate_rooms(unit)
            self.hass.bus.async_fire("smartheat_event", {"type": "ac", "unit": uid, "mode": d.mode, "reason": d.reason})
            self._count(unit, d.mode, d.reason, now)
            return
        # running: change the AC only for clear reasons, and not often (every command beeps)
        mode_change = rt["running"].split(":")[0] != d.mode
        setpoint = self._setpoint(unit, st, d.mode, d.target, inputs.avg_cur) if mode_change else rt.get("temp")
        target_moved = rt.get("target") is not None and abs(float(rt["target"]) - d.target) >= 1.0
        if mode_change or (target_moved and last and now - last >= timedelta(minutes=30)):
            setpoint = self._setpoint(unit, st, d.mode, d.target, inputs.avg_cur)
            await self._silence(unit)
            if mode_change:
                await self._call("set_hvac_mode", {"entity_id": eid, "hvac_mode": d.mode})
            await self._call("set_temperature", {"entity_id": eid, "temperature": setpoint})
            self._cmd(uid, now, 2 if mode_change else 1)
            rt.update({"temp": setpoint, "target": d.target, "sent_at": now.isoformat()})
        if rt.get("running") != want:
            rt["running"] = want                 # reason changed (e.g. support -> sun): no command needed
            await self._evaluate_rooms(unit)
        self.manager.store.async_delay_save_runtime()
        self._count(unit, d.mode, d.reason, now)

    def _cmd(self, uid: str, now: datetime, n: int = 1) -> None:
        days = self.manager.store.runtime.setdefault("ac_days", {})
        day = days.setdefault(now.date().isoformat(), {})
        day["commands"] = day.get("commands", 0) + n

    def _count(self, unit: dict, mode: str, reason: str | None, now: datetime) -> None:
        days = self.manager.store.runtime.setdefault("ac_days", {})
        key = now.date().isoformat()
        day = days.setdefault(key, {})
        k = "cool" if mode == "cool" else ("heat_pv" if reason == "pv" else "heat")
        day[k] = day.get(k, 0) + 1
        day[f"{k}_kwh"] = round(day.get(f"{k}_kwh", 0.0) + self.power_of(unit) / 60000, 3)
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

    def _meter_status(self, unit: dict, now: datetime) -> dict:
        p_eid, e_eid = self.meter_entities(unit)
        m = self.meter.get(unit["id"]) or {}
        days = self.manager.store.runtime.get("ac_days", {})
        return {"power_entity_used": p_eid, "energy_entity_used": e_eid,
                "power_now": m.get("w"), "power_learned": m.get("pw") if m.get("n", 0) >= 20 else None,
                "power_samples": m.get("n", 0), "power_used": self.power_of(unit),
                "today_measured": self.measured(days.get(now.date().isoformat(), {}), unit["id"])}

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
                          "error": d.get("error"), "hands_off": (self.rt.get(u["id"]) or {}).get("hands_off"),
                          "waiting": d.get("waiting"), "finishing": d.get("finishing"),
                          "quiet": not self.manager.out_of_season() and not self.heat_allowed_now(now),
                          "heat_from": self.heat_from_next(now),
                          "wood": not self.manager.out_of_season() and self.wood_blocks(),
                          "ac_current": st.attributes.get("current_temperature") if st else None,
                          "setpoint": (self.rt.get(u["id"]) or {}).get("temp"),
                          "beep_entity": self._beep_entity(u),
                          **self._meter_status(u, now)})
        days = self.manager.store.runtime.get("ac_days", {})
        today = days.get(now.date().isoformat(), {})
        return {"units": units, "costs": self.costs(),
                "today": {k: v for k, v in today.items() if k != "units"},
                "today_measured": self.measured(today),
                "days": [{"date": k, **{a: b for a, b in v.items() if a != "units"}, "measured": self.measured(v)}
                         for k, v in sorted(days.items())[-30:]],
                "cooling_season": self.manager.out_of_season()}
