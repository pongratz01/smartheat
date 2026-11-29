"""Voice control via Home Assistant Assist (German sentences)."""
from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import intent

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)
MARKER = "# SmartHeat – automatisch erstellt. Eigene Änderungen? Diese Zeile löschen, dann wird die Datei nicht mehr überschrieben."

SENTENCES = MARKER + '''
language: "de"
intents:
  SmartHeatBoost:
    data:
      - sentences:
          - "(mach|mache) [(das|den|die)] {area} [schnell|schön] warm"
          - "boost [(im|in der|in den|für [das|den|die])] {area}"
          - "heiz [(das|den|die)] {area} [kurz|schnell] (auf|durch)"
  SmartHeatReset:
    data:
      - sentences:
          - "[(im|in der|in den)] {area} [wieder] zurück zum heizplan"
          - "heizplan [(im|in der|in den)] {area} wieder (aktivieren|einschalten)"
  SmartHeatTemperature:
    data:
      - sentences:
          - "wie warm ist (es|das|der|die) [(im|in der|in den)] {area}"
          - "welche temperatur hat [(das|der|die)] {area}"
  SmartHeatStatus:
    data:
      - sentences:
          - "wie (steht es um|läuft) die heizung"
          - "heizung status"
          - "heizt (gerade )?(irgendwas|ein raum)"
  SmartHeatVacationStart:
    data:
      - sentences:
          - "(wir fahren|ich fahre) in [den] urlaub"
          - "urlaubsmodus (an|ein|starten|einschalten)"
  SmartHeatVacationStop:
    data:
      - sentences:
          - "(wir sind|ich bin) [wieder] (zurück|zu hause|daheim) aus dem urlaub"
          - "urlaubsmodus (aus|beenden|ausschalten)"
'''


def _fmt(t) -> str:
    return "unbekannt" if t is None else f"{float(t):.1f}".replace(".", ",") + " Grad"


def _room(hass: HomeAssistant, intent_obj) -> tuple[object | None, str]:
    slot = intent_obj.slots.get("area", {})
    value = str(slot.get("value") or slot.get("text") or "")
    reg = ar.async_get(hass)
    area = reg.async_get_area(value) or reg.async_get_area_by_name(value)
    if area is None:
        for a in reg.async_list_areas():
            if a.name.lower() == value.lower() or value.lower() in [x.lower() for x in (a.aliases or [])]:
                area = a
                break
    manager = hass.data[DOMAIN].get("manager")
    if area is None or manager is None:
        return None, value
    return manager.rooms.get(area.id), area.name


class _Base(intent.IntentHandler):
    slot_schema = None

    def respond(self, intent_obj, text: str):
        resp = intent_obj.create_response()
        resp.async_set_speech(text)
        return resp


class BoostHandler(_Base):
    intent_type = "SmartHeatBoost"
    description = "Boost a room (SmartHeat)"

    async def async_handle(self, intent_obj):
        room, name = _room(intent_obj.hass, intent_obj)
        if room is None:
            return self.respond(intent_obj, f"Den Raum {name} regelt SmartHeat nicht.")
        await room.async_boost()
        s = room.settings
        return self.respond(intent_obj, f"Okay, {name} heizt jetzt {s['boost_minutes']} Minuten auf {_fmt(s['boost_temp'])}.")


class ResetHandler(_Base):
    intent_type = "SmartHeatReset"
    description = "Back to schedule (SmartHeat)"

    async def async_handle(self, intent_obj):
        room, name = _room(intent_obj.hass, intent_obj)
        if room is None:
            return self.respond(intent_obj, f"Den Raum {name} regelt SmartHeat nicht.")
        await room.async_clear_override()
        return self.respond(intent_obj, f"{name} heizt wieder nach Plan.")


class TemperatureHandler(_Base):
    intent_type = "SmartHeatTemperature"
    description = "Room temperature (SmartHeat)"

    async def async_handle(self, intent_obj):
        room, name = _room(intent_obj.hass, intent_obj)
        if room is None:
            return self.respond(intent_obj, f"Den Raum {name} regelt SmartHeat nicht.")
        st = room.status()
        target = "aus" if st["hvac"] == "off" else _fmt(st["target"])
        hum = f", die Luftfeuchtigkeit {round(st['current_humidity'])} Prozent" if st.get("current_humidity") is not None else ""
        return self.respond(intent_obj, f"Im Raum {name} sind es {_fmt(st['current_temperature'])}{hum}. Ziel ist {target}.")


class StatusHandler(_Base):
    intent_type = "SmartHeatStatus"
    description = "Heating status (SmartHeat)"

    async def async_handle(self, intent_obj):
        m = intent_obj.hass.data[DOMAIN]["manager"]
        h = m.house_status()
        reg = ar.async_get(intent_obj.hass)
        heating = [reg.async_get_area(a).name for a, r in m.rooms.items() if r.status_heating() and reg.async_get_area(a)]
        parts = [f"Gerade heizen {len(heating)} Räume: {', '.join(heating)}." if len(heating) > 1
                 else f"Gerade heizt {heating[0]}." if heating else "Gerade heizt kein Raum."]
        if h.get("outdoor_temp") is not None:
            parts.append(f"Draußen sind es {_fmt(h['outdoor_temp'])}.")
        if h.get("problems"):
            parts.append(f"Es gibt {h['problems']} offene Hinweise im Heizungs-Panel.")
        oil = h.get("energy", {})
        if oil.get("reach_days"):
            parts.append(f"Das Heizöl reicht noch etwa {oil['reach_days']} Tage.")
        return self.respond(intent_obj, " ".join(parts))


class VacationStartHandler(_Base):
    intent_type = "SmartHeatVacationStart"
    description = "Start vacation (SmartHeat)"

    async def async_handle(self, intent_obj):
        await intent_obj.hass.services.async_call(DOMAIN, "vacation_start", {}, blocking=True)
        return self.respond(intent_obj, "Schönen Urlaub! Die Heizung bleibt jetzt niedrig, bis ihr zurück seid.")


class VacationStopHandler(_Base):
    intent_type = "SmartHeatVacationStop"
    description = "Stop vacation (SmartHeat)"

    async def async_handle(self, intent_obj):
        await intent_obj.hass.services.async_call(DOMAIN, "vacation_stop", {}, blocking=True)
        return self.respond(intent_obj, "Willkommen zurück! Die Heizung läuft wieder nach Plan.")


HANDLERS = [BoostHandler, ResetHandler, TemperatureHandler, StatusHandler, VacationStartHandler, VacationStopHandler]


async def async_setup_assist(hass: HomeAssistant) -> str:
    """Register intents and install the German sentences. Returns a status text."""
    for handler in HANDLERS:
        try:
            intent.async_register(hass, handler())
        except Exception as err:  # noqa: BLE001 - already registered
            _LOGGER.debug("intent %s: %s", handler.intent_type, err)
    path = Path(hass.config.path("custom_sentences", "de", "smartheat.yaml"))

    def _write() -> str:
        if path.exists() and MARKER not in path.read_text(encoding="utf-8"):
            return "eigene Datei behalten"
        if path.exists() and path.read_text(encoding="utf-8") == SENTENCES:
            return "aktuell"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(SENTENCES, encoding="utf-8")
        return "installiert"

    result = await hass.async_add_executor_job(_write)
    if result == "installiert" and hass.services.has_service("conversation", "reload"):
        try:
            await hass.services.async_call("conversation", "reload", {}, blocking=False)
        except Exception:  # noqa: BLE001
            pass
    return result
