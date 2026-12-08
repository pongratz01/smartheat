"""Oil tracking (Oilfox & co.) and PV surplus heating (heating rod, air conditioners)."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .energy import (KWH_PER_LITRE, counters_at, hdd_minute, litres_per_hdd, oil_check, process_level, reach_days,
                     reading_rows)
from .pv import Consumer, SurplusState, step
from .storage import ChargeDetector, legionella_due, mean_temp, stored_kwh

_LOGGER = logging.getLogger(__name__)


def _float(hass: HomeAssistant, entity_id: str | None, attr: str | None = None) -> float | None:
    st = hass.states.get(entity_id) if entity_id else None
    if st is None or st.state in ("unavailable", "unknown"):
        return None
    try:
        return float(st.attributes.get(attr) if attr else st.state)
    except (TypeError, ValueError):
        return None


def _power_w(hass: HomeAssistant, entity_id: str | None) -> float | None:
    value = _float(hass, entity_id)
    if value is None:
        return None
    unit = (hass.states.get(entity_id).attributes.get("unit_of_measurement") or "W").lower()
    return value * 1000 if unit == "kw" else value


class EnergyTracker:
    def __init__(self, hass: HomeAssistant, manager) -> None:
        self.hass = hass
        self.manager = manager

    @property
    def data(self) -> dict:
        return self.manager.store.runtime.setdefault("energy", {"days": {}, "refills": [], "oil_total": 0.0, "pv_wh_total": 0.0})

    def _day(self, now: datetime) -> dict:
        days = self.data.setdefault("days", {})
        key = now.date().isoformat()
        if key not in days:
            days[key] = {"oil": 0.0, "hdd": 0.0, "rod_wh": 0.0, "pv_wh": 0.0, "ac_pv_min": 0}
            for old in sorted(days)[:-400]:
                del days[old]
        return days[key]

    def level(self) -> float | None:
        ids = self.manager.store.settings.get("oil_entities") or []
        if not ids:
            return None
        values = [_float(self.hass, e) for e in ids]
        if any(v is None for v in values):
            return None
        return round(sum(values), 1)

    def tick(self, now: datetime, rod_on: bool, rod_by_pv: bool, ac_pv_rooms: int) -> None:
        s = self.manager.store.settings
        day = self._day(now)
        day["hdd"] += hdd_minute(self.manager.outdoor_temp, float(s["hdd_base"]))
        if any(r.status_heating() for r in self.manager.rooms.values()):
            day["house_heat_min"] = day.get("house_heat_min", 0) + 1     # at least one room heats
        level = self.level()
        boiler = self.manager.boiler
        burner_oil = boiler.found          # oil from burner minutes; the tank gauge only checks it
        if level is not None:
            upd = process_level(self.data.setdefault("ledger", {}), level, float(s["oil_refill_threshold"]))
            if upd.consumed:
                if burner_oil:
                    day["oil_fox"] = day.get("oil_fox", 0.0) + upd.consumed
                else:
                    day["oil"] += upd.consumed
                    self.data["oil_total"] = self.data.get("oil_total", 0.0) + upd.consumed
            if burner_oil:
                self._snapshot(now, level, bool(upd.refill))
            if upd.refill:
                self.data.setdefault("refills", []).append({"date": now.date().isoformat(), "litres": round(upd.refill)})
                self.data["refills"] = self.data["refills"][-20:]
                self.manager.async_fire_event("oil_refill", None, litres=round(upd.refill))
            self.data["level"] = level
        if burner_oil and boiler.online() and boiler.on("brenner"):
            litres = self.burner_lph() / 60
            day["oil"] += litres
            self.data["oil_total"] = self.data.get("oil_total", 0.0) + litres
        # heating rod energy
        if s.get("rod_entity"):
            watts = _power_w(self.hass, s.get("rod_power_entity"))
            if watts is None:
                watts = float(s["rod_power"]) if rod_on else 0.0
            day["rod_wh"] += watts / 60
            if rod_by_pv:
                day["pv_wh"] += watts / 60
                self.data["pv_wh_total"] = self.data.get("pv_wh_total", 0.0) + watts / 60
        if ac_pv_rooms:
            day["ac_pv_min"] += ac_pv_rooms
            ac_wh = ac_pv_rooms * float(s["ac_power_default"]) / 60
            day["pv_wh"] += ac_wh
            self.data["pv_wh_total"] = self.data.get("pv_wh_total", 0.0) + ac_wh
        self.manager.boiler.tick(now, day)
        self.manager.storage.tick(now, rod_on, day)
        self._check_warning(now)

    # ---- burner oil checked against the tank gauge (Oilfox: one reading a day)
    def measured_at_entity(self) -> str | None:
        """Timestamp sensor of the gauge's last measurement (Oilfox: lastMeasurement)."""
        s = self.manager.store.settings
        if str(s.get("oil_time_entity") or "").startswith("sensor."):
            return s["oil_time_entity"]
        ids = s.get("oil_entities") or []
        if not ids:
            return None
        from homeassistant.helpers import entity_registry as er  # noqa: PLC0415
        reg = er.async_get(self.hass)
        ent = reg.async_get(ids[0])
        if ent is None or not ent.device_id:
            return None
        best = None
        for e in er.async_entries_for_device(reg, ent.device_id):
            if e.domain != "sensor" or e.disabled_by:
                continue
            name = f"{e.entity_id} {e.original_name or ''} {e.unique_id}".lower()
            if any(w in name for w in ("next", "nächst", "naechst", "nachste")):
                continue
            is_ts = (e.device_class or e.original_device_class) == "timestamp"
            if any(w in name for w in ("lastmeasurement", "last_measurement", "currentmetering", "letzte")):
                return e.entity_id
            if is_ts and ("measure" in name or "metering" in name or "messung" in name):
                best = best or e.entity_id
        return best

    def measured_at(self) -> datetime | None:
        st = self.hass.states.get(self.measured_at_entity() or "")
        if st is None or st.state in ("unavailable", "unknown", ""):
            return None
        t = dt_util.parse_datetime(st.state)
        return dt_util.as_utc(t) if t and t.tzinfo else None

    def _snapshot(self, now: datetime, level: float, refill: bool) -> None:
        b = self.manager.boiler.data
        snaps = self.data.setdefault("oil_snaps", [])
        if snaps and not all(x.get("timed") for x in snaps):
            snaps.clear()                           # v0.25: older snapshots used the poll time
            self.data.pop("oil_check", None)
        if refill:
            snaps.clear()
        at = self.measured_at()
        if at is not None:
            # exactly the measurement moment: burner minutes counted up to then, not up to now
            key = at.isoformat()
            if at > now + timedelta(minutes=5) or self.data.get("fox_done") == key:
                return                              # same reading
            if self.data.get("fox_pending") != key:
                self.data["fox_pending"] = key      # read the level one minute later (same update)
                return
            self.data["fox_done"] = key
            cnt = counters_at(b.get("counter_log") or [], int(at.timestamp() // 60))
            if cnt is None:
                return                              # measured before we logged the burner: unusable
            bmin, off = cnt
        else:
            if snaps and abs(snaps[-1]["level"] - level) < 0.5:
                return
            at, bmin, off = now, b.get("burner_total", 0), b.get("offline_total", 0)
        snaps.append({"at": at.isoformat(), "level": level, "bmin": bmin, "off": off, "timed": True,
                      "exact": self.measured_at_entity() is not None})
        del snaps[:-90]
        chk = oil_check(snaps, float(self.manager.store.settings["burner_lph"]))
        self.data["oil_check"] = chk
        if chk and chk.get("state") == "mismatch":
            if not self.data.get("oil_mismatch_warned"):
                self.data["oil_mismatch_warned"] = now.isoformat()
                self.manager.async_fire_event("oil_mismatch", None, fox=chk["fox"], burner=chk["burner"],
                                              days=chk["days"], percent=round((chk["factor"] - 1) * 100))
        elif chk and chk.get("state") == "ok":
            self.data.pop("oil_mismatch_warned", None)

    def burner_lph(self) -> float:
        """Litres per burner hour: the nozzle value, fine-tuned by the tank gauge when plausible."""
        chk = self.data.get("oil_check") or {}
        if chk.get("state") == "ok" and chk.get("lph"):
            return float(chk["lph"])
        return float(self.manager.store.settings["burner_lph"])

    def estimated_level(self) -> float | None:
        """Tank now = last gauge reading minus burner oil since then."""
        snaps = self.data.get("oil_snaps") or []
        if not snaps or not self.manager.boiler.found:
            return None
        used = (self.manager.boiler.data.get("burner_total", 0) - snaps[-1]["bmin"]) / 60 * self.burner_lph()
        return round(snaps[-1]["level"] - used, 1)

    def _check_warning(self, now: datetime) -> None:
        s = self.manager.store.settings
        st = self.status()
        if st["level"] is None:
            return
        low = st["level"] <= float(s["oil_warn_litres"]) or (st["reach_days"] is not None and st["reach_days"] <= float(s["oil_warn_days"]))
        sent = self.data.get("warned")
        if low and not sent:
            self.data["warned"] = now.date().isoformat()
            self.manager.async_fire_event("oil_low", None, litres=round(st["level"]), days=st["reach_days"],
                                          refill=st["refill_litres"])
        elif not low and sent:
            self.data.pop("warned", None)

    def status(self) -> dict:
        s = self.manager.store.settings
        days = self.data.get("days", {})
        level = self.data.get("level") if s.get("oil_entities") else None
        if level is not None and (est := self.estimated_level()) is not None:
            level = est                             # between two gauge readings: minus burner oil
        price = float(s["oil_price"])
        today = dt_util.now().date()
        month_keys = [k for k in days if k.startswith(today.strftime("%Y-%m"))]
        season_start = today.replace(month=7, day=1) if today.month >= 7 else today.replace(year=today.year - 1, month=7, day=1)
        season_keys = [k for k in days if k >= season_start.isoformat()]
        oil = lambda keys: round(sum(days.get(k, {}).get("oil", 0.0) for k in keys), 1)  # noqa: E731
        outlook = getattr(self.manager, "outlook", []) or []
        fc_hdd = sum(d["hdd"] for d in outlook) / len(outlook) if len(outlook) >= 3 else None
        reach = reach_days(level, days, fc_hdd)
        lph = litres_per_hdd(days)
        fc_litres = round(sum(d["litres"] for d in outlook), 1) if outlook and lph else None
        tank = float(s.get("oil_tank_litres") or 0)
        fill_max = tank * float(s.get("oil_tank_fill_pct") or 95) / 100 if tank > 0 else None
        return {
            "configured": bool(s.get("oil_entities")),
            "level": level,
            # tank size: share filled and how much can be ordered (tanks are filled up to ~95 %)
            "tank_litres": tank or None,
            "fill_pct": round(min(100.0, max(0.0, level / tank * 100)), 1) if tank > 0 and level is not None else None,
            "refill_litres": max(0, int((fill_max - level) // 10 * 10)) if fill_max and level is not None else None,
            "refill_cost": round(max(0, int((fill_max - level) // 10 * 10)) * price) if fill_max and level is not None else None,
            "reach_days": round(reach) if reach else None,
            "reach_date": (today + timedelta(days=reach)).isoformat() if reach else None,
            "today": oil([today.isoformat()]),
            "month": oil(month_keys),
            "season": oil(season_keys),
            "month_cost": round(oil(month_keys) * price, 2),
            "season_cost": round(oil(season_keys) * price, 2),
            "season_kwh": round(oil(season_keys) * KWH_PER_LITRE),
            "litres_per_hdd": round(lph, 2) if lph else None,
            "forecast_litres": fc_litres,
            "forecast_days": len(outlook),
            "forecast_cost": round(fc_litres * price, 2) if fc_litres is not None else None,
            "pv_kwh_month": round(sum(days[k].get("pv_wh", 0.0) for k in month_keys) / 1000, 1),
            "pv_saved_litres_month": round(sum(days[k].get("pv_wh", 0.0) for k in month_keys) / 1000 / KWH_PER_LITRE / 0.85, 1),
            "refills": self.data.get("refills", [])[-5:],
            "source": "burner" if self.manager.boiler.found else "gauge",
            "burner_lph": round(self.burner_lph(), 3),
            "burner_lph_set": float(s["burner_lph"]),
            "level_now": self.estimated_level(),
            "level_gauge": self.data.get("level") if s.get("oil_entities") else None,
            "check": self.data.get("oil_check"),
            "readings": reading_rows(self.data.get("oil_snaps") or [], self.burner_lph()),
            "measured_at": (self.data.get("oil_snaps") or [{}])[-1].get("at"),
            "measured_entity": self.measured_at_entity() if s.get("oil_entities") else None,
            "today_fox": round(days.get(today.isoformat(), {}).get("oil_fox", 0.0), 1),
            "days": [{"date": k, **{kk: round(v, 2) for kk, v in days[k].items()}} for k in sorted(days)[-60:]],
            "oil_total": round(self.data.get("oil_total", 0.0), 1),
            "pv_kwh_total": round(self.data.get("pv_wh_total", 0.0) / 1000, 2),
        }


class StorageMonitor:
    """Hot water / buffer tank with a top and a bottom sensor."""

    def __init__(self, hass: HomeAssistant, manager) -> None:
        self.hass = hass
        self.manager = manager
        self.detector = ChargeDetector()

    @property
    def settings(self) -> dict:
        return self.manager.store.settings

    @property
    def data(self) -> dict:
        return self.manager.store.runtime.setdefault("storage", {})

    @property
    def configured(self) -> bool:
        return bool(self.settings.get("storage_top_entity") or self.settings.get("storage_bottom_entity"))

    def temps(self) -> tuple[float | None, float | None]:
        s = self.settings
        return _float(self.hass, s.get("storage_top_entity")), _float(self.hass, s.get("storage_bottom_entity"))

    def control_temp(self) -> float | None:
        """Temperature that decides whether the heating rod may run."""
        if self.configured:
            return mean_temp(*self.temps())
        return _float(self.hass, self.settings.get("rod_temp_entity"))

    def legionella_due(self, now: datetime | None = None) -> bool:
        s = self.settings
        # only a tank that stores drinking water needs it – with a heat exchanger the
        # drinking water just flows through
        if not self.configured or s.get("storage_type") != "dhw" or not s.get("legionella_enabled"):
            return False
        last = self.data.get("last_hot")
        return legionella_due(dt_util.parse_datetime(last) if last else None, now or dt_util.now(), float(s["legionella_days"]))

    @property
    def has_hot_water(self) -> bool:
        return self.settings.get("storage_type", "combi") in ("combi", "dhw")

    def wood_active(self) -> bool:
        """Wood/coal stove next to the cabinet is running (optional entity)."""
        s = self.settings
        ent = s.get("wood_entity")
        if not ent and self.manager.boiler.found:
            # bus service: "Holzofen heizt" = oil boiler locked while the solid fuel pump runs (E6 0x59)
            exact = self.manager.boiler.wood_on()
            if exact is not None:
                return exact
            ent = self.manager.boiler.ents.get("feststoffkessel")     # else: temperature in the stove
        st = self.hass.states.get(ent) if ent else None
        if st is None:
            return False
        if st.state == "on":
            return True
        try:
            val = float(st.state)
        except (TypeError, ValueError):
            return False
        unit = st.attributes.get("unit_of_measurement") or ""
        if st.attributes.get("device_class") == "temperature" or unit in ("°C", "°F", "K"):
            return val >= float(s["wood_temp_min"])
        return val >= float(s["wood_power_min"])

    def rod_allowed(self) -> bool:
        s = self.settings
        temp = self.control_temp()
        top, _ = self.temps()
        limit = float(s["rod_max_temp"])
        if self.legionella_due():
            limit = max(limit, float(s["legionella_temp"]) + 2)
        if top is not None and top >= max(float(s["rod_max_top"]), limit):
            return False
        return temp is None or temp < limit

    def tick(self, now: datetime, rod_on: bool, day: dict) -> None:
        if not self.configured:
            return
        s = self.settings
        top, bottom = self.temps()
        mean = mean_temp(top, bottom)
        wood = self.wood_active()
        self.data["wood_on"] = wood
        if wood:
            day["wood_min"] = day.get("wood_min", 0) + 1
        charging = self.detector.add(now, mean, rod_on)
        boiler = self.manager.boiler
        if boiler.online():
            if boiler.on("brenner"):
                day["boiler_min"] = day.get("boiler_min", 0) + 1     # measured: the burner runs
        elif charging and not wood:
            day["boiler_min"] = day.get("boiler_min", 0) + 1
        if rod_on:
            day["rod_min"] = day.get("rod_min", 0) + 1
        hot_ref = max(v for v in (top, bottom) if v is not None) if mean is not None else None
        if hot_ref is not None and hot_ref >= float(s["legionella_temp"]):
            self.data["last_hot"] = now.isoformat()
            self.data.pop("legionella_warned", None)
        if self.legionella_due(now) and s.get("legionella_enabled"):
            last = self.data.get("last_hot")
            overdue = last is None or now - dt_util.parse_datetime(last) >= timedelta(days=float(s["legionella_days"]) + 1)
            if overdue and last is not None and not self.data.get("legionella_warned"):
                self.data["legionella_warned"] = now.isoformat()
                self.manager.async_fire_event("legionella_due", None, days=round((now - dt_util.parse_datetime(last)).days))
        if top is not None and self.has_hot_water:
            if top < float(s["hot_water_min"]) and not self.data.get("low_warned"):
                self.data["low_warned"] = now.isoformat()
                self.manager.async_fire_event("hot_water_low", None, temp=round(top, 1))
            elif top >= float(s["hot_water_min"]) + 3:
                self.data.pop("low_warned", None)

    def status(self) -> dict:
        s = self.settings
        top, bottom = self.temps()
        last = self.data.get("last_hot")
        days = self.manager.energy.data.get("days", {})
        today = days.get(dt_util.now().date().isoformat(), {})
        return {
            "configured": self.configured,
            "type": s.get("storage_type"),
            "top": top, "bottom": bottom,
            "mean": round(mean_temp(top, bottom), 1) if mean_temp(top, bottom) is not None else None,
            "kwh": round(k, 1) if (k := stored_kwh(float(s["storage_volume"]), top, bottom)) is not None else None,
            "charging": self.detector.charging,
            "wood_configured": bool(s.get("wood_entity") or (self.manager.boiler.found and self.manager.boiler.ents.get("feststoffkessel"))),
            "boiler_measured": self.manager.boiler.online(),
            "wood_on": self.wood_active(),
            "wood_min_today": today.get("wood_min", 0),
            "last_hot": last,
            "legionella_due": self.legionella_due(),
            "hot_water_low": bool(self.data.get("low_warned")),
            "boiler_min_today": today.get("boiler_min", 0),
            "rod_min_today": today.get("rod_min", 0),
            "rod_allowed": self.rod_allowed(),
            "entities": [e for e in (s.get("storage_top_entity"), s.get("storage_bottom_entity")) if e],
        }


class PvController:
    """Use solar surplus for the heating rod and air conditioners in heat mode."""

    def __init__(self, hass: HomeAssistant, manager) -> None:
        self.hass = hass
        self.manager = manager
        self.state = SurplusState()
        self.surplus: float | None = None
        self.blocked: str | None = None

    @property
    def settings(self) -> dict:
        return self.manager.store.settings

    @property
    def managed(self) -> dict:
        return self.manager.store.runtime.setdefault("pv_managed", {})

    def read_surplus(self) -> float | None:
        s = self.settings
        value = _power_w(self.hass, s.get("pv_grid_entity"))
        if value is None:
            return None
        return value if s.get("pv_grid_sign", "export_positive") == "export_positive" else -value

    def ac_target(self, room) -> float | None:
        if room.scheduled is None:
            return None
        return room.scheduled.base_temp + float(self.settings["pv_ac_boost"])

    def consumers(self) -> list[Consumer]:
        s = self.settings
        out: list[Consumer] = []
        rod: list[Consumer] = []
        if s.get("rod_entity") and s.get("rod_pv", True):
            allowed = self.hass.states.get(s["rod_entity"]) is not None and self.manager.storage.rod_allowed()
            rod.append(Consumer("rod", float(s["rod_power"]), allowed, float(s["pv_min_on"]), float(s["pv_min_off"])))
        rooms: list[Consumer] = []
        unit_entities = {u["entity"] for u in self.manager.ac.units()}
        for area_id, room in self.manager.rooms.items():
            ac = room.cfg.get("ac_entity")
            if not ac or not room.cfg.get("ac_pv", True) or ac in unit_entities:
                continue                  # an AC unit for several rooms is handled by the AC controller
            st = self.hass.states.get(ac)
            cid = f"ac:{area_id}"
            target = self.ac_target(room)
            cur = room.current_temperature
            free = st is not None and st.state not in ("unavailable", "unknown") and (st.state == "off" or cid in self.managed)
            allowed = bool(
                free and room.cfg.get("enabled", True) and room.cfg.get("mode") != "off"
                and not room._window_raw_open and target is not None and cur is not None
                and cur < target and not self.manager.vacation_until()
            )
            rooms.append(Consumer(cid, float(room.cfg.get("ac_power") or s["ac_power_default"]), allowed,
                                  float(s["pv_min_on"]), float(s["pv_min_off"])))
        for unit in self.manager.ac.units():
            if not unit["pv"]:
                continue
            cid = f"acu:{unit['id']}"
            st = self.hass.states.get(unit["entity"])
            free = st is not None and st.state not in ("unavailable", "unknown") and (
                st.state == "off" or cid in self.state.on or (self.manager.ac.rt.get(unit["id"]) or {}).get("running"))
            allowed = bool(free and self.manager.ac.pv_allowed(unit) and not self.manager.vacation_until())
            rooms.append(Consumer(cid, self.manager.ac.power_of(unit), allowed, float(s["pv_min_on"]), float(s["pv_min_off"])))
        return rod + rooms if s.get("pv_priority", "rod_first") == "rod_first" else rooms + rod

    async def async_tick(self, now: datetime) -> None:
        s = self.settings
        self.surplus = self.read_surplus()
        enabled = bool(s.get("pv_enabled"))
        self.blocked = None
        soc = _float(self.hass, s.get("pv_battery_entity"))
        if enabled and soc is not None and soc < float(s["pv_battery_min_soc"]) and not self.state.on:
            self.blocked = f"Hausbatterie erst bei {soc:.0f} % – wartet bis {float(s['pv_battery_min_soc']):.0f} %"
            enabled_for_start = False
        else:
            enabled_for_start = True
        consumers = self.consumers()
        if not enabled_for_start:
            consumers = [c for c in consumers if c.cid in self.state.on]
        on, off = step(self.state, consumers, self.surplus, now,
                       margin=float(s["pv_margin"]), enabled=enabled)
        for cid in off:
            await self._switch(cid, False)
        for cid in on:
            await self._switch(cid, True)
        # keep AC targets in line while running
        for cid in self.state.on:
            if cid.startswith("ac:"):
                room = self.manager.rooms.get(cid[3:])
                st = self.hass.states.get(room.cfg.get("ac_entity")) if room else None
                target = self.ac_target(room) if room else None
                if st and target and st.attributes.get("temperature") not in (None, target) and st.state == "heat":
                    await self._call("climate", "set_temperature", {"entity_id": room.cfg["ac_entity"], "temperature": target})

    async def _call(self, domain: str, service: str, data: dict) -> None:
        try:
            await self.hass.services.async_call(domain, service, data, blocking=True)
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("SmartHeat PV: %s.%s fehlgeschlagen: %s", domain, service, err)

    async def _switch(self, cid: str, on: bool) -> None:
        s = self.settings
        if cid == "rod":
            await self._call("homeassistant", "turn_on" if on else "turn_off", {"entity_id": s["rod_entity"]})
            self.manager.store.runtime["rod_by_pv"] = on
        elif cid.startswith("acu:"):
            # the AC controller sends the commands in the same minute
            pass
        elif cid.startswith("ac:"):
            room = self.manager.rooms.get(cid[3:])
            ac = room.cfg.get("ac_entity") if room else None
            if not ac:
                self.managed.pop(cid, None)
                return
            if on:
                await self._call("climate", "set_hvac_mode", {"entity_id": ac, "hvac_mode": "heat"})
                await self._call("climate", "set_temperature", {"entity_id": ac, "temperature": self.ac_target(room)})
                self.managed[cid] = dt_util.now().isoformat()
            elif cid in self.managed:
                st = self.hass.states.get(ac)
                if st and st.state == "heat":
                    await self._call("climate", "set_hvac_mode", {"entity_id": ac, "hvac_mode": "off"})
                self.managed.pop(cid, None)
            if room:
                await room.async_evaluate()
        self.manager.store.async_delay_save_runtime()
        self.manager.async_fire_event("pv_switch", cid[3:] if cid.startswith("ac:") else None, consumer=cid, on=on)

    def ac_active(self, area_id: str) -> bool:
        return f"ac:{area_id}" in self.state.on

    def rod_on(self) -> bool:
        eid = self.settings.get("rod_entity")
        st = self.hass.states.get(eid) if eid else None
        return bool(st and st.state == "on")

    def status(self) -> dict:
        return {
            "enabled": bool(self.settings.get("pv_enabled")),
            "surplus": round(self.surplus) if self.surplus is not None else None,
            "smoothed": round(self.state.smoothed) if self.state.smoothed is not None else None,
            "running": list(self.state.on),
            "blocked": self.blocked,
            "rod_on": self.rod_on(),
            "consumers": [
                {"id": c.cid, "power": c.power, "allowed": c.allowed, "on": c.cid in self.state.on}
                for c in self.consumers()
            ],
        }
