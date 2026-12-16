from __future__ import annotations

import logging
import math
from typing import Any

from .const import (
    FUEL_TYPE_MAPPING,
    ITALY_LAT_MAX,
    ITALY_LAT_MIN,
    ITALY_LON_MAX,
    ITALY_LON_MIN,
    STAT_AVG,
    STAT_MAX,
    STAT_MIN,
)

_LOGGER = logging.getLogger(__name__)
_EARTH_RADIUS_KM = 6371.0


def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return the great-circle distance in km between two (lat, lon) points."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return 2 * _EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def _is_valid_italy_coord(lat: float, lon: float) -> bool:
    return (
        ITALY_LAT_MIN <= lat <= ITALY_LAT_MAX
        and ITALY_LON_MIN <= lon <= ITALY_LON_MAX
    )


def filter_stations_by_radius(
    stations: list[dict[str, Any]],
    center_lat: float,
    center_lon: float,
    radius_km: float,
) -> list[dict[str, Any]]:
    """Return stations within radius_km of center, sorted by distance ascending.

    Stations with missing, zero, or out-of-Italy-bbox coordinates are discarded.
    Each returned record gains a ``distance_km`` field.
    """
    result: list[dict[str, Any]] = []
    skipped = 0
    for station in stations:
        lat, lon = station["lat"], station["lon"]
        if not _is_valid_italy_coord(lat, lon):
            skipped += 1
            _LOGGER.debug(
                "Station %s has out-of-bounds coordinates (%.4f, %.4f), skipping",
                station["id"],
                lat,
                lon,
            )
            continue
        dist = haversine(center_lat, center_lon, lat, lon)
        if dist <= radius_km:
            result.append({**station, "distance_km": round(dist, 2)})

    if skipped:
        # This runs on every update, not just when the registry is refreshed, so the
        # per-station detail stays at DEBUG and only the tally is surfaced.
        _LOGGER.warning(
            "Skipped %d stations with coordinates outside the Italy bounding box",
            skipped,
        )

    result.sort(key=lambda s: s["distance_km"])
    return result


def merge_prices_with_stations(
    prices: list[dict[str, Any]],
    stations: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Join price records with station metadata on idImpianto.

    Prices for unknown or defunct stations are silently dropped.
    """
    station_map: dict[int, dict[str, Any]] = {s["id"]: s for s in stations}
    merged: list[dict[str, Any]] = []
    for price in prices:
        station = station_map.get(price["id"])
        if station is not None:
            merged.append({**price, **station})
    return merged


def top_cheapest_stations(
    merged: list[dict[str, Any]],
    fuel_type: str,
    is_self: bool,
    limit: int,
) -> list[dict[str, Any]]:
    """Return the ``limit`` cheapest stations for one fuel_type + mode, cheapest first.

    A station can publish several products that map to the same internal fuel type
    (e.g. "Benzina" and "Benzina 100 ottani"), so only its cheapest matching price
    is kept — otherwise a single station could fill the whole ranking.
    """
    cheapest_per_station: dict[int, dict[str, Any]] = {}
    for record in merged:
        if (
            FUEL_TYPE_MAPPING.get(record["fuel"].lower()) != fuel_type
            or record["is_self"] != is_self
        ):
            continue
        current = cheapest_per_station.get(record["id"])
        if current is None or record["price"] < current["price"]:
            cheapest_per_station[record["id"]] = record

    ranked = sorted(cheapest_per_station.values(), key=lambda r: r["price"])[:limit]
    return [
        {
            "id": record["id"],
            "name": _station_label(record),
            "brand": record["brand"],
            "address": f"{record['address']}, {record['city']} ({record['province']})",
            "price": record["price"],
            "updated": record["dt_comu"],
            "distance_km": record.get("distance_km"),
            "latitude": record["lat"],
            "longitude": record["lon"],
        }
        for record in ranked
    ]


def _station_label(record: dict[str, Any]) -> str:
    brand, manager = record["brand"], record["manager"]
    return f"{manager} ({brand})" if brand and brand != manager else manager


def aggregate_prices(
    merged: list[dict[str, Any]],
    fuel_type: str,
    is_self: bool,
) -> dict[str, Any] | None:
    """Compute min/max/mean price for one fuel_type + mode combination.

    Returns None when no matching records exist in the dataset.
    """
    matching = [
        r
        for r in merged
        if FUEL_TYPE_MAPPING.get(r["fuel"].lower()) == fuel_type
        and r["is_self"] == is_self
    ]
    if not matching:
        return None

    prices = [r["price"] for r in matching]
    cheapest = min(matching, key=lambda r: r["price"])

    return {
        STAT_MIN: min(prices),
        STAT_MAX: max(prices),
        STAT_AVG: round(sum(prices) / len(prices), 4),
        "stations_count": len(matching),
        "cheapest_station": _station_label(cheapest),
        "cheapest_station_address": (
            f"{cheapest['address']}, {cheapest['city']} ({cheapest['province']})"
        ),
        "cheapest_station_distance_km": cheapest.get("distance_km"),
        "last_updated": max((r["dt_comu"] for r in matching), key=_dt_comu_sort_key),
    }


def _dt_comu_sort_key(dt_comu: str) -> str:
    """Sort key for MIMIT's "dd/MM/yyyy HH:mm:ss" timestamps.

    Compared as plain text, "21/11/2026" sorts after "05/12/2026", so the most recent
    price looked weeks old. Reordering to yyyyMMdd makes text order match time order.
    """
    return dt_comu[6:10] + dt_comu[3:5] + dt_comu[0:2] + dt_comu[10:]
