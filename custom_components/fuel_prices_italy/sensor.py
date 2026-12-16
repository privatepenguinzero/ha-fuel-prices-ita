from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONF_FUEL_TYPES,
    CONF_SHOW_SERVITO,
    DEFAULT_SHOW_SERVITO,
    DOMAIN,
    FUEL_DIESEL,
    FUEL_GASOLINE,
    FUEL_UNITS,
    KEY_AVG_7D,
    KEY_DAYS_COLLECTED,
    KEY_HISTORY,
    KEY_MAX_7D,
    KEY_MIN_7D,
    KEY_TOP_STATIONS,
    KEY_TREND_7D,
    LOGOS_KEY,
    STAT_AVG,
    STAT_MAX,
    STAT_MIN,
)
from .coordinator import FuelPricesCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up sensors from a config entry."""
    coordinator: FuelPricesCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    fuel_types: list[str] = entry.data[CONF_FUEL_TYPES]
    show_servito: bool = entry.options.get(CONF_SHOW_SERVITO, DEFAULT_SHOW_SERVITO)

    modes: list[tuple[bool, str]] = [(True, "self")]
    if show_servito:
        modes.append((False, "servito"))

    entities: list[SensorEntity] = []
    for fuel_type in fuel_types:
        for is_self, mode_name in modes:
            args = (coordinator, entry.entry_id, fuel_type, is_self, mode_name)
            entities += [
                FuelPriceSensor(*args, stat) for stat in (STAT_MIN, STAT_AVG, STAT_MAX)
            ]
            entities.append(FuelTopStationsSensor(*args))
            entities.append(FuelHistoryAverageSensor(*args))
            entities.append(FuelHistoryTrendSensor(*args))

    async_add_entities(entities)


class FuelSensorBase(CoordinatorEntity[FuelPricesCoordinator], SensorEntity):
    """Shared plumbing for every entity bound to one fuel type + service mode."""

    _attr_has_entity_name = True
    _key: str

    def __init__(
        self,
        coordinator: FuelPricesCoordinator,
        entry_id: str,
        fuel_type: str,
        is_self: bool,
        mode_name: str,
    ) -> None:
        super().__init__(coordinator)
        self._fuel_type = fuel_type
        self._is_self = is_self

        self._attr_unique_id = f"{entry_id}_{fuel_type}_{mode_name}_{self._key}"
        self._attr_translation_key = f"{fuel_type}_{mode_name}_{self._key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)},
            name="Fuel Prices Italy",
            manufacturer="MIMIT Open Data",
            entry_type="service",
        )
        # Only gasoline and diesel self-service are enabled by default; the rest
        # would add dozens of entities most users never look at.
        self._attr_entity_registry_enabled_default = (
            fuel_type in (FUEL_GASOLINE, FUEL_DIESEL) and is_self
        )

    @property
    def _slot(self) -> dict[str, Any] | None:
        """Return the coordinator payload for this fuel type + mode, if any."""
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.get((self._fuel_type, self._is_self))


class FuelPriceSensor(FuelSensorBase):
    """Price sensor for one fuel type / service mode / statistic combination."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:gas-station"

    def __init__(
        self,
        coordinator: FuelPricesCoordinator,
        entry_id: str,
        fuel_type: str,
        is_self: bool,
        mode_name: str,
        stat: str,
    ) -> None:
        self._key = stat
        super().__init__(coordinator, entry_id, fuel_type, is_self, mode_name)
        self._stat = stat
        self._attr_native_unit_of_measurement = FUEL_UNITS.get(fuel_type, "EUR/L")
        self._attr_entity_registry_enabled_default = (
            self._attr_entity_registry_enabled_default and stat in (STAT_MIN, STAT_AVG)
        )

    @property
    def native_value(self) -> float | None:
        slot = self._slot
        return None if slot is None else slot.get(self._stat)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        slot = self._slot
        if slot is None:
            return {}
        return {
            "stations_count": slot.get("stations_count"),
            "cheapest_station": slot.get("cheapest_station"),
            "cheapest_station_address": slot.get("cheapest_station_address"),
            "cheapest_station_distance_km": slot.get("cheapest_station_distance_km"),
            "last_updated": slot.get("last_updated"),
            "radius_km": self.coordinator.radius_km,
        }


class FuelTopStationsSensor(FuelSensorBase):
    """Ranking of the cheapest stations in range for one fuel type / service mode."""

    _attr_icon = "mdi:format-list-numbered"
    _key = "top"
    # The list changes at every refresh and would bloat the recorder database.
    _unrecorded_attributes = frozenset({"stations"})

    def __init__(
        self,
        coordinator: FuelPricesCoordinator,
        entry_id: str,
        fuel_type: str,
        is_self: bool,
        mode_name: str,
    ) -> None:
        super().__init__(coordinator, entry_id, fuel_type, is_self, mode_name)
        self._attr_native_unit_of_measurement = FUEL_UNITS.get(fuel_type, "EUR/L")
        self._attr_translation_placeholders = {"count": str(coordinator.top_count)}

    # No state_class: the value duplicates the min sensor, and recording it as a
    # second long-term statistics series would double-count the same measurement.

    @property
    def native_value(self) -> float | None:
        slot = self._slot
        return None if slot is None else slot.get(STAT_MIN)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        slot = self._slot
        if slot is None:
            return {}
        logos = self.coordinator.hass.data.get(LOGOS_KEY)
        return {
            "stations": [
                {**s, "logo": logos.url(s.get("brand")) if logos else None}
                for s in slot.get(KEY_TOP_STATIONS, [])
            ],
            "last_updated": slot.get("last_updated"),
            "radius_km": self.coordinator.radius_km,
        }


class FuelHistoryAverageSensor(FuelSensorBase):
    """Mean of the daily area averages over the retained history window."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:chart-line"
    _key = "avg_7d"

    def __init__(
        self,
        coordinator: FuelPricesCoordinator,
        entry_id: str,
        fuel_type: str,
        is_self: bool,
        mode_name: str,
    ) -> None:
        super().__init__(coordinator, entry_id, fuel_type, is_self, mode_name)
        self._attr_native_unit_of_measurement = FUEL_UNITS.get(fuel_type, "EUR/L")

    @property
    def native_value(self) -> float | None:
        slot = self._slot
        return None if slot is None else slot.get(KEY_AVG_7D)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        slot = self._slot
        if slot is None:
            return {}
        return {
            KEY_MIN_7D: slot.get(KEY_MIN_7D),
            KEY_MAX_7D: slot.get(KEY_MAX_7D),
            KEY_DAYS_COLLECTED: slot.get(KEY_DAYS_COLLECTED),
            KEY_HISTORY: slot.get(KEY_HISTORY, []),
        }


class FuelHistoryTrendSensor(FuelSensorBase):
    """Today's area average against the history window, in percent.

    Negative means today is cheaper than the recent norm — the signal a
    "should I refuel today" automation triggers on.
    """

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_icon = "mdi:trending-down"
    _key = "trend_7d"

    @property
    def native_value(self) -> float | None:
        slot = self._slot
        return None if slot is None else slot.get(KEY_TREND_7D)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        slot = self._slot
        if slot is None:
            return {}
        return {
            "today_avg": slot.get(STAT_AVG),
            KEY_AVG_7D: slot.get(KEY_AVG_7D),
            KEY_DAYS_COLLECTED: slot.get(KEY_DAYS_COLLECTED),
        }
