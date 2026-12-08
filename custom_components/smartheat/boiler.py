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
from .energy import counter_log_add
from .engine import preheat_minutes
from .schedule import day_values

UID_PREFIX = "olymp_h220_"
KEYS = {
    "sensor": ("aussen", "kessel_ist", "kessel_soll", "kessel_anforderung", "ww_ist", "ww_soll",
               "vorlauf_ist", "vorlauf_soll", "feststoffkessel", "raum_ist", "brenner_starts_heute",
               "brenner_laufzeit_heute", "oel_heute", "oel", "mischer_fahrten_heute",
               "mischer_laufzeit_heute", "uhr_abweichung", "fehler", "e6_fuehler_17", "raum_soll_1",
               "raum_soll_absenk", "ww_soll_bm8", "heizkurve", "heizgrenze_tag", "heizgrenze_nacht",
               "programmschalter", "betriebsart", "brenner_starts", "brenner_laufzeit",
               "programm", "heizbetrieb", "hk_status", "raum_soll_aktuell", "brenner_status"),
    "binary_sensor": ("brenner", "pumpe", "mischer_waermer", "mischer_kaelter", "bm8_0x59", "mischer_alarm",
                      "holzbetrieb", "e6_0x59", "holz_nachlegen"),
}
OFFLINE_AFTER = timedelta(minutes=30)
OFF_PROGRAMS = ("Bereitschaft", "Sommerbetrieb")      # control unit: circuit does not heat
AUTO_PROGRAMS = ("Automatik 1", "Automatik 2")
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
        if self.state("programm") in OFF_PROGRAMS:
            return False                       # control unit on standby / summer: no room heating
        return self.on("pumpe")

    def wood_on(self) -> bool | None:
        """The bus service knows when the wood stove heats (oil boiler locked, E6 0x59). None = unknown."""
        if not self.online() or "holzbetrieb" not in self.ents:
            return None
        return self.on("holzbetrieb")

    def error_hint(self) -> str:
        """What to do – from the bus service's error list (attribute "hinweis")."""
        st = self.hass.states.get(self.ents.get("fehler", ""))
        return str((st.attributes.get("hinweis") if st is not None else "") or "").strip()

    def setback(self) -> bool:
        """Heating circuit in setback (night) mode of the control unit: lower flow temperature."""
        return self.online() and self.state("heizbetrieb") == "Absenkbetrieb"

    def comfort_running(self) -> bool | None:
        """Circuit runs in day mode – the radiators get full heat."""
        avail = self.heat_available()
        if avail is None:
            return None
        hb = self.state("heizbetrieb")
        return bool(avail) and (hb in BAD or hb == "Heizbetrieb")

    # ------------------------------------------------------------ every minute
    def tick(self, now: datetime, day: dict) -> None:
        self._find(now)
        if not self.found:
            return
        d = self.data
        counter_log_add(d.setdefault("counter_log", []), int(now.timestamp() // 60), d.get("burner_total", 0),
                        d.get("offline_total", 0), self.online() and bool(self.on("brenner")), not self.online())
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
        if self.state("heizbetrieb") == "Heizbetrieb" and self.heat_available() is not False:
            day.setdefault("comfort_first", mod)              # day mode of the control unit
            day["comfort_last"] = mod
        # rooms want heat, but the heating circuit does not run or only in setback (BM8 time program)
        if self.comfort_running() is False and self.manager.season_active() and not self.manager.summer_active:
            if self._rooms_want_heat():
                day["wait_min"] = day.get("wait_min", 0) + 1
                day.setdefault("wait_first", mod)
                day["wait_last"] = mod
        # wood stove burns down (bus service: pump on, stove cooling) -> reminder to add wood
        if self.on("holz_nachlegen"):
            if not d.get("wood_refill_at"):
                d["wood_refill_at"] = now.isoformat()
                self.manager.async_fire_event("wood_refill", None, stove=self.num("feststoffkessel"))
        elif d.get("wood_refill_at"):
            d.pop("wood_refill_at", None)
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
                self.manager.async_fire_event("boiler_error", None, text=err, hint=self.error_hint())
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

    @staticmethod
    def _start_end(x: dict) -> tuple[int, int] | None:
        """Day mode of the circuit: from the control unit (day/setback) if known, else pump times."""
        if x.get("comfort_first") is not None:
            return x["comfort_first"], x["comfort_last"]
        if x.get("pump_first") is not None:
            return x["pump_first"], x["pump_last"]
        return None

    def circuit_hours(self) -> tuple[str, str] | None:
        """Learned day-mode time of the heating circuit (median of the last days)."""
        ds = [se for x in self._days() if (se := self._start_end(x))]
        if len(ds) < 2:
            return None
        return _hm(median(s for s, _ in ds)), _hm(median(e for _, e in ds) + 1)

    def advice(self) -> dict | None:
        """Rooms regularly want heat before the heating circuit starts in the morning."""
        ds = [(x, se) for x in self._days() if (se := self._start_end(x))]
        waits = [(x, se) for x, se in ds if x.get("wait_first") is not None and x["wait_first"] < se[0]
                 and x.get("wait_min", 0) >= 20]
        if len(ds) < 2 or len(waits) < max(2, len(ds) // 2):
            return None
        want = median(x["wait_first"] for x, _ in waits)
        start = median(se[0] for _, se in ds)
        if start - want < 20:
            return None
        return {"want": _hm(want), "start": _hm(start), "suggest": _hm(max(0, want - 30)),
                "minutes": round(median(x.get("wait_min", 0) for x, _ in waits))}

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
                                         "heizgrenze_tag", "heizgrenze_nacht", "brenner_starts", "brenner_laufzeit", "oel",
                                         "raum_soll_aktuell")}
        hours = self.circuit_hours()
        err = self.state("fehler")
        return {
            "found": True, "online": self.online(), "entities": self.ents, **vals,
            "burner": self.on("brenner"), "pump": self.on("pumpe"), "dhw_enabled": self.on("bm8_0x59"),
            "program": (p if (p := self.state("programm")) not in BAD and p != "unbekannt" else None),
            "program_auto": self.state("programm") in AUTO_PROGRAMS if self.state("programm") not in BAD else None,
            "program_off": self.state("programm") in OFF_PROGRAMS,
            "mode": (m if (m := self.state("heizbetrieb")) not in BAD and m != "unbekannt" else None),
            # hot water charging: release of the control unit and the boiler's time program (set point 10 °C = off)
            "dhw_active": None if not self.online() else (self.on("bm8_0x59") is not False
                                                          and (self.num("ww_soll") is None or self.num("ww_soll") > 15)),
            "mixer": "warmer" if self.on("mischer_waermer") else "colder" if self.on("mischer_kaelter") else None,
            "mixer_alarm": bool(self.on("mischer_alarm")),
            "error": err if err not in BAD and err != "OK" else None,
            "error_hint": self.error_hint() if err not in BAD and err != "OK" else None,
            "wood_on": self.wood_on(),                 # solid fuel pump runs, oil burner locked
            "wood_refill": bool(self.on("holz_nachlegen")),
            "burner_status": self.state("brenner_status") if self.state("brenner_status") not in BAD else None,
            "today": {"burner_min": today.get("burner_min", 0), "heat_min": today.get("burner_heat_min", 0),
                      "ww_min": today.get("burner_ww_min", 0), "pump_min": today.get("pump_min", 0)},
            "circuit": {"start": hours[0], "end": hours[1]} if hours else None,
            "advice": self.advice(),
            "plan": self.circuit_plan(),
        }
