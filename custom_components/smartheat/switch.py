"""House switch: bleed all radiators (all valves fully open for a while)."""
from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .const import DOMAIN, NAME, SIGNAL_HOUSE


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([BleedSwitch(hass.data[DOMAIN]["manager"])])


class BleedSwitch(SwitchEntity):
    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_translation_key = "house_bleed"
    _attr_icon = "mdi:radiator"
    _attr_unique_id = "smartheat_house_bleed"

    def __init__(self, manager) -> None:
        self.manager = manager
        self.entity_id = "switch.smartheat_house_bleed"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, "house")}, name=f"{NAME} Haus", manufacturer=NAME,
            model="Haus", entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def is_on(self) -> bool:
        return self.manager.bleed_active()

    @property
    def extra_state_attributes(self):
        ex = self.manager.store.runtime.get("exercise", {})
        return {"until": ex.get("until") if self.is_on else None,
                "minutes": self.manager.store.settings["bleed_minutes"]}

    async def async_turn_on(self, **kwargs) -> None:
        await self.manager.async_start_exercise("bleed")

    async def async_turn_off(self, **kwargs) -> None:
        if self.manager.bleed_active():
            await self.manager.async_stop_exercise()

    async def async_added_to_hass(self) -> None:
        @callback
        def _update() -> None:
            self.async_write_ha_state()
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_HOUSE, _update))
