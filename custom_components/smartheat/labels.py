"""German labels for the device settings of thermostats (Zigbee2MQTT, Tado, …)."""
from __future__ import annotations

import re

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

# key -> (label, group, help text)
# groups: "setting" (shown), "value" (shown read-only), "diag" (collapsed), "hidden"
LABELS: dict[str, tuple[str, str, str]] = {
    # common
    "child_lock": ("Kindersicherung", "setting", "Sperrt die Bedienung am Thermostat."),
    "local_temperature_calibration": ("Temperatur-Korrektur", "setting", "Gleicht eine falsch messende Thermostat-Temperatur aus."),
    "external_temperature_input": ("Temperatur vom Raumsensor", "setting", "Wird verwendet, wenn die Temperaturquelle auf „Raumsensor“ steht."),
    "battery": ("Batterie", "value", ""),
    "battery_low": ("Batterie schwach", "value", ""),
    "voltage": ("Batteriespannung", "diag", ""),
    "linkquality": ("Funksignal", "diag", ""),
    "running_state": ("Heizt gerade", "value", ""),
    "identify": ("Gerät blinken lassen", "setting", "Hilft, das Thermostat im Raum zu finden."),
    "update": ("Firmware", "diag", ""),
    "update_available": ("Update verfügbar", "diag", ""),
    "local_temperature": ("Gemessene Temperatur", "value", ""),
    "device_temperature": ("Gerätetemperatur", "diag", ""),
    "power_outage_count": ("Anzahl Stromunterbrechungen", "diag", ""),
    # Sonoff TRVZB
    "open_window": ("Eigene Fenstererkennung", "setting", "Das Thermostat schaltet ab, wenn die Temperatur plötzlich fällt. SmartHeat nutzt zusätzlich deine Fenstersensoren."),
    "frost_protection_temperature": ("Frostschutz-Temperatur", "setting", "Unter diesem Wert heizt das Thermostat auch im ausgeschalteten Zustand."),
    "temperature_sensor_select": ("Temperaturquelle", "setting", ""),
    "valve_opening_degree": ("Ventil höchstens öffnen", "setting", "Begrenzt, wie weit das Ventil beim Heizen öffnet."),
    "valve_closing_degree": ("Ventil im Ruhezustand schließen", "setting", ""),
    "temperature_accuracy": ("Regelgenauigkeit", "setting", "Ab welcher Abweichung das Thermostat nachregelt."),
    "smart_temperature_control": ("Intelligente Regelung", "setting", "Das Thermostat regelt das Ventil feinstufig (PID)."),
    "temporary_mode_select": ("Kurzzeit-Modus", "setting", ""),
    "temporary_mode_duration": ("Dauer Kurzzeit-Modus", "setting", ""),
    "timer_mode_target_temp": ("Temperatur im Timer-Modus", "setting", ""),
    "screen_orientation": ("Display-Ausrichtung", "setting", ""),
    "idle_steps": ("Motorschritte im Leerlauf", "diag", ""),
    "closing_steps": ("Motorschritte zum Schließen", "diag", ""),
    "valve_opening_limit_voltage": ("Spannung Ventil offen", "diag", ""),
    "valve_closing_limit_voltage": ("Spannung Ventil zu", "diag", ""),
    "valve_motor_running_voltage": ("Motorspannung", "diag", ""),
    # Aqara E1
    "window_detection": ("Eigene Fenstererkennung", "setting", "Das Thermostat schaltet ab, wenn die Temperatur plötzlich fällt. SmartHeat nutzt zusätzlich deine Fenstersensoren."),
    "window_open": ("Fenster offen (laut Thermostat)", "value", ""),
    "valve_detection": ("Ventilüberwachung", "setting", "Meldet, wenn das Ventil nicht richtig arbeitet."),
    "valve_alarm": ("Ventilalarm", "value", ""),
    "away_preset_temperature": ("Temperatur bei Abwesenheit (Gerät)", "setting", ""),
    "sensor": ("Temperaturquelle", "setting", ""),
    "calibrate": ("Ventil kalibrieren", "setting", "Fährt das Ventil einmal komplett auf und zu."),
    "calibrated": ("Kalibriert", "value", ""),
    "setup": ("Einrichtungsmodus", "diag", ""),
    "preset": ("Gerätemodus", "diag", ""),
    "system_mode": ("Betriebsart", "diag", ""),
    # managed by SmartHeat – not shown
    "schedule": ("Gerätezeitplan aktiv", "hidden", ""),
    "schedule_settings": ("Gerätezeitplan", "hidden", ""),
}
for _day in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"):
    LABELS[f"weekly_schedule_{_day}"] = ("Gerätezeitplan", "hidden", "")

OPTIONS: dict[str, str] = {
    "local_temperature": "Eingebauter Sensor", "remote_temperature": "Raumsensor",
    "remote_source_offline": "Raumsensor offline", "internal": "Eingebauter Sensor", "external": "Raumsensor",
    "boost": "Boost (volle Leistung)", "timer": "Timer", "manual": "Manuell", "away": "Abwesend",
    "auto": "Zeitplan", "heat": "Heizen", "off": "Aus", "idle": "Ruht", "on": "An",
    "normal": "Normal", "inverted": "Gedreht", "LOCK": "Gesperrt", "UNLOCK": "Entsperrt",
    "calibrate": "Kalibrieren", "identify": "Blinken",
}

STATE_WORDS = {"on": "Ja", "off": "Nein", "true": "Ja", "false": "Nein", "unavailable": "nicht erreichbar", "unknown": "unbekannt"}

_IEEE = re.compile(r"^0x[0-9a-fA-F]+_")


def entity_key(unique_id: str | None, original_name: str | None, base_topic: str) -> str:
    """Derive the Zigbee2MQTT property name, e.g. 'child_lock'."""
    if unique_id and _IEEE.match(unique_id):
        key = _IEEE.sub("", unique_id)
        for suffix in (f"_{base_topic}", "_zigbee2mqtt"):
            if key.endswith(suffix):
                key = key[: -len(suffix)]
        return key
    return re.sub(r"[^a-z0-9]+", "_", (original_name or "").lower()).strip("_")


def describe_device(hass: HomeAssistant, thermostat_id: str, base_topic: str) -> list[dict]:
    """All other entities of the thermostat's device, labelled in German."""
    ent_reg = er.async_get(hass)
    entry = ent_reg.async_get(thermostat_id)
    if not entry or not entry.device_id:
        return []
    dev = dr.async_get(hass).async_get(entry.device_id)
    out = []
    for e in er.async_entries_for_device(ent_reg, entry.device_id):
        if e.entity_id == thermostat_id or e.disabled_by:
            continue
        state = hass.states.get(e.entity_id)
        if state is None:
            continue
        domain = e.entity_id.split(".")[0]
        key = entity_key(e.unique_id, e.original_name, base_topic)
        label, group, help_text = LABELS.get(key, (None, None, ""))
        if label is None:
            name = state.name or e.entity_id
            if dev and name.startswith(dev.name or "\0"):
                name = name[len(dev.name):].strip() or name
            label = name[:1].upper() + name[1:]
            group = "setting" if domain in ("number", "select", "switch", "button", "text") else "value"
            if e.entity_category == "diagnostic":
                group = "diag"
        if domain == "climate":
            continue
        options = state.attributes.get("options") or []
        out.append({
            "entity_id": e.entity_id,
            "domain": domain,
            "key": key,
            "label": label,
            "help": help_text,
            "group": group,
            "state": state.state,
            "state_label": (
                STATE_WORDS.get(state.state, state.state) if domain == "binary_sensor"
                else state.state if domain in ("number", "sensor")
                else OPTIONS.get(state.state, STATE_WORDS.get(state.state, state.state))
            ),
            "unit": state.attributes.get("unit_of_measurement"),
            "min": state.attributes.get("min"),
            "max": state.attributes.get("max"),
            "step": state.attributes.get("step"),
            "options": [{"value": o, "label": OPTIONS.get(o, o)} for o in options],
        })
    order = {"setting": 0, "value": 1, "diag": 2, "hidden": 3}
    out.sort(key=lambda x: (order.get(x["group"], 9), x["label"]))
    return out
