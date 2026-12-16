from __future__ import annotations

import logging
from typing import Any

import aiohttp
import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)

from .api_client import CannotConnect, InvalidData, MimitApiClient
from .const import (
    CONF_FUEL_TYPES,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_RADIUS_KM,
    CONF_SHOW_SERVITO,
    CONF_TRACK_ENTITY,
    CONF_TOP_COUNT,
    CONF_UPDATE_INTERVAL_HOURS,
    DEFAULT_FUEL_TYPES,
    DEFAULT_RADIUS_KM,
    DEFAULT_SHOW_SERVITO,
    DEFAULT_TOP_COUNT,
    DEFAULT_UPDATE_INTERVAL_HOURS,
    DOMAIN,
    FUEL_DISPLAY_NAMES,
    MAX_TOP_COUNT,
    NOMINATIM_URL,
    NOMINATIM_USER_AGENT,
)

_LOGGER = logging.getLogger(__name__)

# Free-text address field used to override the search centre. Leaving it empty
# falls back to the HA home location (config flow) or keeps the current centre
# (options flow).
CONF_ADDRESS = "address"

# HA stores 0.0/0.0 when the user has never set a home location.
_UNSET_COORD_THRESHOLD = 0.001


def _home_location_is_set(hass: HomeAssistant) -> bool:
    return not (
        abs(hass.config.latitude) < _UNSET_COORD_THRESHOLD
        and abs(hass.config.longitude) < _UNSET_COORD_THRESHOLD
    )


async def _geocode_address(
    session: aiohttp.ClientSession, address: str
) -> tuple[float, float] | None:
    """Resolve a free-text address to (lat, lon) via Nominatim OSM."""
    try:
        async with session.get(
            NOMINATIM_URL,
            params={"q": address, "format": "json", "limit": "1", "countrycodes": "it"},
            headers={"User-Agent": NOMINATIM_USER_AGENT},
            timeout=aiohttp.ClientTimeout(total=10),
        ) as resp:
            resp.raise_for_status()
            results = await resp.json()
            if results:
                return float(results[0]["lat"]), float(results[0]["lon"])
    except Exception as err:
        _LOGGER.warning("Geocoding failed for '%s': %s", address, err)
    return None


def _fuel_selector() -> SelectSelector:
    return SelectSelector(
        SelectSelectorConfig(
            options=[
                {"value": k, "label": v} for k, v in FUEL_DISPLAY_NAMES.items()
            ],
            multiple=True,
            mode=SelectSelectorMode.LIST,
        )
    )


def _radius_selector() -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(
            min=1,
            max=50,
            mode=NumberSelectorMode.SLIDER,
            unit_of_measurement="km",
        )
    )


class FuelPricesConfigFlow(ConfigFlow, domain=DOMAIN):
    """Config flow for Fuel Prices Italy."""

    VERSION = 1

    def __init__(self) -> None:
        self._resolved_lat: float | None = None
        self._resolved_lon: float | None = None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Entry point. Redirects to location step when HA home is not configured."""
        if not _home_location_is_set(self.hass) and self._resolved_lat is None:
            return await self.async_step_location()

        errors: dict[str, str] = {}

        if user_input is not None:
            lat = self._resolved_lat or self.hass.config.latitude
            lon = self._resolved_lon or self.hass.config.longitude

            # Optional per-entry centre override. Empty → keep home / resolved coords.
            address = (user_input.get(CONF_ADDRESS) or "").strip()
            if address:
                session = async_get_clientsession(self.hass)
                coords = await _geocode_address(session, address)
                if coords is None:
                    errors[CONF_ADDRESS] = "geocode_failed"
                else:
                    lat, lon = coords

            if not errors:
                session = async_get_clientsession(self.hass)
                try:
                    await MimitApiClient(session).fetch_stations()
                except CannotConnect:
                    errors["base"] = "cannot_connect"
                except InvalidData:
                    errors["base"] = "invalid_data"
                else:
                    title = (
                        f"Prezzi carburante - {address}"
                        if address
                        else f"Prezzi carburante ({user_input[CONF_RADIUS_KM]} km)"
                    )
                    return self.async_create_entry(
                        title=title,
                        data={
                            CONF_LATITUDE: lat,
                            CONF_LONGITUDE: lon,
                            CONF_RADIUS_KM: user_input[CONF_RADIUS_KM],
                            CONF_FUEL_TYPES: user_input[CONF_FUEL_TYPES],
                        },
                        options={
                            CONF_UPDATE_INTERVAL_HOURS: DEFAULT_UPDATE_INTERVAL_HOURS,
                            CONF_SHOW_SERVITO: DEFAULT_SHOW_SERVITO,
                        },
                    )

        schema = vol.Schema(
            {
                vol.Required(CONF_RADIUS_KM, default=DEFAULT_RADIUS_KM): _radius_selector(),
                vol.Required(
                    CONF_FUEL_TYPES, default=DEFAULT_FUEL_TYPES
                ): _fuel_selector(),
                vol.Optional(CONF_ADDRESS): TextSelector(),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_location(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Shown when HA home location is not set. Resolves address via Nominatim."""
        errors: dict[str, str] = {}

        if user_input is not None:
            session = async_get_clientsession(self.hass)
            coords = await _geocode_address(session, user_input[CONF_ADDRESS])
            if coords is None:
                errors[CONF_ADDRESS] = "geocode_failed"
            else:
                self._resolved_lat, self._resolved_lon = coords
                return await self.async_step_user()

        schema = vol.Schema({vol.Required(CONF_ADDRESS): TextSelector()})
        return self.async_show_form(
            step_id="location", data_schema=schema, errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> FuelPricesOptionsFlow:
        return FuelPricesOptionsFlow()


class FuelPricesOptionsFlow(OptionsFlow):
    """Options flow — reconfigure centre, radius, fuel types, interval, servito."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        current_opts = self.config_entry.options
        current_data = self.config_entry.data

        if user_input is not None:
            # Centre stays put unless a new address resolves successfully.
            lat = current_data[CONF_LATITUDE]
            lon = current_data[CONF_LONGITUDE]
            address = (user_input.get(CONF_ADDRESS) or "").strip()
            if address:
                session = async_get_clientsession(self.hass)
                coords = await _geocode_address(session, address)
                if coords is None:
                    errors[CONF_ADDRESS] = "geocode_failed"
                else:
                    lat, lon = coords

            if not errors:
                # The coordinator reads centre/radius/fuel from entry.data, so
                # those must be written there — not only into the options dict.
                self.hass.config_entries.async_update_entry(
                    self.config_entry,
                    data={
                        **current_data,
                        CONF_LATITUDE: lat,
                        CONF_LONGITUDE: lon,
                        CONF_RADIUS_KM: user_input[CONF_RADIUS_KM],
                        CONF_FUEL_TYPES: user_input[CONF_FUEL_TYPES],
                    },
                )
                return self.async_create_entry(
                    data={
                        # update_interval_hours arrives as str from SelectSelector
                        CONF_UPDATE_INTERVAL_HOURS: int(
                            user_input[CONF_UPDATE_INTERVAL_HOURS]
                        ),
                        CONF_SHOW_SERVITO: user_input[CONF_SHOW_SERVITO],
                        **(
                            {CONF_TRACK_ENTITY: user_input[CONF_TRACK_ENTITY]}
                            if user_input.get(CONF_TRACK_ENTITY)
                            else {}
                        ),
                        CONF_TOP_COUNT: int(user_input[CONF_TOP_COUNT]),
                    }
                )

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_RADIUS_KM,
                    default=current_data.get(CONF_RADIUS_KM, DEFAULT_RADIUS_KM),
                ): _radius_selector(),
                vol.Required(
                    CONF_FUEL_TYPES,
                    default=current_data.get(CONF_FUEL_TYPES, DEFAULT_FUEL_TYPES),
                ): _fuel_selector(),
                vol.Optional(CONF_ADDRESS): TextSelector(),
                vol.Optional(
                    CONF_TRACK_ENTITY,
                    description={"suggested_value": current_opts.get(CONF_TRACK_ENTITY)},
                ): EntitySelector(EntitySelectorConfig(domain=["person", "device_tracker"])),
                vol.Required(
                    CONF_UPDATE_INTERVAL_HOURS,
                    default=str(
                        current_opts.get(
                            CONF_UPDATE_INTERVAL_HOURS, DEFAULT_UPDATE_INTERVAL_HOURS
                        )
                    ),
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=[
                            {"value": "1", "label": "1 ora"},
                            {"value": "3", "label": "3 ore"},
                            {"value": "6", "label": "6 ore"},
                            {"value": "12", "label": "12 ore"},
                        ],
                        mode=SelectSelectorMode.LIST,
                    )
                ),
                vol.Required(
                    CONF_SHOW_SERVITO,
                    default=current_opts.get(CONF_SHOW_SERVITO, DEFAULT_SHOW_SERVITO),
                ): bool,
                vol.Required(
                    CONF_TOP_COUNT,
                    default=current_opts.get(CONF_TOP_COUNT, DEFAULT_TOP_COUNT),
                ): NumberSelector(
                    NumberSelectorConfig(min=1, max=MAX_TOP_COUNT, mode=NumberSelectorMode.BOX)
                ),
            }
        )
        return self.async_show_form(
            step_id="init", data_schema=schema, errors=errors
        )
