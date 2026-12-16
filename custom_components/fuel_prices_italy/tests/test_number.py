from __future__ import annotations

from unittest.mock import AsyncMock, patch

from homeassistant.helpers import entity_registry as er

from custom_components.fuel_prices_italy.const import DOMAIN

CLIENT = "custom_components.fuel_prices_italy.coordinator.MimitApiClient"


async def _setup(hass, entry, sample_prices, sample_stations):
    entry.add_to_hass(hass)
    with (
        patch(f"{CLIENT}.fetch_prices", AsyncMock(return_value=sample_prices)),
        patch(f"{CLIENT}.fetch_stations", AsyncMock(return_value=sample_stations)),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    entity_id = er.async_get(hass).async_get_entity_id("number", DOMAIN, f"{entry.entry_id}_radius")
    assert entity_id is not None
    return entity_id


async def test_radius_number_shows_configured_radius(
    hass, mock_config_entry, sample_prices, sample_stations
):
    entity_id = await _setup(hass, mock_config_entry, sample_prices, sample_stations)
    assert float(hass.states.get(entity_id).state) == 10


async def test_radius_number_refilters_without_reload(
    hass, mock_config_entry, sample_prices, sample_stations
):
    entity_id = await _setup(hass, mock_config_entry, sample_prices, sample_stations)
    coordinator = hass.data[DOMAIN][mock_config_entry.entry_id]["coordinator"]
    with (
        patch.object(hass.config_entries, "async_reload", AsyncMock()) as reload,
        patch(f"{CLIENT}.fetch_prices", AsyncMock(return_value=sample_prices)),
        patch(f"{CLIENT}.fetch_stations", AsyncMock(return_value=sample_stations)),
    ):
        await hass.services.async_call(
            "number", "set_value", {"entity_id": entity_id, "value": 3}, blocking=True
        )
        await hass.async_block_till_done()
    assert coordinator.radius_km == 3
    assert mock_config_entry.data["radius_km"] == 3
    assert float(hass.states.get(entity_id).state) == 3
    reload.assert_not_called()


async def test_other_option_changes_still_reload(
    hass, mock_config_entry, sample_prices, sample_stations
):
    await _setup(hass, mock_config_entry, sample_prices, sample_stations)
    with patch.object(hass.config_entries, "async_reload", AsyncMock()) as reload:
        hass.config_entries.async_update_entry(
            mock_config_entry, options={**mock_config_entry.options, "show_servito": False}
        )
        await hass.async_block_till_done()
    reload.assert_called_once()
