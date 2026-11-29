"""Persistent storage for SmartHeat configuration and runtime state."""
from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DEFAULT_SETTINGS, RUNTIME_KEY, STORAGE_KEY, STORAGE_VERSION


class SmartHeatStore:
    def __init__(self, hass: HomeAssistant) -> None:
        self._config = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self._runtime = Store(hass, STORAGE_VERSION, RUNTIME_KEY)
        self.settings: dict = dict(DEFAULT_SETTINGS)
        self.rooms: dict[str, dict] = {}
        self.runtime: dict = {"overrides": {}, "device_push": {}}

    async def async_load(self) -> None:
        data = await self._config.async_load() or {}
        self.settings = {**DEFAULT_SETTINGS, **data.get("settings", {})}
        self.rooms = data.get("rooms", {})
        self.runtime = {"overrides": {}, "device_push": {}, **(await self._runtime.async_load() or {})}

    def _config_data(self) -> dict:
        return {"settings": self.settings, "rooms": self.rooms}

    async def async_save(self) -> None:
        await self._config.async_save(self._config_data())

    def async_delay_save_runtime(self) -> None:
        self._runtime.async_delay_save(lambda: self.runtime, 5)

    def set_override(self, area_id: str, value: dict | None) -> None:
        overrides = self.runtime.setdefault("overrides", {})
        if value is None:
            overrides.pop(area_id, None)
        else:
            overrides[area_id] = value
        self.async_delay_save_runtime()
