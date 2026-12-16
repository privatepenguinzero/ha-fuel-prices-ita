"""Brand logos for the stations, downloaded on demand and served by Home Assistant.

MIMIT only gives the brand name ("Bandiera"). The logo comes from, in order:
1. OpenStreetMap's name-suggestion-index, which ties fuel brands to Wikidata;
2. Wikidata: the logo image (P154, from Wikimedia Commons), else the Facebook
   page picture (P2013);
3. a few regional Italian brands the index does not know, by their website's icon.

Only fixed hosts are contacted: every redirect is checked before it is followed,
and the website in Wikidata (editable by anyone) is never used. Images are PNG,
JPEG or WebP only, since they are served from Home Assistant's own origin.

Only brands that actually show up near the user are fetched, once; a brand
without a logo is tried again after a week, after an hour on network trouble.
Nothing here may break the integration: every failure just means "no logo".
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from collections.abc import Iterable
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import quote, urljoin, urlsplit

import aiohttp
from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

URL_PATH = "/fuel_prices_italy/logos"
NSI_URL = (
    "https://raw.githubusercontent.com/osmlab/name-suggestion-index/main/"
    "data/brands/amenity/fuel.json"
)
WIKIDATA_URL = "https://www.wikidata.org/w/api.php"
RETRY_SECONDS = 7 * 24 * 3600
ERROR_RETRY_SECONDS = 3600  # network trouble: try again soon
MAX_BYTES = 512 * 1024
TIMEOUT = aiohttp.ClientTimeout(total=20)
HEADERS = {
    # Wikimedia refuses (429) clients without a contact URL: https://w.wiki/4wJS
    "User-Agent": "ha-fuel-prices-ita/0.4 (https://github.com/privatepenguinzero/ha-fuel-prices-ita)"
}
# no SVG: it can carry scripts, and the files are served from Home Assistant's origin
TYPES = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}
IMAGE_HOSTS = ("wikimedia.org", "facebook.com", "fbcdn.net")
MAX_REDIRECTS = 5
# Regional brands missing from the index: MIMIT flag (slug) -> official site
SITES = {
    "af-petroli": "https://afpetroli.it/",
    "loro": "https://www.loro.it/",
    "sia-fuel": "https://www.siafuel.it/",
    "benza": "https://www.b-benza.it/",
    "toil": "https://www.toil.it/",
    "noaloil": "https://www.noaloil.it/",
}
SKIP = {"pompe-bianche"}  # unbranded stations


def slug(brand: str) -> str:
    """MIMIT flag -> file name: lowercase, anything but letters and digits becomes '-'."""
    return re.sub(r"[^a-z0-9]+", "-", brand.lower()).strip("-")


def _allowed(url: str, hosts: Iterable[str]) -> bool:
    """https only, and the host is one of `hosts` or a subdomain of one."""
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    return parts.scheme == "https" and any(host == h or host.endswith(f".{h}") for h in hosts)


def _is_image(data: bytes, ext: str) -> bool:
    """The bytes start like the declared type (servers do send empty "image/png")."""
    if ext == "png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if ext == "jpg":
        return data.startswith(b"\xff\xd8\xff")
    return data[:4] == b"RIFF" and data[8:12] == b"WEBP"


async def _read(content: aiohttp.StreamReader, limit: int) -> bytes:
    """Read until the end or past `limit` (one read() returns only what has arrived so far)."""
    data = b""
    while len(data) <= limit and (chunk := await content.read(limit + 1 - len(data))):
        data += chunk
    return data


def _site_host(site: str) -> str:
    return (urlsplit(site).hostname or "").lower().removeprefix("www.")


class _NetworkError(Exception):
    """A source could not be reached: try again soon, not in a week."""


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


class _Icons(HTMLParser):
    """Collects (declared size, href) of the icons a home page links to."""

    def __init__(self) -> None:
        super().__init__()
        self.found: list[tuple[int, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        rel = (a.get("rel") or "").lower()
        if tag != "link" or not a.get("href") or "icon" not in rel:
            return
        sizes = [int(x) for x in re.findall(r"(\d+)x\d+", a.get("sizes") or "")]
        # undeclared sizes are often a 16 px favicon: rank them last
        self.found.append((max(sizes) if sizes else 0, a["href"]))


class LogoStore:
    """Logo files in a folder, with an index of what was tried and when."""

    def __init__(self, hass: HomeAssistant, session: aiohttp.ClientSession, folder: Path) -> None:
        self._hass = hass
        self._session = session
        self._folder = folder
        # kept beside the served folder, not in it: the list of brands near home is nobody's business
        self._index_path = folder.with_name(f"{folder.name}-v2.json")
        self._index: dict[str, dict[str, Any]] = {}
        self._brands: dict[str, str] | None = None  # normalised name -> Wikidata id
        self._lock = asyncio.Lock()

    async def async_load(self) -> None:
        def load() -> dict:
            self._folder.mkdir(parents=True, exist_ok=True)
            (self._folder / "index.json").unlink(missing_ok=True)  # where 0.4.0 betas kept it
            # 0.4.0 cut downloads short and wrongly marked brands "no logo": start over once
            self._folder.with_name(f"{self._folder.name}.json").unlink(missing_ok=True)
            path = self._index_path
            return json.loads(path.read_text()) if path.exists() else {}

        try:
            self._index = await self._hass.async_add_executor_job(load)
        except (OSError, ValueError) as err:
            _LOGGER.debug("Logo index unreadable, starting empty: %s", err)
            self._index = {}

    def url(self, brand: str | None) -> str | None:
        """URL of the brand's logo, or None when there is none (yet)."""
        entry = self._index.get(slug(brand or ""))
        return f"{URL_PATH}/{entry['file']}" if entry and entry.get("file") else None

    async def async_ensure(self, brands: Iterable[str]) -> bool:
        """Fetch the logos still missing. Returns True when at least one new logo arrived."""
        async with self._lock:
            now = time.time()

            def due(s: str) -> bool:
                entry = self._index.get(s, {})
                wait = ERROR_RETRY_SECONDS if entry.get("error") else RETRY_SECONDS
                return not entry.get("file") and now - entry.get("checked", 0) > wait

            todo = {slug(b): b for b in brands if b and slug(b) not in SKIP and due(slug(b))}
            if not todo:
                return False
            new = False
            for s, brand in todo.items():
                try:
                    try:
                        brands_index = await self._nsi()
                    except _NetworkError:
                        # the index is needed by every brand: stop here, all of them retry soon
                        for rest in todo:
                            if not self._index.get(rest, {}).get("file"):
                                self._index[rest] = {"checked": now, "error": True}
                        break
                    data, ext = await self._find(brand, s, brands_index)
                except _NetworkError as err:
                    _LOGGER.debug("Logo for %s not reachable now: %s", brand, err)
                    self._index[s] = {"checked": now, "error": True}
                    continue
                except (ValueError, KeyError, TypeError, AttributeError) as err:
                    _LOGGER.debug("No logo for %s: %s", brand, err)
                    data = None
                if data:
                    await self._hass.async_add_executor_job(
                        (self._folder / f"{s}.{ext}").write_bytes, data
                    )
                    self._index[s] = {"file": f"{s}.{ext}", "checked": now}
                    new = True
                else:
                    self._index[s] = {"checked": now}
            try:
                await self._hass.async_add_executor_job(
                    self._index_path.write_text, json.dumps(self._index)
                )
            except OSError as err:
                _LOGGER.debug("Logo index not saved: %s", err)
            return new

    async def _find(
        self, brand: str, s: str, brands_index: dict[str, str]
    ) -> tuple[bytes | None, str]:
        qid = brands_index.get(_norm(brand))
        claims: dict[str, Any] = {}
        if qid:
            payload = await self._json(
                WIKIDATA_URL,
                {"action": "wbgetentities", "ids": qid, "props": "claims", "format": "json"},
            )
            claims = next(iter(payload.get("entities", {}).values()), {}).get("claims", {})

        def first(prop: str) -> str | None:
            for c in claims.get(prop, []):
                value = c.get("mainsnak", {}).get("datavalue", {}).get("value")
                if isinstance(value, str):
                    return value
            return None

        candidates = []
        if logo := first("P154"):
            candidates.append(
                "https://commons.wikimedia.org/wiki/Special:FilePath/"
                f"{quote(logo)}?width=256"
            )
        if fb := first("P2013"):
            candidates.append(f"https://graph.facebook.com/{quote(fb)}/picture?type=large")
        trouble: _NetworkError | None = None
        for url in candidates:
            try:
                if found := await self._image(url, IMAGE_HOSTS):
                    return found
            except _NetworkError as err:
                trouble = err  # try the next source, but do not call it "no logo"
        site = SITES.get(s)
        if site:
            found = await self._site_icon(site)
            if found[0]:
                return found
        if trouble:
            raise trouble
        return None, ""

    async def _nsi(self) -> dict[str, str]:
        """Fuel brands the index places in Italy, Europe or everywhere: name -> Wikidata id."""
        if self._brands is None:
            data = await self._json(NSI_URL)
            brands: dict[str, str] = {}
            for item in data.get("items", []):
                places = set(item.get("locationSet", {}).get("include") or [])
                qid = item.get("tags", {}).get("brand:wikidata")
                if not qid or not places & {"it", "150", "001"}:
                    continue
                names = [item.get("displayName", ""), item["tags"].get("brand", "")]
                for name in names + item.get("matchNames", []):
                    brands.setdefault(_norm(name), qid)
            self._brands = brands
        return self._brands

    async def _json(self, url: str, params: dict | None = None) -> dict:
        try:
            async with self._session.get(
                url, params=params, headers=HEADERS, timeout=TIMEOUT
            ) as r:
                r.raise_for_status()
                return await r.json(content_type=None)
        except (TimeoutError, aiohttp.ClientError) as err:
            raise _NetworkError(f"{url}: {err}") from err

    async def _get(
        self, url: str, hosts: Iterable[str]
    ) -> tuple[int, str, bytes] | None:
        """GET following redirects by hand, each hop https and on an allowed host.
        Returns (status, content type, at most MAX_BYTES + 1 bytes), None when refused."""
        for _ in range(MAX_REDIRECTS + 1):
            if not _allowed(url, hosts):
                return None
            async with self._session.get(
                url, headers=HEADERS, timeout=TIMEOUT, allow_redirects=False
            ) as r:
                if r.status in (301, 302, 303, 307, 308) and "Location" in r.headers:
                    url = urljoin(url, r.headers["Location"])
                    continue
                return r.status, r.content_type, await _read(r.content, MAX_BYTES)
        return None

    async def _image(self, url: str, hosts: Iterable[str]) -> tuple[bytes, str] | None:
        try:
            got = await self._get(url, hosts)
        except (TimeoutError, aiohttp.ClientError) as err:
            raise _NetworkError(f"{url}: {err}") from err
        if not got:
            return None
        status, ctype, data = got
        if status == 429 or status >= 500:
            raise _NetworkError(f"{url}: HTTP {status}")
        ext = TYPES.get(ctype)
        if status != 200 or not ext or len(data) > MAX_BYTES or not _is_image(data, ext):
            return None
        return data, ext

    async def _site_icon(self, site: str) -> tuple[bytes | None, str]:
        hosts = (_site_host(site),)
        try:
            got = await self._get(site, hosts)
        except (TimeoutError, aiohttp.ClientError) as err:
            raise _NetworkError(f"{site}: {err}") from err
        if not got or got[0] != 200:
            return None, ""
        parser = _Icons()
        parser.feed(got[2][:MAX_BYTES].decode("utf-8", "replace"))
        icons = sorted(parser.found, reverse=True) + [(0, "/apple-touch-icon.png")]
        for size, href in icons:
            if size and size < 64:
                break  # the rest is smaller still: favicons look bad on a tile
            # icons on other hosts are refused by _get (no fetching of addresses a page names)
            url = urljoin(site, href)
            if url.startswith("http://") and _allowed("https://" + url[7:], hosts):
                url = "https://" + url[7:]  # same site, old http link (e.g. loro.it)
            if found := await self._image(url, hosts):
                return found
        return None, ""
