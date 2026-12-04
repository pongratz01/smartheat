"""One climate entity per SmartHeat room."""
from __future__ import annotations

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature

from .entity import SmartHeatEntity, setup_dynamic_platform

# Home Assistant 2026.11 renamed the temperature properties (native_ prefix); the old
# names log a warning and stop working in 2027.11. Older versions only know the old names.
NATIVE_API = hasattr(ClimateEntity, "native_current_temperature")


async def async_setup_entry(hass, entry, async_add_entities):
    await setup_dynamic_platform(
        hass, entry, async_add_entities, lambda m, a: [SmartHeatRoomClimate(m, a)], "climate"
    )


class SmartHeatRoomClimate(SmartHeatEntity, ClimateEntity):
    _attr_name = None
    _attr_hvac_modes = [HVACMode.AUTO, HVACMode.HEAT, HVACMode.OFF]
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.TURN_OFF
        | ClimateEntityFeature.TURN_ON
    )
    _attr_min_temp = 5
    _attr_max_temp = 30
    _attr_target_temperature_step = 0.5

    def __init__(self, manager, area_id):
        super().__init__(manager, area_id)
        self._attr_unique_id = f"smartheat_{area_id}_climate"
        self.entity_id = f"climate.smartheat_{area_id}"

    @property
    def _status(self) -> dict:
        return self.room.status() if self.room else {}

    def _current_temp(self):
        return self._status.get("current_temperature")

    def _target_temp(self):
        return self._status.get("target")

    @property
    def current_humidity(self):
        return self._status.get("current_humidity")

    @property
    def hvac_mode(self):
        st = self._status
        if not st.get("enabled") or st.get("mode") == "off":
            return HVACMode.OFF
        ov = st.get("override")
        if ov and not ov.get("until"):
            return HVACMode.HEAT
        return HVACMode.AUTO

    @property
    def hvac_action(self):
        st = self._status
        if st.get("hvac") == "off":
            return HVACAction.OFF
        return HVACAction.HEATING if st.get("heating") else HVACAction.IDLE

    @property
    def extra_state_attributes(self):
        st = self._status
        return {
            "reason": st.get("reason"),
            "until": st.get("until"),
            "next_temperature": st.get("next_temp"),
            "window_open": st.get("window_open"),
            "override": st.get("override"),
            "thermostats": [t["entity_id"] for t in st.get("thermostats", [])],
        }

    async def async_set_temperature(self, **kwargs):
        if (temp := kwargs.get(ATTR_TEMPERATURE)) is None:
            return
        permanent = self.hvac_mode == HVACMode.HEAT
        await self.room.async_set_override(float(temp), 0 if permanent else -1)

    async def async_set_hvac_mode(self, hvac_mode):
        room = self.room
        cfg = dict(room.cfg)
        if hvac_mode == HVACMode.OFF:
            cfg["mode"] = "off"
            await self.manager.async_save_room(self.area_id, cfg, push_schedule=False)
            return
        if cfg.get("mode") == "off":
            cfg["mode"] = "auto"
            room = await self.manager.async_save_room(self.area_id, cfg, push_schedule=False)
        if hvac_mode == HVACMode.HEAT:
            temp = room.status().get("target") or room.scheduled.temp
            await room.async_set_override(float(temp), 0)
        else:
            await room.async_clear_override()


if NATIVE_API:
    SmartHeatRoomClimate._attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    SmartHeatRoomClimate.native_current_temperature = property(SmartHeatRoomClimate._current_temp)
    SmartHeatRoomClimate.native_target_temperature = property(SmartHeatRoomClimate._target_temp)
else:  # Home Assistant before 2026.11
    SmartHeatRoomClimate._attr_temperature_unit = UnitOfTemperature.CELSIUS
    SmartHeatRoomClimate.current_temperature = property(SmartHeatRoomClimate._current_temp)
    SmartHeatRoomClimate.target_temperature = property(SmartHeatRoomClimate._target_temp)
