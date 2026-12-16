from __future__ import annotations

from homeassistant.setup import async_setup_component

from custom_components.fuel_prices_italy.const import DOMAIN, LOGOS_KEY


async def test_card_is_served_and_logo_store_ready(hass, hass_client):
    assert await async_setup_component(hass, DOMAIN, {})
    assert hass.data[LOGOS_KEY] is not None
    client = await hass_client()
    resp = await client.get("/fuel_prices_italy/fuel-stations-card.js")
    assert resp.status == 200
    assert "fuel-stations-card" in await resp.text()
