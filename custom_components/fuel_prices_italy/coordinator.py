from __future__ import annotations

import logging
import time
from datetime import timedelta
from typing import Any

import aiohttp
from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api_client import CannotConnect, InvalidData, MimitApiClient
from .const import (
    DEFAULT_TOP_COUNT,
    DOMAIN,
    KEY_TOP_STATIONS,
    LOGOS_KEY,
    PRICES_TTL_SECONDS,
    STAT_AVG,
    STATIONS_TTL_SECONDS,
)
from .geo_utils import (
    aggregate_prices,
    filter_stations_by_radius,
    haversine,
    merge_prices_with_stations,
    top_cheapest_stations,
)
from .history import PriceHistoryStore

_LOGGER = logging.getLogger(__name__)

# Moving less than this does not change which stations are near: no refresh.
FOLLOW_KM = 1.0

type CoordinatorData = dict[tuple[str, bool], dict[str, Any] | None]


class FuelPricesCoordinator(DataUpdateCoordinator[CoordinatorData]):
    """Manages dual-TTL caching for MIMIT prices and stations CSVs."""

    def __init__(
        self,
        hass: HomeAssistant,
        session: aiohttp.ClientSession,
        latitude: float,
        longitude: float,
        radius_km: float,
        fuel_types: list[str],
        show_servito: bool,
        update_interval_hours: int,
        history: PriceHistoryStore,
        track_entity: str | None = None,
        top_count: int = DEFAULT_TOP_COUNT,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(hours=update_interval_hours),
        )
        self._client = MimitApiClient(session)
        self.latitude = latitude
        self.longitude = longitude
        self._track_entity = track_entity
        self.top_count = top_count
        self.radius_km = radius_km
        self._fuel_types = fuel_types
        self._show_servito = show_servito
        self._history = history

        self._prices_cache: list[dict[str, Any]] | None = None
        self._prices_cached_at: float = 0.0
        self._stations_cache: list[dict[str, Any]] | None = None
        self._stations_cached_at: float = 0.0

    @callback
    def async_follow(self) -> CALLBACK_TYPE:
        """Refresh as soon as the tracked entity moves FOLLOW_KM away from the centre.

        Prices and stations are cached, so a refresh after a move only re-filters.
        """

        @callback
        def moved(event: Event[EventStateChangedData]) -> None:
            new = event.data["new_state"]
            lat = new.attributes.get("latitude") if new else None
            lon = new.attributes.get("longitude") if new else None
            if (
                isinstance(lat, (int, float))
                and isinstance(lon, (int, float))
                and haversine(self.latitude, self.longitude, lat, lon) >= FOLLOW_KM
            ):
                self.hass.async_create_task(self.async_request_refresh())

        return async_track_state_change_event(self.hass, [self._track_entity], moved)

    async def _async_update_data(self) -> CoordinatorData:
        now = time.monotonic()

        try:
            if (
                self._stations_cache is None
                or (now - self._stations_cached_at) > STATIONS_TTL_SECONDS
            ):
                self._stations_cache = await self._client.fetch_stations()
                self._stations_cached_at = now
                _LOGGER.debug(
                    "Stations cache refreshed (%d stations)", len(self._stations_cache)
                )

            if (
                self._prices_cache is None
                or (now - self._prices_cached_at) > PRICES_TTL_SECONDS
            ):
                self._prices_cache = await self._client.fetch_prices()
                self._prices_cached_at = now
                _LOGGER.debug(
                    "Prices cache refreshed (%d records)", len(self._prices_cache)
                )

        except (CannotConnect, InvalidData) as err:
            if self._prices_cache is not None and self._stations_cache is not None:
                _LOGGER.warning(
                    "MIMIT update failed, serving stale cache: %s", err
                )
            else:
                raise UpdateFailed(f"MIMIT data unavailable: {err}") from err

        # Follow the tracked person; without a GPS fix keep the last centre.
        if self._track_entity and (state := self.hass.states.get(self._track_entity)):
            lat = state.attributes.get("latitude")
            lon = state.attributes.get("longitude")
            if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
                self.latitude, self.longitude = lat, lon

        merged = merge_prices_with_stations(self._prices_cache, self._stations_cache)
        nearby = filter_stations_by_radius(
            merged, self.latitude, self.longitude, self.radius_km
        )

        # Prune before recording: only today's sample is added below, and it is
        # never stale, so the derived stats always see exactly the retention window.
        self._history.prune()

        modes = [True, False] if self._show_servito else [True]
        result: CoordinatorData = {}
        for fuel_type in self._fuel_types:
            for is_self in modes:
                aggregate = aggregate_prices(nearby, fuel_type, is_self)
                if aggregate is None:
                    result[(fuel_type, is_self)] = None
                    continue

                self._history.record(fuel_type, is_self, aggregate)
                result[(fuel_type, is_self)] = {
                    **aggregate,
                    KEY_TOP_STATIONS: top_cheapest_stations(
                        nearby, fuel_type, is_self, self.top_count
                    ),
                    **self._history.stats(fuel_type, is_self, aggregate[STAT_AVG]),
                }

        await self._history.async_save()
        brands = {
            s["brand"]
            for slot in result.values()
            if slot
            for s in slot[KEY_TOP_STATIONS]
            if s.get("brand")
        }
        if brands and (store := self.hass.data.get(LOGOS_KEY)):
            self.hass.async_create_background_task(
                self._async_fetch_logos(store, brands), "fuel_prices_italy logos"
            )
        return result

    async def _async_fetch_logos(self, store: Any, brands: set[str]) -> None:
        """Download missing brand logos; redraw the sensors when some arrived."""
        if await store.async_ensure(brands):
            self.async_update_listeners()
