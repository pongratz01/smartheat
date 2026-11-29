"""Registry helpers: areas, candidate entities, thermostat type detection."""
from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .const import (
    KIND_AQARA,
    KIND_GENERIC,
    KIND_SONOFF,
    KIND_TADO,
    KIND_TADO_LOCAL,
    TADO_CLOUD_PLATFORMS,
    WINDOW_DEVICE_CLASSES,
)


def entity_area(hass: HomeAssistant, entity_id: str) -> str | None:
    ent = er.async_get(hass).async_get(entity_id)
    if ent is None:
        return None
    if ent.area_id:
        return ent.area_id
    if ent.device_id:
        dev = dr.async_get(hass).async_get(ent.device_id)
        return dev.area_id if dev else None
    return None


def entity_device_id(hass: HomeAssistant, entity_id: str) -> str | None:
    ent = er.async_get(hass).async_get(entity_id)
    return ent.device_id if ent else None


def _device_class(hass: HomeAssistant, entity_id: str) -> str | None:
    state = hass.states.get(entity_id)
    if state and state.attributes.get("device_class"):
        return state.attributes["device_class"]
    ent = er.async_get(hass).async_get(entity_id)
    if ent:
        return ent.device_class or ent.original_device_class
    return None


def detect_kind(hass: HomeAssistant, entity_id: str) -> tuple[str, str | None]:
    """Return (kind, zigbee2mqtt friendly name)."""
    ent = er.async_get(hass).async_get(entity_id)
    dev = dr.async_get(hass).async_get(ent.device_id) if ent and ent.device_id else None
    platform = ent.platform if ent else ""
    text = " ".join(
        str(x or "") for x in (
            dev and dev.manufacturer, dev and dev.model, dev and getattr(dev, "model_id", None)
        )
    ).lower()
    z2m_name = None
    if dev and any(i[0] == "mqtt" and str(i[1]).startswith("zigbee2mqtt") for i in dev.identifiers):
        z2m_name = dev.name
    if "trvzb" in text or "trv-zb" in text:
        return KIND_SONOFF, z2m_name
    if "srts-a01" in text or "agl001" in text or "radiator thermostat e1" in text:
        return KIND_AQARA, z2m_name
    if platform in TADO_CLOUD_PLATFORMS:
        return KIND_TADO, None
    if "tado" in text:
        # V3/V3+ through HomeKit, tado X through Matter: local, no tado request limit
        return KIND_TADO_LOCAL, None
    return KIND_GENERIC, z2m_name


def area_candidates(hass: HomeAssistant) -> list[dict]:
    """All HA areas with the entities SmartHeat can use in them."""
    areas = {
        a.id: {
            "area_id": a.id,
            "name": a.name,
            "icon": a.icon,
            "floor_id": getattr(a, "floor_id", None),
            "climates": [],
            "windows": [],
            "temperature": [],
            "humidity": [],
            "co2": [],
        }
        for a in ar.async_get(hass).async_list_areas()
    }
    unassigned = []
    for state in hass.states.async_all(["climate", "binary_sensor", "sensor"]):
        eid = state.entity_id
        if eid.startswith("climate.smartheat_") or eid.startswith("sensor.smartheat_"):
            continue
        area = entity_area(hass, eid)
        domain = eid.split(".")[0]
        dclass = _device_class(hass, eid)
        bucket = None
        if domain == "climate":
            bucket = "climates"
        elif domain == "binary_sensor" and dclass in WINDOW_DEVICE_CLASSES:
            bucket = "windows"
        elif domain == "sensor" and dclass == "temperature":
            bucket = "temperature"
        elif domain == "sensor" and dclass == "humidity":
            bucket = "humidity"
        elif domain == "sensor" and dclass == "carbon_dioxide":
            bucket = "co2"
        if bucket is None:
            continue
        item = {"entity_id": eid, "name": state.name}
        if bucket == "climates":
            kind, z2m = detect_kind(hass, eid)
            item.update(kind=kind, z2m_name=z2m)
        if area in areas:
            areas[area][bucket].append(item)
        elif bucket == "climates":
            unassigned.append(item)
    return [*areas.values(), {"area_id": None, "name": "Ohne Raum", "climates": unassigned,
                              "windows": [], "temperature": [], "humidity": [], "co2": []}]


def area_entities(hass: HomeAssistant, area_id: str, bucket: str, exclude_devices: set[str]) -> list[str]:
    for area in area_candidates(hass):
        if area["area_id"] == area_id:
            return [
                i["entity_id"] for i in area[bucket]
                if entity_device_id(hass, i["entity_id"]) not in exclude_devices
            ]
    return []
