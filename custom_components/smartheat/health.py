"""Sensor health: is every sensor SmartHeat relies on still alive and plausible?

Liveness is judged per *device*, not per value: Zigbee2MQTT publishes the whole
device payload (battery, link quality, voltage, …) with every message, and Home
Assistant stores ``last_reported`` even if a value did not change. A window
contact that stays closed for days is therefore still "alive" as long as any
entity of its device reports.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

ROLE_LABEL = {
    "window": "Fenster-/Türsensor",
    "temperature": "Temperatursensor",
    "humidity": "Feuchtesensor",
    "thermostat": "Thermostat",
}


@dataclass
class Issue:
    entity_id: str
    role: str
    kind: str        # unavailable | stale | implausible | battery | stuck_open
    text: str
    since: datetime

    def as_dict(self) -> dict:
        return {"entity_id": self.entity_id, "role": self.role, "kind": self.kind,
                "text": self.text, "since": self.since.isoformat()}


def _reported(state: State) -> datetime:
    return getattr(state, "last_reported", None) or state.last_updated


def device_last_seen(hass: HomeAssistant, entity_id: str) -> tuple[datetime | None, bool]:
    """(latest report of any entity of the same device, has_device)."""
    reg = er.async_get(hass)
    ent = reg.async_get(entity_id)
    own = hass.states.get(entity_id)
    if not ent or not ent.device_id:
        return (_reported(own) if own else None), False
    latest = None
    for e in er.async_entries_for_device(reg, ent.device_id):
        st = hass.states.get(e.entity_id)
        if st is None or st.state in ("unavailable", "unknown"):
            continue
        ts = _reported(st)
        latest = ts if latest is None or ts > latest else latest
    return latest, True


def device_battery(hass: HomeAssistant, entity_id: str) -> float | None:
    reg = er.async_get(hass)
    ent = reg.async_get(entity_id)
    st = hass.states.get(entity_id)
    if st and st.attributes.get("battery") is not None:
        try:
            return float(st.attributes["battery"])
        except (TypeError, ValueError):
            pass
    if not ent or not ent.device_id:
        return None
    for e in er.async_entries_for_device(reg, ent.device_id):
        if e.entity_id.startswith("sensor.") and (e.device_class or e.original_device_class) == "battery":
            bst = hass.states.get(e.entity_id)
            try:
                return float(bst.state) if bst else None
            except (TypeError, ValueError):
                return None
    return None


def _hours(td: timedelta) -> str:
    h = td.total_seconds() / 3600
    if h < 48:
        return f"{round(h)} Stunden"
    return f"{round(h / 24)} Tagen"


def check(
    hass: HomeAssistant, entity_id: str, role: str, settings: dict, now: datetime,
    reference_temp: float | None = None, season_active: bool = True,
) -> tuple[str, str] | None:
    """Return (kind, German text) if something is wrong right now, else None."""
    st = hass.states.get(entity_id)
    if st is None:
        return "unavailable", "existiert nicht mehr in Home Assistant"
    if st.state in ("unavailable", "unknown"):
        since = now - st.last_changed
        if since >= timedelta(minutes=30):
            return "unavailable", f"seit {_hours(since)} nicht erreichbar"
        return None

    limit_h = {
        "window": float(settings["health_stale_hours_window"]),
        "thermostat": float(settings["health_stale_hours_thermostat"]),
    }.get(role, float(settings["health_stale_hours_sensor"]))
    seen, has_device = device_last_seen(hass, entity_id)
    if has_device and seen and now - seen > timedelta(hours=limit_h):
        return "stale", f"meldet sich seit {_hours(now - seen)} nicht mehr (Batterie oder Funk prüfen)"

    if role in ("temperature", "humidity"):
        try:
            value = float(st.state)
        except ValueError:
            return "implausible", f"liefert keinen Zahlenwert („{st.state}“)"
        if role == "temperature" and not -10 <= value <= 45:
            return "implausible", f"meldet unplausible {value:.1f} °C".replace(".", ",")
        if role == "humidity" and not 1 <= value <= 100:
            return "implausible", f"meldet unplausible {value:.0f} % Luftfeuchtigkeit"
        if role == "temperature" and reference_temp is not None and abs(value - reference_temp) > 6:
            if now - st.last_changed > timedelta(hours=2):
                return "implausible", (
                    f"weicht seit Stunden um {abs(value - reference_temp):.1f} °C vom Thermostat ab".replace(".", ",")
                )

    if role == "window" and st.state == "on" and season_active:
        open_for = now - st.last_changed
        if open_for > timedelta(hours=24):
            return "stuck_open", f"meldet seit {_hours(open_for)} „offen“ – wirklich offen oder hängt der Sensor?"

    battery = device_battery(hass, entity_id)
    if battery is not None and battery <= float(settings["battery_low"]):
        return "battery", f"Batterie fast leer ({round(battery)} %)"
    return None


def last_seen_iso(hass: HomeAssistant, entity_id: str) -> str | None:
    seen, _ = device_last_seen(hass, entity_id)
    return dt_util.as_local(seen).isoformat() if seen else None
