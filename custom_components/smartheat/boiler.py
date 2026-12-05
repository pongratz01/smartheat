"""Oil boiler on the CAN bus (Olymp H220 · Elfatherm E6 · BM8) via the olymp-can-mqtt service.

SmartHeat only reads: burner, heating circuit pump, temperatures, counters and alarms.
The entities are found by their MQTT unique ids ("olymp_h220_<key>"), nothing to set up.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from statistics import median

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .circuit import recommend
from .engine import preheat_minutes
from .schedule import day_values

UID_PREFIX = "olymp_h220_"
KEYS = {
    "sensor": ("aussen", "kessel_ist", "kessel_soll", "kessel_anforderung", "ww_ist", "ww_soll",
               "vorlauf_ist", "vorlauf_soll", "feststoffkessel", "raum_ist", "brenner_starts_heute",
               "brenner_laufzeit_heute", "oel_heute", "oel", "mischer_fahrten_heute",
               "mischer_laufzeit_heute", "uhr_abweichung", "fehler", "e6_fuehler_17", "raum_soll_1",
               "raum_soll_absenk", "ww_soll_bm8", "heizkurve", "heizgrenze_tag", "heizgrenze_nacht",
               "programmschalter", "betriebsart", "brenner_starts", "brenner_laufzeit"),
    "binary_sensor": ("brenner", "pumpe", "mischer_waermer", "mischer_kaelter", "bm8_0x59", "mischer_alarm"),
}
OFFLINE_AFTER = timedelta(minutes=30)
BAD = (STATE_UNAVAILABLE, STATE_UNKNOWN, None, "")


def _hm(minutes: float) -> str:
    m = int(round(minutes)) % 1440
    return f"{m // 60:02d}:{m % 60:02d}"


class BoilerMonitor:
    def __init__(self, hass: HomeAssistant, manager) -> None:
        self.hass = hass
        self.manager = manager
        self.ents: dict[str, str] = {}
        self._found_at: datetime | None = None
        self._plan: tuple | None = None

    @property
    def data(self) -> dict:
        return self.manager.store.runtime.setdefault("boiler", {})

    # ------------------------------------------------------------ entities
    def _find(self, now: datetime) -> None:
        # look again every minute until the burner is there, then every 10 min for the rest
        if self._found_at and "brenner" in self.ents and (len(self.ents) >= sum(map(len, KEYS.values()))
                                                          or now - self._found_at < timedelta(minutes=10)):
            return
        if self._found_at and now - self._found_at < timedelta(minutes=1):
            return
        self._found_at = now
        reg = er.async_get(self.hass)
        found = {}
        for domain, keys in KEYS.items():
            for key in keys:
                eid = reg.async_get_entity_id(domain, "mqtt", f"{UID_PREFIX}{key}")
                if eid:
                    found[key] = eid
        self.ents = found

    @property
    def found(self) -> bool:
        if self.manager.store.settings.get("boiler_use") is False:
            return False
        if self._found_at is None:
            self._find(dt_util.now())
        return "brenner" in self.ents

    def state(self, key: str) -> str | None:
        st = self.hass.states.get(self.ents.get(key, ""))
        return st.state if st is not None else None

    def num(self, key: str) -> float | None:
        try:
            return float(self.state(key))
        except (TypeError, ValueError):
            return None

    def on(self, key: str) -> bool | None:
        v = self.state(key)
        return None if v in BAD else v == "on"

    def online(self) -> bool:
        return self.found and self.state("brenner") not in BAD

    def heat_available(self) -> bool | None:
        """Does the heating circuit run (pump on)? None = unknown (no boiler data)."""
        if not self.online():
            return None
        return self.on("pumpe")

    # ------------------------------------------------------------ every minute
    def tick(self, now: datetime, day: dict) -> None:
        self._find(now)
        if not self.found:
            return
        d = self.data
        if not self.online():
            d["offline_total"] = d.get("offline_total", 0) + 1     # for the oil check against the tank gauge
            d.setdefault("offline_since", now.isoformat())
            since = dt_util.parse_datetime(d["offline_since"])
            if since and now - since >= OFFLINE_AFTER and not d.get("offline_warned"):
                d["offline_warned"] = now.isoformat()
                self.manager.async_fire_event("boiler_offline", None, minutes=round((now - since).total_seconds() / 60))
            return
        d.pop("offline_since", None)
        d.pop("offline_warned", None)
        burner, pump = self.on("brenner"), self.on("pumpe")
        mod = now.hour * 60 + now.minute
        if burner:
            d["burner_total"] = d.get("burner_total", 0) + 1
            day["burner_min"] = day.get("burner_min", 0) + 1
            day["burner_heat_min" if pump else "burner_ww_min"] = day.get("burner_heat_min" if pump else "burner_ww_min", 0) + 1
        if pump:
            day["pump_min"] = day.get("pump_min", 0) + 1
            day.setdefault("pump_first", mod)
            day["pump_last"] = mod
        # rooms want heat, but the heating circuit does not run (BM8 time program)
        if pump is False and self.manager.season_active() and not self.manager.summer_active:
            if self._rooms_want_heat():
                day["wait_min"] = day.get("wait_min", 0) + 1
                day.setdefault("wait_first", mod)
                day["wait_last"] = mod
        # alarms of the bus service
        if self.on("mischer_alarm"):
            if not d.get("mixer_warned"):
                d["mixer_warned"] = now.isoformat()
                self.manager.async_fire_event("boiler_mixer", None, flow=self.num("vorlauf_ist"), target=self.num("vorlauf_soll"))
        elif d.get("mixer_warned"):
            d.pop("mixer_warned", None)
        err = self.state("fehler")
        if err not in BAD and err != "OK":
            if d.get("error_warned") != err:
                d["error_warned"] = err
                self.manager.async_fire_event("boiler_error", None, text=err)
        elif err == "OK":
            d.pop("error_warned", None)

    def _rooms_want_heat(self) -> bool:
        for room in self.manager.rooms.values():
            dec, cur = room.decision, room.current_temperature
            if dec and dec.control and dec.hvac == "heat" and dec.temp is not None and cur is not None \
                    and dec.reason in ("schedule", "preheat", "override", "boost") and dec.temp - cur >= 0.5:
                return True
        return False

    # ------------------------------------------------------------ evaluation
    def _days(self, n: int = 7) -> list[dict]:
        days = self.manager.energy.data.get("days", {})
        today = dt_util.now().date().isoformat()
        return [days[k] for k in sorted(days) if k < today][-n:]

    def circuit_hours(self) -> tuple[str, str] | None:
        """Learned running time of the heating circuit (median of the last days)."""
        ds = [x for x in self._days() if x.get("pump_first") is not None]
        if len(ds) < 2:
            return None
        return _hm(median(x["pump_first"] for x in ds)), _hm(median(x["pump_last"] for x in ds) + 1)

    def advice(self) -> dict | None:
        """Rooms regularly want heat before the heating circuit starts in the morning."""
        ds = [x for x in self._days() if x.get("pump_first") is not None]
        waits = [x for x in ds if x.get("wait_first") is not None and x["wait_first"] < x["pump_first"]
                 and x.get("wait_min", 0) >= 20]
        if len(ds) < 2 or len(waits) < max(2, len(ds) // 2):
            return None
        want = median(x["wait_first"] for x in waits)
        start = median(x["pump_first"] for x in ds)
        if start - want < 20:
            return None
        return {"want": _hm(want), "start": _hm(start), "suggest": _hm(max(0, want - 30)),
                "minutes": round(median(x.get("wait_min", 0) for x in waits))}

    def circuit_plan(self) -> dict | None:
        """Recommended time program for the heating circuit, from all room schedules."""
        now = dt_util.now()
        if self._plan and now - self._plan[0] < timedelta(minutes=5):
            return self._plan[1]
        rooms = []
        s = self.manager.store.settings
        for room in self.manager.rooms.values():
            cfg = room.cfg
            if not cfg.get("enabled", True) or cfg.get("mode") == "off" or not room.schedule:
                continue
            vals = [day_values(room.schedule, cfg.get("night_setback"), i) for i in range(7)]
            low, high = min(min(v) for v in vals), max(max(v) for v in vals)
            lead = 0
            if s.get("preheat_enabled", True):
                lead = round(preheat_minutes(low, high, room.heat_rate()[0], float(s["preheat_max_minutes"])) or 0)
            area = ar.async_get(self.hass).async_get_area(room.area_id)
            rooms.append({"name": area.name if area else room.area_id, "days": vals, "lead": lead})
        plan = recommend(rooms) if rooms else None
        self._plan = (now, plan)
        return plan

    def status(self) -> dict:
        if not self.found:
            return {"found": False, "plan": self.circuit_plan()}
        today = self.manager.energy.data.get("days", {}).get(dt_util.now().date().isoformat(), {})
        vals = {k: self.num(k) for k in ("aussen", "kessel_ist", "kessel_soll", "kessel_anforderung", "ww_ist",
                                         "ww_soll", "vorlauf_ist", "vorlauf_soll", "feststoffkessel", "raum_ist",
                                         "brenner_starts_heute", "brenner_laufzeit_heute", "oel_heute",
                                         "mischer_fahrten_heute", "mischer_laufzeit_heute", "uhr_abweichung",
                                         "e6_fuehler_17", "raum_soll_1", "raum_soll_absenk", "ww_soll_bm8", "heizkurve",
                                         "heizgrenze_tag", "heizgrenze_nacht", "brenner_starts", "brenner_laufzeit", "oel")}
        hours = self.circuit_hours()
        err = self.state("fehler")
        return {
            "found": True, "online": self.online(), "entities": self.ents, **vals,
            "burner": self.on("brenner"), "pump": self.on("pumpe"), "dhw_enabled": self.on("bm8_0x59"),
            "mixer": "warmer" if self.on("mischer_waermer") else "colder" if self.on("mischer_kaelter") else None,
            "mixer_alarm": bool(self.on("mischer_alarm")),
            "error": err if err not in BAD and err != "OK" else None,
            "today": {"burner_min": today.get("burner_min", 0), "heat_min": today.get("burner_heat_min", 0),
                      "ww_min": today.get("burner_ww_min", 0), "pump_min": today.get("pump_min", 0)},
            "circuit": {"start": hours[0], "end": hours[1]} if hours else None,
            "advice": self.advice(),
            "plan": self.circuit_plan(),
        }
