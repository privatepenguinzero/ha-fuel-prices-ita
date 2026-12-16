from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    CONF_FUEL_TYPES,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_RADIUS_KM,
    CONF_SHOW_SERVITO,
    CONF_TRACK_ENTITY,
    CONF_TOP_COUNT,
    CONF_UPDATE_INTERVAL_HOURS,
    DEFAULT_SHOW_SERVITO,
    DEFAULT_TOP_COUNT,
    DEFAULT_UPDATE_INTERVAL_HOURS,
    DOMAIN,
    PLATFORMS,
)
from .coordinator import FuelPricesCoordinator
from .history import PriceHistoryStore


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Fuel Prices Italy from a config entry."""
    hass.data.setdefault(DOMAIN, {})

    history = PriceHistoryStore(hass, entry.entry_id)
    await history.async_load()

    coordinator = FuelPricesCoordinator(
        hass=hass,
        session=async_get_clientsession(hass),
        latitude=entry.data[CONF_LATITUDE],
        longitude=entry.data[CONF_LONGITUDE],
        radius_km=entry.data[CONF_RADIUS_KM],
        fuel_types=entry.data[CONF_FUEL_TYPES],
        show_servito=entry.options.get(CONF_SHOW_SERVITO, DEFAULT_SHOW_SERVITO),
        update_interval_hours=entry.options.get(
            CONF_UPDATE_INTERVAL_HOURS, DEFAULT_UPDATE_INTERVAL_HOURS
        ),
        history=history,
        track_entity=entry.options.get(CONF_TRACK_ENTITY),
        top_count=entry.options.get(CONF_TOP_COUNT, DEFAULT_TOP_COUNT),
    )

    await coordinator.async_config_entry_first_refresh()
    hass.data[DOMAIN][entry.entry_id] = {"coordinator": coordinator, "loaded": _reload_key(entry)}
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload_on_options_update))
    return True


async def _async_reload_on_options_update(
    hass: HomeAssistant, entry: ConfigEntry
) -> None:
    """Reload the config entry when options change."""
    # A radius-only change (the slider entity) just re-filters the cached data.
    stored = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    if stored and stored["loaded"] == _reload_key(entry):
        coordinator: FuelPricesCoordinator = stored["coordinator"]
        if coordinator.radius_km != entry.data[CONF_RADIUS_KM]:
            coordinator.radius_km = entry.data[CONF_RADIUS_KM]
            await coordinator.async_refresh()
        return
    await hass.config_entries.async_reload(entry.entry_id)


def _reload_key(entry: ConfigEntry) -> tuple:
    """Everything that needs a reload when it changes: options and data except the radius."""
    data = {k: v for k, v in entry.data.items() if k != CONF_RADIUS_KM}
    return (repr(sorted(data.items())), repr(sorted(entry.options.items())))


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Delete the entry's accumulated price history when it is removed."""
    await PriceHistoryStore(hass, entry.entry_id).async_remove()
