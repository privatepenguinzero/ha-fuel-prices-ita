"""The search radius as a slider entity, so it can be changed from a dashboard."""
from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfLength
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_RADIUS_KM, DOMAIN
from .coordinator import FuelPricesCoordinator


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: FuelPricesCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    async_add_entities([FuelRadiusNumber(coordinator, entry)])


class FuelRadiusNumber(CoordinatorEntity[FuelPricesCoordinator], NumberEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "radius"
    _attr_icon = "mdi:map-marker-radius"
    _attr_mode = NumberMode.SLIDER
    _attr_native_min_value = 1
    _attr_native_max_value = 50  # same range as the options flow
    _attr_native_step = 1
    _attr_native_unit_of_measurement = UnitOfLength.KILOMETERS

    def __init__(self, coordinator: FuelPricesCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_radius"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    @property
    def native_value(self) -> float:
        return self.coordinator.radius_km

    async def async_set_native_value(self, value: float) -> None:
        value = int(value)
        self.coordinator.radius_km = value
        # radius lives in entry.data; the reload listener skips radius-only changes
        self.hass.config_entries.async_update_entry(
            self._entry, data={**self._entry.data, CONF_RADIUS_KM: value}
        )
        self.async_write_ha_state()
        # CSVs stay cached in the coordinator, so this only re-filters the stations
        await self.coordinator.async_refresh()
