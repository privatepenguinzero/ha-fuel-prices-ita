from __future__ import annotations

import time
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.fuel_prices_italy.api_client import CannotConnect
from custom_components.fuel_prices_italy.const import PRICES_TTL_SECONDS
from custom_components.fuel_prices_italy.coordinator import FuelPricesCoordinator


@pytest.fixture
def coordinator(hass, history_store):
    return FuelPricesCoordinator(
        hass=hass,
        session=MagicMock(),
        latitude=41.9,
        longitude=12.48,
        radius_km=10,
        fuel_types=["gasoline", "diesel"],
        show_servito=True,
        update_interval_hours=6,
        history=history_store,
    )


async def test_coordinator_first_refresh_success(coordinator, sample_prices, sample_stations):
    with (
        patch.object(coordinator._client, "fetch_prices", AsyncMock(return_value=sample_prices)),
        patch.object(coordinator._client, "fetch_stations", AsyncMock(return_value=sample_stations)),
    ):
        await coordinator.async_refresh()

    assert coordinator.data is not None
    assert ("gasoline", True) in coordinator.data


async def test_coordinator_raises_update_failed_on_first_error(coordinator):
    with (
        patch.object(coordinator._client, "fetch_prices", AsyncMock(side_effect=CannotConnect("err"))),
        patch.object(coordinator._client, "fetch_stations", AsyncMock(side_effect=CannotConnect("err"))),
        pytest.raises(UpdateFailed),
    ):
        await coordinator._async_update_data()


async def test_coordinator_uses_stale_cache_on_subsequent_error(
    coordinator, sample_prices, sample_stations
):
    coordinator._prices_cache = sample_prices
    coordinator._stations_cache = sample_stations
    # The coordinator compares these with time.monotonic(), so set them relative to
    # it: stations still fresh, prices just expired, whatever the machine's uptime.
    now = time.monotonic()
    coordinator._stations_cached_at = now
    coordinator._prices_cached_at = now - PRICES_TTL_SECONDS - 1

    failing = AsyncMock(side_effect=CannotConnect("net"))
    with patch.object(coordinator._client, "fetch_prices", failing):
        result = await coordinator._async_update_data()

    failing.assert_awaited_once()
    assert result is not None


async def test_coordinator_no_servito_mode(hass, history_store, sample_prices, sample_stations):
    coord = FuelPricesCoordinator(
        hass=hass,
        session=MagicMock(),
        latitude=41.9,
        longitude=12.48,
        radius_km=10,
        fuel_types=["gasoline"],
        show_servito=False,
        update_interval_hours=6,
        history=history_store,
    )
    with (
        patch.object(coord._client, "fetch_prices", AsyncMock(return_value=sample_prices)),
        patch.object(coord._client, "fetch_stations", AsyncMock(return_value=sample_stations)),
    ):
        result = await coord._async_update_data()

    assert ("gasoline", False) not in result
    assert ("gasoline", True) in result


async def test_coordinator_includes_top_stations(coordinator, sample_prices, sample_stations):
    with (
        patch.object(coordinator._client, "fetch_prices", AsyncMock(return_value=sample_prices)),
        patch.object(coordinator._client, "fetch_stations", AsyncMock(return_value=sample_stations)),
    ):
        result = await coordinator._async_update_data()

    top = result[("gasoline", True)]["top_stations"]
    assert [s["price"] for s in top] == [1.789, 1.809]


async def test_coordinator_records_history_on_each_update(
    coordinator, history_store, sample_prices, sample_stations
):
    with (
        patch.object(coordinator._client, "fetch_prices", AsyncMock(return_value=sample_prices)),
        patch.object(coordinator._client, "fetch_stations", AsyncMock(return_value=sample_stations)),
    ):
        result = await coordinator._async_update_data()

    slot = result[("gasoline", True)]
    # First run: one sample, so the derived values are not meaningful yet.
    assert slot["days_collected"] == 1
    assert slot["avg_7d"] is None
    assert history_store.stats("gasoline", True, slot["avg"])["days_collected"] == 1


async def test_coordinator_leaves_slot_none_when_fuel_absent(
    hass, history_store, sample_prices, sample_stations
):
    coord = FuelPricesCoordinator(
        hass=hass,
        session=MagicMock(),
        latitude=41.9,
        longitude=12.48,
        radius_km=10,
        fuel_types=["lpg"],
        show_servito=False,
        update_interval_hours=6,
        history=history_store,
    )
    with (
        patch.object(coord._client, "fetch_prices", AsyncMock(return_value=sample_prices)),
        patch.object(coord._client, "fetch_stations", AsyncMock(return_value=sample_stations)),
    ):
        result = await coord._async_update_data()

    assert result[("lpg", True)] is None


async def test_coordinator_setup_via_config_entry(hass, mock_config_entry, sample_prices, sample_stations):
    """Integration-level test: full setup through __init__.async_setup_entry."""
    mock_config_entry.add_to_hass(hass)

    with (
        patch("custom_components.fuel_prices_italy.coordinator.MimitApiClient.fetch_prices", AsyncMock(return_value=sample_prices)),
        patch("custom_components.fuel_prices_italy.coordinator.MimitApiClient.fetch_stations", AsyncMock(return_value=sample_stations)),
    ):
        await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()

    from custom_components.fuel_prices_italy.const import DOMAIN
    assert mock_config_entry.entry_id in hass.data[DOMAIN]

    # The default-enabled entities of every kind must reach the state machine.
    for entity_id in (
        "sensor.fuel_prices_italy_gasoline_self_service_min",
        "sensor.fuel_prices_italy_gasoline_self_service_cheapest_5",
        "sensor.fuel_prices_italy_gasoline_self_service_7_day_average",
        "sensor.fuel_prices_italy_gasoline_self_service_7_day_trend",
    ):
        assert hass.states.get(entity_id) is not None, entity_id

    ranking = hass.states.get(
        "sensor.fuel_prices_italy_gasoline_self_service_cheapest_5"
    ).attributes["stations"]
    assert [s["price"] for s in ranking] == [1.789, 1.809]


def _tracking_coordinator(hass, history_store, entity_id):
    return FuelPricesCoordinator(
        hass=hass,
        session=MagicMock(),
        latitude=41.9,
        longitude=12.48,
        radius_km=10,
        fuel_types=["gasoline"],
        show_servito=False,
        update_interval_hours=6,
        history=history_store,
        track_entity=entity_id,
    )


async def _refresh(coord, sample_prices, sample_stations):
    with (
        patch.object(coord._client, "fetch_prices", AsyncMock(return_value=sample_prices)),
        patch.object(coord._client, "fetch_stations", AsyncMock(return_value=sample_stations)),
    ):
        await coord._async_update_data()


async def test_coordinator_follows_tracked_entity(hass, history_store, sample_prices, sample_stations):
    hass.states.async_set("person.driver", "not_home", {"latitude": 45.46, "longitude": 9.19})
    coord = _tracking_coordinator(hass, history_store, "person.driver")
    await _refresh(coord, sample_prices, sample_stations)
    assert (coord.latitude, coord.longitude) == (45.46, 9.19)


async def test_coordinator_keeps_centre_without_coordinates(
    hass, history_store, sample_prices, sample_stations
):
    hass.states.async_set("person.driver", "unknown", {})
    coord = _tracking_coordinator(hass, history_store, "person.driver")
    await _refresh(coord, sample_prices, sample_stations)
    assert (coord.latitude, coord.longitude) == (41.9, 12.48)


async def test_coordinator_keeps_centre_when_entity_is_gone(
    hass, history_store, sample_prices, sample_stations
):
    coord = _tracking_coordinator(hass, history_store, "person.removed")
    await _refresh(coord, sample_prices, sample_stations)
    assert (coord.latitude, coord.longitude) == (41.9, 12.48)


async def test_coordinator_ranks_top_count_stations(hass, history_store, sample_prices, sample_stations):
    coord = FuelPricesCoordinator(
        hass=hass,
        session=MagicMock(),
        latitude=41.9,
        longitude=12.48,
        radius_km=10,
        fuel_types=["gasoline"],
        show_servito=False,
        update_interval_hours=6,
        history=history_store,
        top_count=1,
    )
    with (
        patch.object(coord._client, "fetch_prices", AsyncMock(return_value=sample_prices)),
        patch.object(coord._client, "fetch_stations", AsyncMock(return_value=sample_stations)),
    ):
        result = await coord._async_update_data()
    assert len(result[("gasoline", True)]["top_stations"]) == 1


async def test_coordinator_top_count_defaults_to_five(coordinator):
    assert coordinator.top_count == 5


async def test_coordinator_asks_logos_for_listed_brands(coordinator, sample_prices, sample_stations):
    from custom_components.fuel_prices_italy.const import LOGOS_KEY

    store = MagicMock()
    store.async_ensure = AsyncMock(return_value=True)
    coordinator.hass.data[LOGOS_KEY] = store
    with (
        patch.object(coordinator._client, "fetch_prices", AsyncMock(return_value=sample_prices)),
        patch.object(coordinator._client, "fetch_stations", AsyncMock(return_value=sample_stations)),
        patch.object(coordinator, "async_update_listeners") as update,
    ):
        await coordinator.async_refresh()
        await coordinator.hass.async_block_till_done()
    store.async_ensure.assert_awaited_once()
    assert set(store.async_ensure.await_args.args[0]) == {"Agip Eni", "IP"}
    update.assert_called()


async def _setup_tracking(hass, mock_config_entry, sample_prices, sample_stations, stack):
    from custom_components.fuel_prices_italy.const import CONF_TRACK_ENTITY, DOMAIN

    hass.states.async_set("person.driver", "home", {"latitude": 41.9, "longitude": 12.48})
    mock_config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        mock_config_entry, options={**mock_config_entry.options, CONF_TRACK_ENTITY: "person.driver"}
    )
    fetch = stack.enter_context(patch(
        "custom_components.fuel_prices_italy.coordinator.MimitApiClient.fetch_prices",
        AsyncMock(return_value=sample_prices),
    ))
    stack.enter_context(patch(
        "custom_components.fuel_prices_italy.coordinator.MimitApiClient.fetch_stations",
        AsyncMock(return_value=sample_stations),
    ))
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    return hass.data[DOMAIN][mock_config_entry.entry_id]["coordinator"], fetch


async def test_moving_person_refreshes_the_list(hass, mock_config_entry, sample_prices, sample_stations):
    from contextlib import ExitStack

    with ExitStack() as stack:
        coord, _ = await _setup_tracking(hass, mock_config_entry, sample_prices, sample_stations, stack)
        hass.states.async_set("person.driver", "not_home", {"latitude": 45.46, "longitude": 9.19})
        await hass.async_block_till_done()
        assert (coord.latitude, coord.longitude) == (45.46, 9.19)


async def test_small_moves_do_not_refresh(hass, mock_config_entry, sample_prices, sample_stations):
    from contextlib import ExitStack

    with ExitStack() as stack:
        coord, fetch = await _setup_tracking(hass, mock_config_entry, sample_prices, sample_stations, stack)
        calls = fetch.call_count
        hass.states.async_set("person.driver", "home", {"latitude": 41.901, "longitude": 12.481})
        await hass.async_block_till_done()
        assert fetch.call_count == calls
        assert (coord.latitude, coord.longitude) == (41.9, 12.48)
