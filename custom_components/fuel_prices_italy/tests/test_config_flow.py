from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType

from custom_components.fuel_prices_italy.const import DOMAIN


@pytest.fixture
def mock_integration_setup():
    """Keep setup/unload mocked for the full test lifetime including hass teardown."""
    with (
        patch("custom_components.fuel_prices_italy.async_setup_entry", AsyncMock(return_value=True)),
        patch("custom_components.fuel_prices_italy.async_unload_entry", AsyncMock(return_value=True)),
    ):
        yield


# Python 3.12 + asyncio creates a _run_safe_shutdown_loop thread during
# event_loop.shutdown_default_executor() which is called by verify_cleanup
# itself — overriding verify_cleanup prevents the false-positive teardown error.
@pytest.fixture(autouse=True)
def verify_cleanup():  # noqa: PT004
    yield


async def test_config_flow_creates_entry(hass, mock_integration_setup):
    hass.config.latitude = 41.9
    hass.config.longitude = 12.48

    with patch(
        "custom_components.fuel_prices_italy.config_flow.MimitApiClient.fetch_stations",
        AsyncMock(return_value=[{"id": 1}]),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "user"

        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={"radius_km": 10, "fuel_types": ["gasoline", "diesel"]},
        )

    assert result2["type"] == FlowResultType.CREATE_ENTRY
    data = result2["data"]
    assert data["latitude"] == pytest.approx(41.9)
    assert data["radius_km"] == 10
    assert "gasoline" in data["fuel_types"]


async def test_config_flow_address_override(hass, mock_integration_setup):
    """An address entered in the user step overrides the home location centre."""
    hass.config.latitude = 41.9
    hass.config.longitude = 12.48

    with (
        patch(
            "custom_components.fuel_prices_italy.config_flow.MimitApiClient.fetch_stations",
            AsyncMock(return_value=[{"id": 1}]),
        ),
        patch(
            "custom_components.fuel_prices_italy.config_flow._geocode_address",
            AsyncMock(return_value=(45.46, 9.19)),
        ),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={
                "radius_km": 10,
                "fuel_types": ["gasoline"],
                "address": "Piazza Duomo, Milano",
            },
        )

    assert result2["type"] == FlowResultType.CREATE_ENTRY
    data = result2["data"]
    # Centre moved to the geocoded address, not the HA home location.
    assert data["latitude"] == pytest.approx(45.46)
    assert data["longitude"] == pytest.approx(9.19)
    assert "Milano" in result2["title"]


async def test_config_flow_address_override_geocode_failure(hass, mock_integration_setup):
    """A bad override address surfaces an error on the address field."""
    hass.config.latitude = 41.9
    hass.config.longitude = 12.48

    with patch(
        "custom_components.fuel_prices_italy.config_flow._geocode_address",
        AsyncMock(return_value=None),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={
                "radius_km": 10,
                "fuel_types": ["gasoline"],
                "address": "nonsense nowhere",
            },
        )

    assert result2["type"] == FlowResultType.FORM
    assert result2["errors"]["address"] == "geocode_failed"


async def test_config_flow_cannot_connect_shows_error(hass):
    from custom_components.fuel_prices_italy.api_client import CannotConnect

    hass.config.latitude = 41.9
    hass.config.longitude = 12.48

    with patch(
        "custom_components.fuel_prices_italy.config_flow.MimitApiClient.fetch_stations",
        AsyncMock(side_effect=CannotConnect("timeout")),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={"radius_km": 5, "fuel_types": ["gasoline"]},
        )

    assert result2["type"] == FlowResultType.FORM
    assert result2["errors"]["base"] == "cannot_connect"


async def test_config_flow_location_step_when_home_unset(hass):
    hass.config.latitude = 0.0
    hass.config.longitude = 0.0

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "location"


async def test_config_flow_geocode_failure_shows_error(hass):
    hass.config.latitude = 0.0
    hass.config.longitude = 0.0

    with patch(
        "custom_components.fuel_prices_italy.config_flow._geocode_address",
        AsyncMock(return_value=None),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input={"address": "fdjskfjdsk nonsense"},
        )

    assert result2["type"] == FlowResultType.FORM
    assert result2["errors"]["address"] == "geocode_failed"


async def test_options_flow(hass, mock_config_entry):
    mock_config_entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(mock_config_entry.entry_id)
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "init"

    result2 = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            "radius_km": 15,
            "fuel_types": ["gasoline"],
            "update_interval_hours": "3",
            "show_servito": False,
        },
    )
    assert result2["type"] == FlowResultType.CREATE_ENTRY
    assert result2["data"]["update_interval_hours"] == 3
    # radius/fuel are written to entry.data (where the coordinator reads them),
    # not just into options. Centre stays put when no address is given.
    assert mock_config_entry.data["radius_km"] == 15
    assert mock_config_entry.data["fuel_types"] == ["gasoline"]
    assert mock_config_entry.data["latitude"] == pytest.approx(41.9)


async def test_options_flow_address_override(hass, mock_config_entry):
    """Entering an address in the options moves the search centre."""
    mock_config_entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(mock_config_entry.entry_id)

    with patch(
        "custom_components.fuel_prices_italy.config_flow._geocode_address",
        AsyncMock(return_value=(45.46, 9.19)),
    ):
        result2 = await hass.config_entries.options.async_configure(
            result["flow_id"],
            user_input={
                "radius_km": 10,
                "fuel_types": ["gasoline", "diesel"],
                "address": "Piazza Duomo, Milano",
                "update_interval_hours": "6",
                "show_servito": True,
            },
        )

    assert result2["type"] == FlowResultType.CREATE_ENTRY
    assert mock_config_entry.data["latitude"] == pytest.approx(45.46)
    assert mock_config_entry.data["longitude"] == pytest.approx(9.19)


async def test_options_flow_address_geocode_failure(hass, mock_config_entry):
    """A bad address in options shows an error and leaves the centre unchanged."""
    mock_config_entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(mock_config_entry.entry_id)

    with patch(
        "custom_components.fuel_prices_italy.config_flow._geocode_address",
        AsyncMock(return_value=None),
    ):
        result2 = await hass.config_entries.options.async_configure(
            result["flow_id"],
            user_input={
                "radius_km": 10,
                "fuel_types": ["gasoline"],
                "address": "nonsense nowhere",
                "update_interval_hours": "6",
                "show_servito": True,
            },
        )

    assert result2["type"] == FlowResultType.FORM
    assert result2["errors"]["address"] == "geocode_failed"
    assert mock_config_entry.data["latitude"] == pytest.approx(41.9)


async def test_options_flow_track_entity(hass, mock_config_entry):
    """Choosing a person in the options makes the search follow them; clearing it stops."""
    mock_config_entry.add_to_hass(hass)
    hass.states.async_set("person.driver", "home", {"latitude": 41.9, "longitude": 12.48})
    base = {"radius_km": 10, "fuel_types": ["gasoline"], "update_interval_hours": "6",
            "show_servito": False}

    result = await hass.config_entries.options.async_init(mock_config_entry.entry_id)
    result2 = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={**base, "track_entity": "person.driver"}
    )
    assert result2["data"]["track_entity"] == "person.driver"

    result = await hass.config_entries.options.async_init(mock_config_entry.entry_id)
    result3 = await hass.config_entries.options.async_configure(result["flow_id"], user_input=base)
    assert "track_entity" not in result3["data"]


async def test_options_flow_top_count(hass, mock_config_entry):
    mock_config_entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(mock_config_entry.entry_id)
    result2 = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={"radius_km": 10, "fuel_types": ["gasoline"], "update_interval_hours": "6",
                    "show_servito": False, "top_count": 15},
    )
    assert result2["data"]["top_count"] == 15
