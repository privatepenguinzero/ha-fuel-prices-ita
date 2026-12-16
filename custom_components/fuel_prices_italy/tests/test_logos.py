from __future__ import annotations

import re
import time

import pytest
from aioresponses import aioresponses
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from custom_components.fuel_prices_italy.logos import (
    ERROR_RETRY_SECONDS,
    NSI_URL,
    RETRY_SECONDS,
    LogoStore,
    slug,
)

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


async def test_svg_is_never_saved(store):
    # an SVG served from Home Assistant's origin could run scripts when opened directly
    with aioresponses() as m:
        m.get(NSI_URL, payload=NSI)
        m.get(WIKIDATA, payload=_claims(P154="Q8 logo.svg"))
        m.get(re.compile(r"^https://commons\."), body=b"<svg/>", content_type="image/svg+xml")
        await store.async_ensure(["Q8"])
    assert store.url("Q8") is None


async def test_wikidata_website_is_not_followed(store):
    # P856 is editable by anyone: never fetched
    with aioresponses() as m:
        m.get(NSI_URL, payload=NSI)
        m.get(WIKIDATA, payload=_claims(P856="https://evil.example/"))
        assert await store.async_ensure(["Europam"]) is False
    assert not any("evil.example" in str(url) for _, url in m.requests)


async def test_site_icon_on_another_host_is_refused(store):
    page = '<link rel="apple-touch-icon" sizes="180x180" href="http://192.168.1.10/snapshot.jpg">'
    with aioresponses() as m:
        m.get(NSI_URL, payload=NSI)
        m.get("https://www.loro.it/", body=page, content_type="text/html")
        m.get("https://www.loro.it/apple-touch-icon.png", status=404)
        assert await store.async_ensure(["Loro"]) is False
    assert store.url("Loro") is None
    assert not any("192.168.1.10" in str(url) for _, url in m.requests)


async def test_network_error_retries_after_an_hour_not_a_week(store):
    with aioresponses() as m:
        m.get(NSI_URL, payload=NSI)
        m.get(WIKIDATA, status=503)
        await store.async_ensure(["Q8"])
    entry = store._index["q8"]
    assert entry["error"] is True
    entry["checked"] = time.time() - ERROR_RETRY_SECONDS - 1
    with aioresponses() as m:
        m.get(WIKIDATA, payload=_claims(P154="Q8 logo.svg"))
        m.get(re.compile(r"^https://commons\."), body=PNG, content_type="image/png")
        assert await store.async_ensure(["Q8"]) is True


async def test_index_unreachable_stops_the_round(store):
    with aioresponses() as m:
        m.get(NSI_URL, status=503)  # mocked once: a second NSI request would raise instead
        assert await store.async_ensure(["Q8", "Europam", "Tamoil"]) is False
    assert all(store._index[s]["error"] for s in ("q8", "europam", "tamoil"))


async def test_unbranded_stations_make_no_request(store):
    with aioresponses():
        assert await store.async_ensure(["Pompe Bianche"]) is False


async def test_index_is_not_in_the_served_folder(store, tmp_path):
    with aioresponses() as m:
        m.get(NSI_URL, payload=NSI)
        await store.async_ensure(["Pompe Bianche", "Tamoil"])
    assert not (tmp_path / "logos" / "index.json").exists()


async def test_bytes_that_are_not_an_image_are_refused(store):
    # seen for real: a 1-byte body sent as image/png
    with aioresponses() as m:
        m.get(NSI_URL, payload=NSI)
        m.get(WIKIDATA, payload=_claims(P154="Q8 logo.svg"))
        m.get(re.compile(r"^https://commons\."), body=b"\n", content_type="image/png")
        assert await store.async_ensure(["Q8"]) is False
    assert store.url("Q8") is None


async def test_image_server_busy_counts_as_network_trouble(store):
    with aioresponses() as m:
        m.get(NSI_URL, payload=NSI)
        m.get(WIKIDATA, payload=_claims(P154="Q8 logo.svg"))
        m.get(re.compile(r"^https://commons\."), status=429)
        assert await store.async_ensure(["Q8"]) is False
    assert store._index["q8"]["error"] is True


async def test_whole_body_is_read_when_it_arrives_in_pieces():
    import asyncio
    from unittest.mock import MagicMock

    import aiohttp

    from custom_components.fuel_prices_italy.logos import _read

    loop = asyncio.get_running_loop()
    reader = aiohttp.StreamReader(MagicMock(), 2**16, loop=loop)
    reader.feed_data(b"\x89")  # the network hands over one byte first (seen with Facebook)
    loop.call_soon(reader.feed_data, b"PNG rest of the file")
    loop.call_soon(reader.feed_eof)
    assert await _read(reader, 1000) == b"\x89PNG rest of the file"
    # and it stops past the limit
    big = aiohttp.StreamReader(MagicMock(), 2**16, loop=loop)
    big.feed_data(b"x" * 50)
    big.feed_eof()
    assert len(await _read(big, 10)) == 11


async def test_site_icon_with_http_link_on_the_same_site_is_fetched_over_https(store):
    page = '<link rel="apple-touch-icon" sizes="152x152" href="http://www.loro.it/touch-152.png">'
    with aioresponses() as m:
        m.get(NSI_URL, payload=NSI)
        m.get("https://www.loro.it/", body=page, content_type="text/html")
        m.get("https://www.loro.it/touch-152.png", body=PNG, content_type="image/png")
        assert await store.async_ensure(["Loro"]) is True
    assert store.url("Loro") == "/fuel_prices_italy/logos/loro.png"


async def test_attempts_from_0_4_0_are_forgotten(hass, tmp_path):
    # 0.4.0 read only the first piece of each download and marked brands "no logo" for a week
    (tmp_path / "logos.json").write_text('{"q8": {"checked": 9999999999}}')
    store = LogoStore(hass, async_get_clientsession(hass), tmp_path / "logos")
    await store.async_load()
    assert not (tmp_path / "logos.json").exists()
    assert store._index == {}
