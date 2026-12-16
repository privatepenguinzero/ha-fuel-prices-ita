from __future__ import annotations

import logging
import math

import pytest

from custom_components.fuel_prices_italy.geo_utils import (
    aggregate_prices,
    filter_stations_by_radius,
    haversine,
    merge_prices_with_stations,
    top_cheapest_stations,
)


def _record(station_id, fuel, price, is_self=True, distance=1.0):
    """Build a merged price+station record like the coordinator feeds the helpers."""
    return {
        "id": station_id,
        "fuel": fuel,
        "price": price,
        "is_self": is_self,
        "dt_comu": "22/05/2026 08:00:00",
        "manager": f"Manager {station_id}",
        "brand": f"Brand {station_id}",
        "address": f"Via {station_id}",
        "city": "Roma",
        "province": "RM",
        "lat": 41.9,
        "lon": 12.48,
        "distance_km": distance,
    }


def test_haversine_same_point():
    assert haversine(41.9, 12.48, 41.9, 12.48) == pytest.approx(0.0, abs=1e-9)


def test_haversine_rome_milan():
    dist = haversine(41.9, 12.48, 45.46, 9.19)
    assert 470 < dist < 490


def test_haversine_symmetry():
    a = haversine(41.9, 12.48, 45.46, 9.19)
    b = haversine(45.46, 9.19, 41.9, 12.48)
    assert a == pytest.approx(b)


def test_filter_stations_by_radius_includes_nearby(sample_stations):
    # Both stations are within 10 km of the same Rome area
    result = filter_stations_by_radius(sample_stations, 41.90, 12.48, radius_km=10)
    assert len(result) == 2


def test_filter_stations_by_radius_excludes_distant(sample_stations):
    # Use Milan as centre — both fixture stations are in Rome (~480 km away)
    result = filter_stations_by_radius(sample_stations, 45.46, 9.19, radius_km=10)
    assert len(result) == 0


def test_filter_stations_sorted_by_distance(sample_stations):
    result = filter_stations_by_radius(sample_stations, 41.90, 12.48, radius_km=10)
    distances = [s["distance_km"] for s in result]
    assert distances == sorted(distances)


def test_filter_stations_rejects_zero_coords():
    bad_stations = [
        {"id": 1, "manager": "X", "brand": "X", "address": "", "city": "", "province": "",
         "lat": 0.0, "lon": 0.0},
    ]
    result = filter_stations_by_radius(bad_stations, 41.9, 12.48, radius_km=50)
    assert result == []


def test_filter_stations_rejects_out_of_italy():
    out = [
        {"id": 2, "manager": "X", "brand": "X", "address": "", "city": "", "province": "",
         "lat": 51.5, "lon": 0.12},
    ]
    result = filter_stations_by_radius(out, 41.9, 12.48, radius_km=50000)
    assert result == []


def test_filter_stations_logs_one_summary_not_one_line_per_station(caplog):
    """Real MIMIT data has hundreds of bad rows; per-station WARNINGs flood the log."""
    bad = [
        {"id": i, "manager": "X", "brand": "X", "address": "", "city": "", "province": "",
         "lat": 0.0, "lon": 0.0}
        for i in range(50)
    ]
    with caplog.at_level(logging.WARNING):
        filter_stations_by_radius(bad, 41.9, 12.48, radius_km=50)

    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert "50" in warnings[0].getMessage()


def test_filter_stations_silent_when_all_coordinates_are_valid(caplog):
    with caplog.at_level(logging.WARNING):
        filter_stations_by_radius(
            [{"id": 1, "manager": "X", "brand": "X", "address": "", "city": "",
              "province": "", "lat": 41.9, "lon": 12.48}],
            41.9, 12.48, radius_km=50,
        )
    assert [r for r in caplog.records if r.levelno == logging.WARNING] == []


def test_merge_drops_unknown_stations(sample_prices, sample_stations):
    merged = merge_prices_with_stations(sample_prices, sample_stations)
    ids = {r["id"] for r in merged}
    assert 9999 not in ids


def test_merge_joins_on_id(sample_prices, sample_stations):
    merged = merge_prices_with_stations(sample_prices, sample_stations)
    for record in merged:
        assert "manager" in record
        assert "lat" in record


def test_aggregate_prices_basic(sample_prices, sample_stations):
    merged = merge_prices_with_stations(sample_prices, sample_stations)
    nearby = filter_stations_by_radius(merged, 41.90, 12.48, radius_km=10)
    result = aggregate_prices(nearby, "gasoline", is_self=True)
    assert result is not None
    assert result["min"] == pytest.approx(1.789)
    assert result["max"] == pytest.approx(1.809)
    assert result["avg"] == pytest.approx((1.789 + 1.809) / 2, rel=1e-3)
    assert result["stations_count"] == 2


def test_aggregate_prices_no_match(sample_prices, sample_stations):
    merged = merge_prices_with_stations(sample_prices, sample_stations)
    nearby = filter_stations_by_radius(merged, 41.90, 12.48, radius_km=10)
    result = aggregate_prices(nearby, "lpg", is_self=True)
    assert result is None


def test_top_cheapest_stations_sorted_by_price():
    merged = [
        _record(1, "Benzina", 1.899),
        _record(2, "Benzina", 1.749),
        _record(3, "Benzina", 1.829),
    ]
    top = top_cheapest_stations(merged, "gasoline", is_self=True, limit=5)
    assert [s["price"] for s in top] == [1.749, 1.829, 1.899]


def test_top_cheapest_stations_respects_limit():
    merged = [_record(i, "Benzina", 1.7 + i / 100) for i in range(10)]
    assert len(top_cheapest_stations(merged, "gasoline", is_self=True, limit=5)) == 5


def test_top_cheapest_stations_one_entry_per_station():
    """A station listing several gasoline variants must not fill the ranking."""
    merged = [
        _record(1, "Benzina", 1.899),
        _record(1, "Benzina 100 ottani", 1.999),
        _record(1, "Benzina speciale", 2.099),
        _record(2, "Benzina", 1.949),
    ]
    top = top_cheapest_stations(merged, "gasoline", is_self=True, limit=5)
    assert len(top) == 2
    # The station's cheapest matching product is the one that ranks it.
    assert top[0]["price"] == pytest.approx(1.899)


def test_top_cheapest_stations_filters_mode_and_fuel():
    merged = [
        _record(1, "Benzina", 1.799, is_self=True),
        _record(2, "Benzina", 1.699, is_self=False),
        _record(3, "Gasolio", 1.599, is_self=True),
    ]
    top = top_cheapest_stations(merged, "gasoline", is_self=True, limit=5)
    assert len(top) == 1
    assert top[0]["price"] == pytest.approx(1.799)


def test_top_cheapest_stations_carries_location_and_distance():
    top = top_cheapest_stations(
        [_record(1, "Benzina", 1.799, distance=3.4)], "gasoline", is_self=True, limit=5
    )
    assert top[0]["distance_km"] == pytest.approx(3.4)
    assert top[0]["latitude"] == pytest.approx(41.9)
    assert top[0]["longitude"] == pytest.approx(12.48)
    assert top[0]["address"] == "Via 1, Roma (RM)"


def test_top_cheapest_stations_empty_when_no_match():
    assert top_cheapest_stations([], "gasoline", is_self=True, limit=5) == []


def test_aggregate_prices_last_updated_is_most_recent_date():
    # dd/MM/yyyy: as plain text "21/11" sorts after "05/12", but December is newer
    older = _record("1", "Benzina", 1.80) | {"dt_comu": "21/11/2026 09:00:00"}
    newer = _record("2", "Benzina", 1.85) | {"dt_comu": "05/12/2026 07:30:00"}
    result = aggregate_prices([older, newer], "gasoline", is_self=True)
    assert result["last_updated"] == "05/12/2026 07:30:00"


def test_top_cheapest_stations_carries_id_and_price_date():
    top = top_cheapest_stations([_record(7, "Benzina", 1.799)], "gasoline", is_self=True, limit=5)
    assert top[0]["id"] == 7
    assert top[0]["updated"] == "22/05/2026 08:00:00"
