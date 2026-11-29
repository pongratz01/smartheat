"""Per room binary sensors: heating active, ventilation recommended."""
from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity

from .entity import SmartHeatEntity, setup_dynamic_platform


async def async_setup_entry(hass, entry, async_add_entities):
    await setup_dynamic_platform(
        hass, entry, async_add_entities,
        lambda m, a: [HeatingBinary(m, a), VentilateBinary(m, a)],
        "binary_sensor",
    )


class _RoomBinary(SmartHeatEntity, BinarySensorEntity):
    key = ""

    def __init__(self, manager, area_id):
        super().__init__(manager, area_id)
        self._attr_unique_id = f"smartheat_{area_id}_{self.key}"
        self._attr_translation_key = self.key
        self.entity_id = f"binary_sensor.smartheat_{area_id}_{self.key}"


class HeatingBinary(_RoomBinary):
    key = "heating"
    _attr_device_class = BinarySensorDeviceClass.HEAT

    @property
    def is_on(self):
        return self.room.status_heating() if self.room else None


class VentilateBinary(_RoomBinary):
    key = "ventilate"
    _attr_icon = "mdi:window-open-variant"

    @property
    def is_on(self):
        return bool(self.room and self.room.advice and self.room.advice.recommended)

    @property
    def extra_state_attributes(self):
        a = self.room.advice if self.room else None
        return {"reason": a.reason, "minutes": a.minutes, "level": a.level} if a else {}
