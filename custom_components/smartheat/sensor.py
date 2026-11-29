"""SmartHeat sensors – per room and for the whole house.

Every numeric sensor has a state_class, so Home Assistant keeps long-term
statistics; the panel's charts read them from the recorder.
"""
from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, UnitOfTemperature, UnitOfTime
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .const import DOMAIN, NAME, SIGNAL_HOUSE
from .engine import REASONS
from .entity import SmartHeatEntity, setup_dynamic_platform


async def async_setup_entry(hass, entry, async_add_entities):
    manager = hass.data[DOMAIN]["manager"]
    async_add_entities([
        HouseHeatingMinutes(manager), HouseOutdoorTemp(manager),
        OilLevel(manager), OilConsumption(manager), OilReach(manager), PvHeatEnergy(manager),
        StorageEnergy(manager),
    ])
    await setup_dynamic_platform(
        hass, entry, async_add_entities,
        lambda m, a: [
            StatusSensor(m, a), TargetSensor(m, a), RoomTemperature(m, a), RoomHumidity(m, a),
            MouldSensor(m, a), HeatingMinutes(m, a), WindowMinutes(m, a),
        ],
        "sensor",
    )


class _RoomSensor(SmartHeatEntity, SensorEntity):
    key = ""

    def __init__(self, manager, area_id):
        super().__init__(manager, area_id)
        self._attr_unique_id = f"smartheat_{area_id}_{self.key}"
        self._attr_translation_key = self.key
        self.entity_id = f"sensor.smartheat_{area_id}_{self.key}"

    @property
    def st(self) -> dict:
        return self.room.status() if self.room else {}


class StatusSensor(_RoomSensor):
    key = "status"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = REASONS
    _attr_icon = "mdi:radiator"

    @property
    def native_value(self):
        return self.room.decision.reason if self.room and self.room.decision else None


class TargetSensor(_RoomSensor):
    key = "target"
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    @property
    def native_value(self):
        d = self.room.decision if self.room else None
        if not d or not d.control:
            return None
        return d.temp if d.hvac != "off" else 0


class RoomTemperature(_RoomSensor):
    key = "temperature"
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    @property
    def native_value(self):
        return self.room.current_temperature if self.room else None


class RoomHumidity(_RoomSensor):
    key = "humidity"
    _attr_device_class = SensorDeviceClass.HUMIDITY
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = PERCENTAGE

    @property
    def native_value(self):
        return self.room.current_humidity if self.room else None

    @property
    def extra_state_attributes(self):
        st = self.st
        return {"absolute_humidity": st.get("absolute_humidity"), "ventilation": st.get("ventilation")}


class MouldSensor(_RoomSensor):
    key = "mould"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["low", "elevated", "high"]
    _attr_icon = "mdi:water-alert"

    @property
    def native_value(self):
        m = self.st.get("mould")
        return m["level"] if m else None

    @property
    def extra_state_attributes(self):
        return self.st.get("mould") or {}


class _Minutes(_RoomSensor):
    counter = ""
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES

    @property
    def native_value(self):
        return self.st.get("today", {}).get(self.counter) if self.room else None


class HeatingMinutes(_Minutes):
    key = "heating_minutes"
    counter = "heating"
    _attr_icon = "mdi:fire"


class WindowMinutes(_Minutes):
    key = "window_minutes"
    counter = "window"
    _attr_icon = "mdi:window-open-variant"


# ---------------------------------------------------------------- house level
class _HouseSensor(SensorEntity):
    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(self, manager, key: str):
        self.manager = manager
        self._attr_unique_id = f"smartheat_house_{key}"
        self._attr_translation_key = f"house_{key}"
        self.entity_id = f"sensor.smartheat_house_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, "house")}, name=f"{NAME} Haus", manufacturer=NAME,
            model="Haus", entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        @callback
        def _update() -> None:
            self.async_write_ha_state()
        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL_HOUSE, _update))


class HouseHeatingMinutes(_HouseSensor):
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_icon = "mdi:home-thermometer"

    def __init__(self, manager):
        super().__init__(manager, "heating_minutes")

    @property
    def native_value(self):
        return self.manager.house_status()["heating_minutes_today"]


class HouseOutdoorTemp(_HouseSensor):
    """Outdoor temperature as used by SmartHeat (for the statistics charts)."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(self, manager):
        super().__init__(manager, "outdoor_temperature")

    @property
    def available(self) -> bool:
        return self.manager.outdoor_temp is not None

    @property
    def native_value(self):
        return self.manager.outdoor_temp



class OilLevel(_HouseSensor):
    _attr_device_class = SensorDeviceClass.VOLUME_STORAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "L"
    _attr_icon = "mdi:oil-level"

    def __init__(self, manager):
        super().__init__(manager, "oil_level")

    @property
    def available(self) -> bool:
        return bool(self.manager.store.settings.get("oil_entities"))

    @property
    def native_value(self):
        return self.manager.energy.status()["level"]


class OilConsumption(_HouseSensor):
    """Cumulative oil use – usable in the HA energy dashboard (as gas/oil source in L)."""

    _attr_device_class = SensorDeviceClass.VOLUME
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = "L"
    _attr_icon = "mdi:oil"

    def __init__(self, manager):
        super().__init__(manager, "oil_consumption")

    @property
    def available(self) -> bool:
        return bool(self.manager.store.settings.get("oil_entities"))

    @property
    def native_value(self):
        return self.manager.energy.status()["oil_total"]


class OilReach(_HouseSensor):
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = "d"
    _attr_icon = "mdi:calendar-clock"

    def __init__(self, manager):
        super().__init__(manager, "oil_reach")

    @property
    def available(self) -> bool:
        return bool(self.manager.store.settings.get("oil_entities"))

    @property
    def native_value(self):
        return self.manager.energy.status()["reach_days"]


class PvHeatEnergy(_HouseSensor):
    """Solar energy used for heating (heating rod + air conditioners)."""

    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = "kWh"
    _attr_icon = "mdi:solar-power"

    def __init__(self, manager):
        super().__init__(manager, "pv_heat_energy")

    @property
    def native_value(self):
        return self.manager.energy.status()["pv_kwh_total"]



class StorageEnergy(_HouseSensor):
    """Usable heat in the hot water / buffer tank."""

    _attr_device_class = SensorDeviceClass.ENERGY_STORAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "kWh"
    _attr_icon = "mdi:water-boiler"

    def __init__(self, manager):
        super().__init__(manager, "storage_energy")

    @property
    def available(self) -> bool:
        return self.manager.storage.configured

    @property
    def native_value(self):
        return self.manager.storage.status()["kwh"]

    @property
    def extra_state_attributes(self):
        st = self.manager.storage.status()
        return {k: st[k] for k in ("top", "bottom", "mean", "charging", "last_hot", "legionella_due")}
