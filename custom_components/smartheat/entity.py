"""Base entity + dynamic platform setup shared by climate and sensor."""
from __future__ import annotations

from collections.abc import Callable

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, NAME, SIGNAL_ROOMS_CHANGED, SIGNAL_UPDATE


class SmartHeatEntity(Entity):
    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(self, manager, area_id: str) -> None:
        self.manager = manager
        self.area_id = area_id
        area = ar.async_get(manager.hass).async_get_area(area_id)
        self._area_name = area.name if area else area_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, area_id)},
            name=f"{NAME} {self._area_name}",
            manufacturer=NAME,
            model="Raumregelung",
            entry_type=DeviceEntryType.SERVICE,
            suggested_area=self._area_name,
        )

    @property
    def room(self):
        return self.manager.rooms.get(self.area_id)

    @property
    def available(self) -> bool:
        return self.room is not None and self.room.decision is not None

    async def async_added_to_hass(self) -> None:
        @callback
        def _update(area_id: str) -> None:
            if area_id == self.area_id:
                self.async_write_ha_state()

        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_UPDATE, _update))


async def setup_dynamic_platform(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities, factory: Callable, platform: str
) -> None:
    manager = hass.data[DOMAIN]["manager"]
    known: dict[str, list[Entity]] = {}

    @callback
    def _sync(_area_id=None) -> None:
        new = []
        for area_id in manager.store.rooms:
            if area_id not in known:
                known[area_id] = factory(manager, area_id)
                new.extend(known[area_id])
        if new:
            async_add_entities(new)
        reg = er.async_get(hass)
        for area_id in [a for a in known if a not in manager.store.rooms]:
            for ent in known.pop(area_id):
                if ent.entity_id and reg.async_get(ent.entity_id):
                    reg.async_remove(ent.entity_id)

    _sync()
    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_ROOMS_CHANGED, _sync))
