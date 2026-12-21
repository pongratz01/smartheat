"""Push notifications to selected phones (notify.* services, e.g. the Companion App)."""
from __future__ import annotations

import json
import logging
import secrets
from datetime import datetime, timedelta

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from homeassistant.util import slugify

try:
    from homeassistant.components.notify.legacy import NOTIFY_SERVICES
except ImportError:  # pragma: no cover
    NOTIFY_SERVICES = "notify_services"

from .schedule import parse_hm

_LOGGER = logging.getLogger(__name__)

# event type -> (setting key in target["events"], cooldown)
EVENT_KINDS = {
    "window_long": timedelta(0),            # once per opening (room controls that)
    "ventilation_recommended": timedelta(hours=1),   # the room paces itself (rest, per-day limit)
    "ventilation_done": timedelta(0),
    "mould_risk": timedelta(hours=12),
    "battery_low": timedelta(hours=24),
    "offline": timedelta(hours=12),
    "push_failed": timedelta(hours=6),
    "returning": timedelta(hours=1),
    "away": timedelta(hours=1),
    "window_drop": timedelta(minutes=30),
    "valve_exercise": timedelta(days=20),
    "sensor_problem": timedelta(hours=24),
    "no_heat": timedelta(hours=12),
    "weekly_report": timedelta(days=5),
    "oil_low": timedelta(days=7),
    "oil_refill": timedelta(hours=12),
    "hot_water_low": timedelta(hours=6),
    "legionella_due": timedelta(days=3),
    "rain_window": timedelta(minutes=30),
    "season_hint": timedelta(days=2),
    "boiler_error": timedelta(hours=12),
    "boiler_mixer": timedelta(hours=12),
    "boiler_offline": timedelta(hours=12),
    "oil_mismatch": timedelta(days=7),
    "wood_refill": timedelta(minutes=30),   # once per burn-down (the boiler monitor fires on the edge)
    "thermostat_silent": timedelta(hours=12),
    "valve_problem": timedelta(hours=12),
}
EVENT_LABELS = {
    "window_long": "Fenster zu lange offen",
    "ventilation_recommended": "Lüften empfohlen",
    "ventilation_done": "Genug gelüftet",
    "mould_risk": "Schimmelgefahr",
    "battery_low": "Batterie fast leer",
    "offline": "Thermostat nicht erreichbar",
    "push_failed": "Heizzeiten nicht übertragen",
    "away": "Niemand zu Hause – Heizung abgesenkt",
    "returning": "Rückkehr erkannt – Heizung startet",
    "window_drop": "Fenster vermutlich offen (Temperatursturz)",
    "valve_exercise": "Ventilschutz läuft",
    "sensor_problem": "Sensor-Problem",
    "no_heat": "Heizkörper wird nicht warm",
    "weekly_report": "Wochenbericht",
    "oil_low": "Heizöl wird knapp",
    "oil_refill": "Tank befüllt",
    "hot_water_low": "Warmwasser wird knapp",
    "legionella_due": "Legionellenschutz überfällig",
    "rain_window": "Fenster offen und es regnet",
    "season_hint": "Heizsaison umschalten?",
    "boiler_error": "Kessel meldet einen Fehler",
    "boiler_mixer": "Heizkreis-Mischer reagiert nicht",
    "boiler_offline": "Keine Daten vom Kessel",
    "oil_mismatch": "Ölrechnung passt nicht zum Tankstand",
    "wood_refill": "Holz nachlegen",
    "thermostat_silent": "Thermostat antwortet nicht",
    "valve_problem": "Thermostat meldet Ventilproblem",
}
# Added later: delivered where "no_heat" (heating problems) is on, unless switched off explicitly
NEW_KINDS = {"boiler_error": "no_heat", "boiler_mixer": "no_heat", "boiler_offline": "no_heat", "oil_mismatch": "oil_low",
             "wood_refill": "no_heat", "thermostat_silent": "no_heat", "valve_problem": "no_heat"}
# Own night instead of the general quiet hours: not sent at night, and dropped (stale next morning)
NIGHT_DROP = {"wood_refill"}
WINDOW_KINDS = {"window_long", "window_drop", "ventilation_done"}
# Delivered to everybody, also when away (they concern the absent people themselves)
ALWAYS_SEND = {"away", "returning", "weekly_report", "oil_low", "oil_refill", "oil_mismatch"}
# Companion App: iOS critical alert (through silent mode and focus), Android alarm channel
CRITICAL_DATA = {
    "push": {"sound": {"name": "default", "critical": 1, "volume": 1.0}, "interruption-level": "critical"},
    "ttl": 0, "priority": "high", "channel": "alarm_stream",
}
# Pointless later – only for people at home right now
NO_QUEUE = {"valve_exercise"}
# Everything else goes to people at home; others get it on arrival if still unresolved.
# Special: "window_long" goes to everybody if nobody is home.
DEFAULT_EVENTS = ["window_long", "rain_window", "ventilation_recommended", "ventilation_done", "mould_risk", "battery_low", "offline",
                  "push_failed", "sensor_problem", "no_heat"]


def _fmt(v) -> str:
    return f"{float(v):.1f}".replace(".", ",")


class Notifier:
    def __init__(self, hass: HomeAssistant, manager) -> None:
        self.hass = hass
        self.manager = manager
        self._last: dict[tuple, datetime] = {}

    @property
    def settings(self) -> dict:
        return self.manager.store.settings

    def _room(self, area_id: str | None) -> str:
        if not area_id:
            return ""
        area = ar.async_get(self.hass).async_get_area(area_id)
        return area.name if area else area_id

    def message(self, kind: str, area_id: str | None, data: dict) -> tuple[str, str] | None:
        room = self._room(area_id)
        if kind == "window_long":
            return f"{room}: Fenster offen", f"Das Fenster ist seit {data.get('minutes')} Minuten offen. Bitte wieder schließen."
        if kind == "ventilation_recommended":
            what = (f"Verbrauchte Luft ({round(data['co2'])} ppm CO₂)" if data.get("co2") and "CO₂" in str(data.get("reason", ""))
                    else f"Luftfeuchtigkeit {round(data.get('humidity') or 0)} %")
            extra = " Die Feuchte kommt nach dem letzten Lüften wieder – kurz nochmal lüften hilft." if data.get("again") else ""
            return f"{room}: Bitte lüften", f"{what} – am besten {data.get('minutes')} Minuten stoßlüften. SmartHeat sagt Bescheid, wenn es reicht.{extra}"
        if kind == "ventilation_done":
            after = f" Nach dem Aufwärmen etwa {round(data['rh_after'])} % Feuchte." if data.get("rh_after") is not None else ""
            if data.get("result") == "cold":
                return f"{room}: Bitte Fenster schließen", (f"Der Raum ist schon {data.get('drop')} °C abgekühlt – länger lüften kühlt nur die Wände aus.{after}"
                                                         " Falls nötig, in 1–2 Stunden noch einmal kurz lüften.")
            if data.get("result") == "max":
                return f"{room}: Bitte Fenster schließen", f"Länger lüften bringt jetzt nichts mehr.{after} In 1–2 Stunden ggf. noch einmal kurz lüften."
            return f"{room}: Genug gelüftet", f"Die Luft ist ausgetauscht – du kannst das Fenster schließen.{after}"
        if kind == "mould_risk":
            return f"{room}: Schimmelgefahr", f"An kalten Wandstellen liegt die Feuchte bei etwa {data.get('surface_rh')} %. Lüften und den Raum nicht auskühlen lassen."
        if kind == "battery_low":
            return f"{room}: Batterie fast leer", f"{data.get('name')} hat nur noch {data.get('battery')} % Batterie."
        if kind == "offline":
            return f"{room}: Thermostat nicht erreichbar", f"{data.get('name')} meldet sich seit über einer Stunde nicht."
        if kind == "push_failed":
            return f"{room}: Heizzeiten nicht übertragen", f"{data.get('name')}: {data.get('message')}"
        if kind == "sensor_problem":
            extra = " SmartHeat nutzt bis dahin die Temperatur des Thermostats." if data.get("role") == "temperature" and data.get("problem") in ("unavailable", "stale", "implausible") else ""
            return f"{room}: {data.get('role_label', 'Sensor')} prüfen", f"{data.get('name')} {data.get('text')}.{extra}"
        if kind == "no_heat":
            rad = data.get("radiator")
            at_valve = f" Am Ventil misst das Thermostat nur {_fmt(rad)} °C." if rad is not None else ""
            hint = ("Das Thermostat meldet selbst ein Ventilproblem – bitte neu kalibrieren (Calibrate) oder Sitz am Ventil prüfen."
                    if data.get("valve_alarm") else "Läuft die Heizung (Kessel/Wärmepumpe)? Ventil fest oder Luft im Heizkörper?")
            return f"{room}: Heizkörper wird nicht warm", (
                f"Das Thermostat heizt seit {data.get('minutes')} Minuten, aber der Raum bleibt bei {_fmt(data.get('temp', 0))} °C.{at_valve} {hint}"
            )
        if kind == "wood_refill":
            b = self.manager.boiler
            stove = b.num("feststoffkessel") if b.found else None
            if b.found and b.wood_on() is False:
                return "Holzofen ist ausgegangen", (
                    "Der Holzofen hat ausgebrannt, jetzt heizt wieder der Ölbrenner. "
                    "Holz nachlegen, wenn du mit Holz weiterheizen willst.")
            temp = f" (Ofen {_fmt(stove)} °C)" if stove is not None else ""
            return "Holz nachlegen", (
                f"Der Holzofen brennt aus{temp}. Bitte Holz nachlegen – sonst übernimmt in etwa 2 Stunden der Ölbrenner.")
        if kind == "valve_problem":
            since = ""
            if (t := dt_util.parse_datetime(data.get("since") or "")) is not None:
                since = f" seit {dt_util.as_local(t).strftime('%H:%M')} Uhr"
            rad = data.get("radiator")
            at_valve = f" Am Ventil misst es {_fmt(rad)} °C." if rad is not None else ""
            cal = (" SmartHeat hat deshalb eine neue Kalibrierung gestartet (dauert ein paar Minuten)."
                   if data.get("calibrated") else " Bitte am Thermostat „Calibrate“ drücken.")
            return f"{self._room(area_id)}: Thermostat meldet ein Ventilproblem", (
                f"{data.get('name') or 'Das Thermostat'} meldet{since} eine Störung der Temperaturregelung "
                f"(Ventilerkennung).{at_valve}{cal} Bleibt die Meldung: Thermostat abnehmen, prüfen ob der Ventilstift "
                "frei beweglich ist, fest aufsetzen und erneut kalibrieren. Oft hilft auch, die Ventilerkennung "
                "(„Valve detection“) auszuschalten, wenn der Raum trotzdem warm wird.")
        if kind == "thermostat_silent":
            last = data.get("last_seen")
            when = ""
            if last and (t := dt_util.parse_datetime(last)):
                t = dt_util.as_local(t)
                day = "heute" if t.date() == dt_util.now().date() else "gestern" if (dt_util.now().date() - t.date()).days == 1 else t.strftime("%d.%m.")
                when = f" Letzte Meldung: {day} um {t.strftime('%H:%M')} Uhr."
            tried = " SmartHeat hat es mehrmals neu angefragt – ohne Antwort." if data.get("tries") else ""
            return f"Thermostat {self._room(area_id)} antwortet nicht", (
                f"{data.get('name') or 'Das Thermostat'} meldet sich nicht mehr.{when}{tried} "
                "Bitte Batterie prüfen und das Thermostat kurz aufwecken (Taste drücken). Hilft das nicht: neu koppeln "
                "oder einen Zigbee-Router näher dazustellen. Bis dahin meldet SmartHeat für diesen Raum kein „wird nicht warm“.")
        if kind == "boiler_error":
            hint = str(data.get("hint") or "").strip()
            return "Kessel meldet einen Fehler", (
                f"Der Kessel meldet: {data.get('text')}. " + (hint if hint else "Bitte am Bedienmodul nachsehen."))
        if kind == "boiler_mixer":
            flow, target = data.get("flow"), data.get("target")
            vals = f" (Vorlauf {_fmt(flow)} °C statt {_fmt(target)} °C)" if flow is not None and target is not None else ""
            return "Heizkreis-Mischer reagiert nicht", (
                f"Der Vorlauf ist seit 30 Minuten deutlich zu heiß{vals}. Mischermotor prüfen – "
                "am 04.12. half es, die Heizung kurz stromlos zu machen.")
        if kind == "oil_mismatch":
            more = "mehr" if data.get("percent", 0) > 0 else "weniger"
            return "Ölrechnung passt nicht zum Tankstand", (
                f"Laut Oilfox wurden in {_fmt(data.get('days', 0))} Tagen {_fmt(data.get('fox', 0))} l verbraucht, "
                f"laut Brennerlaufzeit {_fmt(data.get('burner', 0))} l – {abs(data.get('percent', 0))} % {more}. "
                "Ölmenge je Brennerstunde (Düse, Pumpendruck) in SmartHeat prüfen – oder hängt der Oilfox schief?")
        if kind == "boiler_offline":
            return "Keine Daten vom Kessel", (
                f"Seit {data.get('minutes')} Minuten kommen keine Werte vom Kessel (CAN-Bus/Raspberry Pi). "
                "Die Heizung läuft davon unabhängig weiter.")
        if kind == "oil_low":
            days = data.get("days")
            reach = f" – reicht bei diesem Wetter noch etwa {days} Tage" if days else ""
            fits = f" In den Tank passen jetzt etwa {data['refill']:,} Liter.".replace(",", ".") if data.get("refill") else ""
            return "Heizöl wird knapp", f"Noch etwa {data.get('litres')} Liter im Tank{reach}. Zeit zum Bestellen.{fits}"
        if kind == "hot_water_low":
            return "Warmwasser wird knapp", f"Oben im Speicher sind nur noch {_fmt(data.get('temp', 0))} °C – Duschen und Baden reicht eventuell nicht mehr lange."
        if kind == "rain_window":
            what = "schneit" if data.get("snow") else "regnet"
            return f"{room}: Fenster offen – es {what}", f"Draußen {what} es und im Raum {room} ist ein Fenster offen. Bitte schließen."
        if kind == "season_hint":
            if data.get("advice") == "start":
                frost = f", nachts bis {_fmt(data['low'])} °C" if data.get("low") is not None and data["low"] <= 0 else ""
                return "Heizsaison einschalten?", (
                    f"Die nächsten Tage werden im Schnitt nur {_fmt(data.get('mean', 0))} °C{frost}. "
                    "Die Heizsaison ist noch aus – soll ich wieder heizen? Schalte dazu den Heizsaison-Schalter ein.")
            return "Heizsaison beenden?", (
                f"Die nächsten Tage werden im Schnitt {_fmt(data.get('mean', 0))} °C warm. "
                "Wenn du den Heizsaison-Schalter ausschaltest, bleiben die Heizkörper zu und die Ventile werden monatlich bewegt.")
        if kind == "legionella_due":
            return "Legionellenschutz überfällig", (
                f"Der Speicher war seit {data.get('days')} Tagen nicht mehr auf 60 °C. "
                "Mit Sonnenstrom hat es nicht geklappt – bitte einmal aufheizen (Heizstab, Kessel oder Holzofen)."
            )
        if kind == "oil_refill":
            return "Tank befüllt", f"Es wurden etwa {data.get('litres')} Liter Heizöl nachgefüllt."
        if kind == "weekly_report":
            return "Heizung – Wochenbericht", data.get("text", "")
        if kind == "valve_exercise":
            return "Ventilschutz", f"Alle Thermostate öffnen für {round(data.get('minutes', 5))} Minuten ganz und schließen danach wieder, damit die Ventile nicht festsitzen."
        if kind == "window_drop":
            return f"{room}: Fenster offen?", f"Die Temperatur ist plötzlich um {_fmt(data.get('drop', 1))} °C gefallen – die Heizung macht kurz Pause."
        if kind == "away":
            return "Niemand zu Hause", f"Die Heizung wurde auf höchstens {_fmt(data.get('temp', 17))} °C abgesenkt."
        if kind == "returning":
            eta = data.get("eta")
            when = f" – Ankunft in etwa {round(eta)} Minuten" if eta else ""
            return "Willkommen zurück", f"{data.get('name')} ist auf dem Heimweg{when}. Die Heizung startet."
        return None

    def wood_night(self, now: datetime) -> bool:
        """22:00–05:30 (Mon–Fri) / 22:00–07:30 (Sat, Sun, public holidays and other free days)."""
        st = self.settings
        start = parse_hm(st.get("wood_refill_night_start") or "22:00")
        m = now.hour * 60 + now.minute
        if m >= start:
            return True
        free = now.weekday() >= 5 or now.date() in (getattr(self.manager, "free_days", None) or {})
        end = parse_hm(st.get("wood_refill_night_end_free" if free else "wood_refill_night_end") or ("07:30" if free else "05:30"))
        return m < end

    def _quiet(self, now: datetime) -> bool:
        start, end = self.settings.get("notify_quiet_start"), self.settings.get("notify_quiet_end")
        if not start or not end:
            return False
        m = now.hour * 60 + now.minute
        s, e = parse_hm(start), parse_hm(end)
        if s == e:
            return False
        return s <= m < e if s < e else (m >= s or m < e)

    # ------------------------------------------------------------ recipients
    def group_members(self, service: str, _seen: set | None = None) -> list[str] | None:
        """Member services of a notify group (recursive), None if it is no group."""
        service = service.removeprefix("notify.")
        groups = {}
        for platform in (self.hass.data.get(NOTIFY_SERVICES) or {}).get("group", []):
            name = getattr(platform, "_service_name", None)
            if name:
                groups[name] = platform
        if service not in groups:
            return None
        seen = _seen or set()
        if service in seen:
            return []
        seen.add(service)
        out: list[str] = []
        for ent in getattr(groups[service], "entities", []):
            member = str(ent.get("action") or ent.get("service") or "").removeprefix("notify.")
            if not member:
                continue
            sub = self.group_members(member, seen)
            out.extend(sub if sub is not None else [member])
        return list(dict.fromkeys(out))

    def auto_person(self, service: str) -> str | None:
        """Person whose Companion App registers this notify service."""
        service = service.removeprefix("notify.")
        if not service.startswith("mobile_app_"):
            return None
        ent_reg, dev_reg = er.async_get(self.hass), dr.async_get(self.hass)
        for pid in self.hass.states.async_entity_ids("person"):
            st = self.hass.states.get(pid)
            for tracker in (st.attributes.get("device_trackers") or []) if st else []:
                ent = ent_reg.async_get(tracker)
                if not ent or ent.platform != "mobile_app" or not ent.device_id:
                    continue
                dev = dev_reg.async_get(ent.device_id)
                if dev and f"mobile_app_{slugify(dev.name or '')}" == service:
                    return pid
        return None

    def person_for(self, service: str) -> str | None:
        service = service.removeprefix("notify.")
        manual = (self.settings.get("notify_person_map") or {}).get(service)
        if manual == "-":
            return None              # explicitly "always deliver"
        return manual or self.auto_person(service)

    def is_home(self, person: str | None) -> bool | None:
        if not person:
            return None
        st = self.hass.states.get(person)
        return None if st is None else st.state == "home"

    def recipients(self, kind: str) -> dict[str, list[str]]:
        """device service -> names of the targets (devices/groups) it came from."""
        out: dict[str, list[str]] = {}
        for t in self.settings.get("notify_targets", []):
            events = t.get("events", DEFAULT_EVENTS)
            if kind not in events and not (kind in NEW_KINDS and NEW_KINDS[kind] in events
                                           and kind not in t.get("events_off", [])):
                continue
            svc = t["service"].removeprefix("notify.")
            members = self.group_members(svc)
            for dev in (members if members is not None else [svc]):
                out.setdefault(dev, []).append(svc)
        return out

    def info(self) -> dict:
        """For the panel: what each notify service is and who it belongs to."""
        services = sorted(self.hass.services.async_services().get("notify", {}).keys())
        res = {}
        for svc in services:
            members = self.group_members(svc)
            res[svc] = {
                "group": members is not None,
                "members": [
                    {"service": m, "person": self.person_for(m), "home": self.is_home(self.person_for(m))}
                    for m in (members or [])
                ],
                "person": None if members is not None else self.person_for(svc),
                "auto_person": None if members is not None else self.auto_person(svc),
                "home": None if members is not None else self.is_home(self.person_for(svc)),
                "pending": len((self.manager.store.runtime.get("notify_queue") or {}).get(svc, {})),
            }
        return res

    # ------------------------------------------------------------ sending
    def critical(self, kind: str) -> bool:
        return kind in (self.settings.get("notify_critical") or [])

    def _deliver_now(self, kind: str, person: str | None, nobody_home: bool, quiet: bool) -> str:
        """'send', 'queue' or 'drop' for one device."""
        if self.critical(kind):
            return "send"          # errors: at once, to everybody subscribed, also in quiet hours
        if kind in NIGHT_DROP:
            if self.wood_night(dt_util.now()):
                return "drop"
            quiet = False          # own night instead of the general quiet hours
        if not self.settings.get("notify_presence", True) or person is None:
            home = True
        else:
            home = self.is_home(person) is not False
        if kind in ALWAYS_SEND:
            return "send"
        if kind in ("window_long", "rain_window"):
            if home or nobody_home:
                return "send"      # open window while nobody is home: tell everybody
            return "queue"
        if quiet:
            return "drop" if kind in NO_QUEUE else "queue"
        if home:
            return "send"
        return "drop" if kind in NO_QUEUE else "queue"

    def _nobody_home(self) -> bool:
        persons = self.hass.states.async_entity_ids("person")
        return bool(persons) and not any((st := self.hass.states.get(p)) and st.state == "home" for p in persons)

    # ---- protocol: every message that went out (or waits), so a deleted push can be found again
    LOG_MAX = 300
    LOG_DAYS = 30

    def _log(self, kind: str, area_id: str | None, data: dict, title: str, text: str, critical: bool) -> dict:
        now = dt_util.now()
        log = self.manager.store.runtime.setdefault("notify_log", [])
        try:
            clean = json.loads(json.dumps(data or {}, default=str))
        except (TypeError, ValueError):
            clean = {}
        entry = {"id": f"{int(now.timestamp() * 1000)}-{secrets.token_hex(3)}", "at": now.isoformat(), "kind": kind, "area_id": area_id,
                 "room": self._room(area_id) if area_id else None, "title": title, "text": text,
                 "critical": critical, "data": clean, "sent": [], "queued": [], "later": [], "dropped": []}
        log.append(entry)
        cut = now - timedelta(days=self.LOG_DAYS)
        while log and (len(log) > self.LOG_MAX or (dt_util.parse_datetime(log[0]["at"]) or now) < cut):
            log.pop(0)
        self.manager.store.async_delay_save_runtime()
        # also into Home Assistant's logbook (Verlauf/Logbuch), if available
        if self.hass.services.has_service("logbook", "log"):
            self.hass.async_create_task(self.hass.services.async_call(
                "logbook", "log", {"name": "SmartHeat", "message": f"{title} – {text}", "domain": "smartheat"},
                blocking=False))
        return entry

    def _log_entry(self, log_id: str | None) -> dict | None:
        if not log_id:
            return None
        return next((e for e in reversed(self.manager.store.runtime.get("notify_log") or []) if e["id"] == log_id), None)

    def log(self) -> list[dict]:
        return list(reversed(self.manager.store.runtime.get("notify_log") or []))

    async def async_handle(self, kind: str, area_id: str | None, data: dict) -> int:
        """Deliver an event to everybody subscribed – now, or on arrival. Returns number sent."""
        if kind not in EVENT_KINDS:
            return 0
        if kind in WINDOW_KINDS and not self.manager.season_active():
            return 0  # outside the heating season open windows don't matter
        devices = self.recipients(kind)
        if not devices:
            return 0
        now = dt_util.now()
        key = (kind, area_id, data.get("entity_id"))
        cooldown = EVENT_KINDS[kind]
        if cooldown and key in self._last and now - self._last[key] < cooldown:
            return 0
        msg = self.message(kind, area_id, data)
        if not msg:
            return 0
        self._last[key] = now
        title, text = msg
        quiet = self._quiet(now) and kind != "window_long"
        nobody = self._nobody_home()
        sent = 0
        entry = self._log(kind, area_id, data, title, text, self.critical(kind))
        for dev in devices:
            action = self._deliver_now(kind, self.person_for(dev), nobody, quiet)
            if action == "send":
                if await self.async_send(dev, title, text, f"smartheat_{kind}_{area_id or 'house'}",
                                         self.manager.notify_actions(kind, area_id, data),
                                         critical=self.critical(kind)):
                    sent += 1
                    entry["sent"].append(dev)
                else:
                    entry["dropped"].append({"dev": dev, "why": "Versand fehlgeschlagen"})
            elif action == "queue":
                self._enqueue(dev, kind, area_id, data, now, entry["id"])
                entry["queued"].append(dev)
            else:
                entry["dropped"].append({"dev": dev, "why": "nachts nicht gesendet" if kind in NIGHT_DROP else "nicht gesendet"})
        return sent

    def _enqueue(self, dev: str, kind: str, area_id: str | None, data: dict, now: datetime, log_id: str | None = None) -> None:
        q = self.manager.store.runtime.setdefault("notify_queue", {}).setdefault(dev, {})
        q[f"{kind}|{area_id}|{data.get('entity_id')}"] = {
            "kind": kind, "area_id": area_id, "data": data, "created": now.isoformat(), "log_id": log_id,
        }
        self.manager.store.async_delay_save_runtime()

    async def async_flush(self) -> int:
        """Deliver queued messages to people who are home now (and outside quiet hours)."""
        queue = self.manager.store.runtime.get("notify_queue") or {}
        if not queue:
            return 0
        now = dt_util.now()
        quiet = self._quiet(now)
        sent = 0
        for dev in list(queue):
            items = queue[dev]
            for k in list(items):
                item = items[k]
                created = dt_util.parse_datetime(item["created"])
                entry = self._log_entry(item.get("log_id"))
                expired = not created or now - created > timedelta(hours=24)
                if expired or self.manager.notification_resolved(item["kind"], item["area_id"], item["data"]):
                    del items[k]
                    if entry is not None:
                        entry["dropped"].append({"dev": dev, "why": "nach 24 Stunden verworfen" if expired
                                                 else "Grund war vorbei, bevor jemand heimkam", "at": now.isoformat()})
                    continue
                if item["kind"] in NIGHT_DROP and self.wood_night(now):
                    del items[k]              # a reminder from the evening is pointless next morning
                    if entry is not None:
                        entry["dropped"].append({"dev": dev, "why": "nachts verworfen", "at": now.isoformat()})
                    continue
                person = self.person_for(dev)
                home = person is None or self.is_home(person) is not False
                if not home or (quiet and item["kind"] not in ("window_long", *NIGHT_DROP)):
                    continue
                msg = self.message(item["kind"], item["area_id"], item["data"])
                del items[k]
                if not msg:
                    continue
                title, text = msg
                text = f"{text} (seit {dt_util.as_local(created).strftime('%H:%M')} Uhr)"
                if await self.async_send(dev, title, text, f"smartheat_{item['kind']}_{item['area_id'] or 'house'}",
                                         self.manager.notify_actions(item["kind"], item["area_id"], item["data"]),
                                         critical=self.critical(item["kind"])):
                    sent += 1
                    if entry is not None:
                        entry["later"].append({"dev": dev, "at": now.isoformat(), "text": text})
            if not items:
                del queue[dev]
        self.manager.store.async_delay_save_runtime()
        return sent

    async def async_send(self, service: str, title: str, text: str, tag: str | None = None,
                         actions: list[dict] | None = None, critical: bool = False) -> bool:
        service = service.removeprefix("notify.")
        if not self.hass.services.has_service("notify", service):
            _LOGGER.warning("SmartHeat: Benachrichtigungsdienst notify.%s nicht gefunden", service)
            return False
        data = {"title": title, "message": text}
        if service.startswith("mobile_app_"):
            data["data"] = {"group": "smartheat", **({"tag": tag} if tag else {}),
                            **({"actions": actions} if actions else {})}
            if critical:
                data["data"].update(CRITICAL_DATA)
        try:
            await self.hass.services.async_call("notify", service, data, blocking=False)
            return True
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("SmartHeat: Benachrichtigung an %s fehlgeschlagen: %s", service, err)
            return False

    async def async_clear(self, kinds: list[str], area_id: str | None) -> None:
        """Remove notifications from phones (Companion App) once resolved."""
        devices = set()
        for kind in kinds:
            devices.update(self.recipients(kind))
        for service in devices:
            if not service.startswith("mobile_app_") or not self.hass.services.has_service("notify", service):
                continue
            for kind in kinds:
                await self.hass.services.async_call("notify", service, {
                    "message": "clear_notification", "data": {"tag": f"smartheat_{kind}_{area_id or 'house'}"},
                }, blocking=False)
