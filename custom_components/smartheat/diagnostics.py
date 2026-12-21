"""Diagnostics download (Settings → Devices & services → SmartHeat → ⋮ → Download diagnostics).

Helps to find out what SmartHeat saw and decided when something went wrong.
"""
from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN

TO_REDACT = {"latitude", "longitude", "notify_person_map", "notify_targets", "gps_accuracy"}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any]:
    mgr = hass.data[DOMAIN]["manager"]
    house = dict(mgr.house_status())
    house.pop("persons", None)          # names and positions stay at home
    rooms = {}
    for area_id, room in mgr.rooms.items():
        st = room.status()
        rooms[area_id] = {k: st.get(k) for k in (
            "reason", "target", "current_temperature", "heating", "override", "window_open", "window_from",
            "window_by_drop", "overshoot", "base_heat", "thermostats", "log", "no_heat",
            "temperature_source", "health", "sensor_gap")}
        # raw readings of every sensor of the room and the thermostats' sensor selection
        rooms[area_id]["sensors"] = [
            {k: s.get(k) for k in ("entity_id", "role", "state", "last_seen", "issue", "excluded")}
            for s in room.sensor_overview()]
        rooms[area_id]["sensor_select"] = {
            t["entity_id"]: (hass.states.get(sel).state if (sel := room._sensor_select_entity(t["entity_id"]))
                             and hass.states.get(sel) else None)
            for t in room.cfg.get("thermostats", [])}
        rooms[area_id]["config"] = {k: v for k, v in room.cfg.items() if k not in ("schedule", "profiles")}
    runtime = {k: mgr.store.runtime.get(k) for k in ("presence_log", "tado_writes", "overshoot", "base_heat",
                                                      "room_temp", "external")}
    runtime["notify_log"] = list(mgr.store.runtime.get("notify_log") or [])[-60:]
    return async_redact_data({"version": entry.version, "settings": dict(mgr.store.settings),
                              "house": house, "rooms": rooms, "runtime": runtime}, TO_REDACT)
