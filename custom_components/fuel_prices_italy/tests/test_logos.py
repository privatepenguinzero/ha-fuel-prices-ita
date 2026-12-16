from __future__ import annotations

import re
import time

import pytest
from aioresponses import aioresponses
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from custom_components.fuel_prices_italy.logos import NSI_URL, RETRY_SECONDS, LogoStore, slug

WIKIDATA = re.compile(r"^https://www\.wikidata\.org/w/api\.php\?.*")
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64
NSI = {
    "items": [
        {"displayName": "Q8", "locationSet": {"include": ["it", "nl"]}, "matchNames": ["q8italia"],
         "tags": {"brand": "Q8", "brand:wikidata": "Q1"}},
        {"displayName": "Europam", "locationSet": {"include": ["it"]},
         "tags": {"brand": "Europam", "brand:wikidata": "Q2"}},
        {"displayName": "Shell", "locationSet": {"include": ["us"]},
         "tags": {"brand": "Shell", "brand:wikidata": "Q3"}},
    ]
}


def _claims(**claims):
    return {"entities": {"Q": {"claims": {
        p: [{"mainsnak": {"datavalue": {"value": v}}}] for p, v in claims.items()}}}}


@pytest.fixture
async def store(hass, tmp_path):
    s = LogoStore(hass, async_get_clientsession(hass), tmp_path / "logos")
    await s.async_load()
    return s


def test_slug_matches_mimit_flags():
    assert slug("San Marco Petroli") == "san-marco-petroli"
    assert slug("Api-Ip") == "api-ip"
    assert slug("Dill s") == "dill-s"


async def test_wikidata_logo_is_downloaded(store):
    with aioresponses() as m:
        m.get(NSI_URL, payload=NSI)
        m.get(WIKIDATA, payload=_claims(P154="Q8 logo.svg"))
        m.get(re.compile(r"^https://commons\.wikimedia\.org/wiki/Special:FilePath/Q8"),
              body=PNG, content_type="image/png")
        assert await store.async_ensure(["Q8"]) is True
    assert store.url("Q8") == "/fuel_prices_italy/logos/q8.png"


async def test_facebook_picture_when_no_wikidata_logo(store):
    with aioresponses() as m:
        m.get(NSI_URL, payload=NSI)
        m.get(WIKIDATA, payload=_claims(P2013="europam.S.p.a"))
        m.get(re.compile(r"^https://graph\.facebook\.com/europam\.S\.p\.a/picture"),
              body=PNG, content_type="image/png")
        await store.async_ensure(["Europam"])
    assert store.url("Europam") == "/fuel_prices_italy/logos/europam.png"


async def test_unknown_brand_is_not_retried_for_a_week(store):
    with aioresponses() as m:
        m.get(NSI_URL, payload=NSI)
        assert await store.async_ensure(["Pompe Bianche", "Shell"]) is False
        # second call: no request at all (aioresponses would raise on an unmocked URL)
        assert await store.async_ensure(["Pompe Bianche", "Shell"]) is False
    assert store.url("Pompe Bianche") is None
    assert store.url("Shell") is None  # Shell is in the index only for the US


async def test_retry_after_a_week(store):
    with aioresponses() as m:
        m.get(NSI_URL, payload=NSI)
        await store.async_ensure(["Europam"])  # Wikidata not mocked -> error, no logo
    assert store.url("Europam") is None
    store._index["europam"]["checked"] = time.time() - RETRY_SECONDS - 1
    with aioresponses() as m:
        m.get(WIKIDATA, payload=_claims(P2013="europam.S.p.a"))
        m.get(re.compile(r"^https://graph\.facebook\.com/"), body=PNG, content_type="image/png")
        assert await store.async_ensure(["Europam"]) is True


async def test_network_errors_never_raise(store):
    with aioresponses() as m:
        m.get(NSI_URL, status=503)
        assert await store.async_ensure(["Q8"]) is False
    assert store.url("Q8") is None


async def test_not_an_image_is_rejected(store):
    with aioresponses() as m:
        m.get(NSI_URL, payload=NSI)
        m.get(WIKIDATA, payload=_claims(P154="Q8 logo.svg"))
        m.get(re.compile(r"^https://commons\."), body=b"<html>", content_type="text/html")
        await store.async_ensure(["Q8"])
    assert store.url("Q8") is None


async def test_index_survives_a_restart(hass, tmp_path):
    session = async_get_clientsession(hass)
    first = LogoStore(hass, session, tmp_path / "logos")
    await first.async_load()
    with aioresponses() as m:
        m.get(NSI_URL, payload=NSI)
        m.get(WIKIDATA, payload=_claims(P154="Q8 logo.svg"))
        m.get(re.compile(r"^https://commons\."), body=PNG, content_type="image/png")
        await first.async_ensure(["Q8"])
    second = LogoStore(hass, session, tmp_path / "logos")
    await second.async_load()
    assert second.url("Q8") == "/fuel_prices_italy/logos/q8.png"


async def test_regional_brand_takes_the_biggest_site_icon(store):
    page = (
        '<link rel="icon" href="/favicon.png">'
        '<link rel="apple-touch-icon" sizes="76x76" href="/touch-76.png">'
        '<link rel="apple-touch-icon" sizes="152x152" href="/touch-152.png">'
    )
    with aioresponses() as m:
        m.get(NSI_URL, payload=NSI)
        m.get("https://www.loro.it/", body=page, content_type="text/html")
        m.get("https://www.loro.it/touch-152.png", body=PNG, content_type="image/png")
        assert await store.async_ensure(["Loro"]) is True
    assert store.url("Loro") == "/fuel_prices_italy/logos/loro.png"
