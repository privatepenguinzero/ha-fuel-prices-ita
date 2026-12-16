from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from custom_components.fuel_prices_italy.sensor import (
    FuelHistoryAverageSensor,
    FuelHistoryTrendSensor,
    FuelPriceSensor,
    FuelTopStationsSensor,
)

TOP_STATIONS = [
    {"name": "ENI SPA (Agip Eni)", "brand": "Agip Eni", "address": "Via Roma 1, Roma (RM)",
     "price": 1.789, "distance_km": 0.5, "latitude": 41.9, "longitude": 12.48},
    {"name": "IP SPA", "brand": "IP", "address": "Via Milano 5, Roma (RM)",
     "price": 1.809, "distance_km": 2.7, "latitude": 41.92, "longitude": 12.50},
]


def _coordinator():
    coordinator = MagicMock()
    coordinator.radius_km = 5
    coordinator.data = {
        ("gasoline", True): {
            "min": 1.789,
            "avg": 1.799,
            "max": 1.809,
            "stations_count": 2,
            "cheapest_station": "ENI SPA (Agip Eni)",
            "cheapest_station_address": "Via Roma 1, Roma (RM)",
            "cheapest_station_distance_km": 0.5,
            "last_updated": "22/05/2026 08:00:00",
            "top_stations": TOP_STATIONS,
            "avg_7d": 1.812,
            "min_7d": 1.780,
            "max_7d": 1.830,
            "trend_7d": -0.72,
            "days_collected": 4,
            "history": [{"date": "2026-05-19", "min": 1.78, "avg": 1.82, "max": 1.83}],
        }
    }
    return coordinator


def _make_sensor(fuel_type="gasoline", is_self=True, stat="min", entry_id="test_entry"):
    return FuelPriceSensor(
        _coordinator(), entry_id, fuel_type, is_self,
        "self" if is_self else "servito", stat,
    )


def _make(cls, fuel_type="gasoline", is_self=True, entry_id="test_entry"):
    return cls(
        _coordinator(), entry_id, fuel_type, is_self,
        "self" if is_self else "servito",
    )


def test_sensor_native_value_present():
    sensor = _make_sensor(stat="min")
    assert sensor.native_value == pytest.approx(1.789)


def test_sensor_native_value_max():
    sensor = _make_sensor(stat="max")
    assert sensor.native_value == pytest.approx(1.809)


def test_sensor_native_value_none_when_no_data():
    sensor = _make_sensor(fuel_type="lpg", is_self=True, stat="min")
    assert sensor.native_value is None


def test_sensor_native_value_none_when_coordinator_data_none():
    sensor = _make_sensor()
    sensor.coordinator.data = None
    assert sensor.native_value is None


def test_sensor_extra_attributes_present():
    sensor = _make_sensor()
    attrs = sensor.extra_state_attributes
    assert attrs["stations_count"] == 2
    assert attrs["radius_km"] == 5
    assert "cheapest_station" in attrs


def test_sensor_extra_attributes_empty_when_no_data():
    sensor = _make_sensor(fuel_type="lpg")
    assert sensor.extra_state_attributes == {}


def test_sensor_enabled_default_gasoline_self_min():
    assert _make_sensor("gasoline", True, "min")._attr_entity_registry_enabled_default is True


def test_sensor_enabled_default_gasoline_self_avg():
    assert _make_sensor("gasoline", True, "avg")._attr_entity_registry_enabled_default is True


def test_sensor_disabled_default_gasoline_self_max():
    assert _make_sensor("gasoline", True, "max")._attr_entity_registry_enabled_default is False


def test_sensor_disabled_default_lpg():
    assert _make_sensor("lpg", True, "min")._attr_entity_registry_enabled_default is False


def test_sensor_unique_id_stable():
    s1 = _make_sensor("gasoline", True, "min", "abc")
    s2 = _make_sensor("gasoline", True, "min", "abc")
    assert s1.unique_id == s2.unique_id


def test_sensor_methane_unit():
    sensor = _make_sensor("methane", True, "min")
    assert sensor.native_unit_of_measurement == "EUR/kg"


def test_price_sensor_unique_id_unchanged_from_v0_2():
    """Users on 0.2.0 must not get duplicated entities after the upgrade."""
    assert _make_sensor("gasoline", True, "min", "abc").unique_id == "abc_gasoline_self_min"
    assert _make_sensor("diesel", False, "max", "abc").unique_id == "abc_diesel_servito_max"


# --- Cheapest stations ---


def test_top_sensor_state_is_the_cheapest_price():
    assert _make(FuelTopStationsSensor).native_value == pytest.approx(1.789)


def test_top_sensor_exposes_the_ranking():
    attrs = _make(FuelTopStationsSensor).extra_state_attributes
    assert [s["price"] for s in attrs["stations"]] == [1.789, 1.809]
    assert attrs["radius_km"] == 5


def test_top_sensor_has_no_state_class():
    """It mirrors the min sensor; recording it again would double-count statistics."""
    assert _make(FuelTopStationsSensor).state_class is None


def test_top_sensor_empty_without_data():
    sensor = _make(FuelTopStationsSensor, fuel_type="lpg")
    assert sensor.native_value is None
    assert sensor.extra_state_attributes == {}


def test_top_sensor_unique_id():
    assert _make(FuelTopStationsSensor, entry_id="abc").unique_id == "abc_gasoline_self_top"


# --- 7-day history ---


def test_history_average_value_and_attributes():
    sensor = _make(FuelHistoryAverageSensor)
    assert sensor.native_value == pytest.approx(1.812)

    attrs = sensor.extra_state_attributes
    assert attrs["min_7d"] == pytest.approx(1.780)
    assert attrs["max_7d"] == pytest.approx(1.830)
    assert attrs["days_collected"] == 4
    assert len(attrs["history"]) == 1


def test_history_average_uses_fuel_unit():
    assert _make(FuelHistoryAverageSensor, "methane").native_unit_of_measurement == "EUR/kg"


def test_trend_sensor_value_and_unit():
    sensor = _make(FuelHistoryTrendSensor)
    assert sensor.native_value == pytest.approx(-0.72)
    assert sensor.native_unit_of_measurement == "%"


def test_trend_sensor_attributes_show_both_sides_of_the_comparison():
    attrs = _make(FuelHistoryTrendSensor).extra_state_attributes
    assert attrs["today_avg"] == pytest.approx(1.799)
    assert attrs["avg_7d"] == pytest.approx(1.812)


def test_history_sensors_none_without_data():
    assert _make(FuelHistoryAverageSensor, "lpg").native_value is None
    assert _make(FuelHistoryTrendSensor, "lpg").native_value is None


def test_history_sensor_unique_ids_do_not_collide():
    ids = {
        _make(cls, entry_id="abc").unique_id
        for cls in (FuelTopStationsSensor, FuelHistoryAverageSensor, FuelHistoryTrendSensor)
    }
    ids.add(_make_sensor("gasoline", True, "min", "abc").unique_id)
    assert len(ids) == 4


def test_new_sensors_enabled_by_default_only_for_gasoline_diesel_self():
    assert _make(FuelTopStationsSensor, "gasoline", True)._attr_entity_registry_enabled_default
    assert _make(FuelHistoryTrendSensor, "diesel", True)._attr_entity_registry_enabled_default
    assert not _make(FuelHistoryTrendSensor, "gasoline", False)._attr_entity_registry_enabled_default
    assert not _make(FuelTopStationsSensor, "lpg", True)._attr_entity_registry_enabled_default


def test_top_stations_list_not_recorded():
    from custom_components.fuel_prices_italy.sensor import FuelTopStationsSensor

    assert "stations" in FuelTopStationsSensor._unrecorded_attributes


def test_top_sensor_name_shows_configured_count():
    coordinator = _coordinator()
    coordinator.top_count = 12
    sensor = FuelTopStationsSensor(coordinator, "test_entry", "gasoline", True, "self")
    assert sensor._attr_translation_placeholders == {"count": "12"}


def test_top_sensor_adds_logo_urls():
    from custom_components.fuel_prices_italy.const import LOGOS_KEY

    coordinator = _coordinator()
    store = MagicMock()
    store.url = lambda brand: f"/fuel_prices_italy/logos/{brand.lower()}.png" if brand else None
    coordinator.hass.data = {LOGOS_KEY: store}
    sensor = FuelTopStationsSensor(coordinator, "test_entry", "gasoline", True, "self")
    stations = sensor.extra_state_attributes["stations"]
    assert all(s["logo"] == f"/fuel_prices_italy/logos/{s['brand'].lower()}.png" for s in stations)


def test_top_sensor_without_logo_store():
    coordinator = _coordinator()
    coordinator.hass.data = {}
    sensor = FuelTopStationsSensor(coordinator, "test_entry", "gasoline", True, "self")
    assert all(s["logo"] is None for s in sensor.extra_state_attributes["stations"])
