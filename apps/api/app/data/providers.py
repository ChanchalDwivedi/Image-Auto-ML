"""Read-only Wikimedia Commons and Openverse discovery adapters.

Adapters normalize provider metadata only. They do not download images, create
projects, persist hosted records, or enable CC BY collection by default.
"""

from __future__ import annotations

import asyncio
import os
import time
import weakref
from datetime import datetime, timezone
from dataclasses import dataclass
from typing import Any

import httpx

from app.data.licenses import collection_license_decision, normalize_license
from app.core.pipeline_settings import (
    DEFAULT_PROVIDER_RATE_LIMIT_COOLDOWN_SECONDS,
    MAX_PROVIDER_PAGE_SIZE,
    MAX_PROVIDER_SEARCH_PAGES,
    MAX_PROVIDER_SLOT_WAIT_SECONDS,
    MIN_PROVIDER_REQUEST_INTERVAL_SECONDS,
    OPENVERSE_REQUEST_INTERVAL_SECONDS,
)


MAX_PAGES = MAX_PROVIDER_SEARCH_PAGES
DEFAULT_RATE_LIMIT_COOLDOWN_SECONDS = DEFAULT_PROVIDER_RATE_LIMIT_COOLDOWN_SECONDS
PROVIDER_REQUEST_INTERVALS = {"api.openverse.org": OPENVERSE_REQUEST_INTERVAL_SECONDS}
_HOST_LAST_REQUEST_AT: dict[str, float] = {}
_HOST_COOLDOWN_UNTIL: dict[str, float] = {}
_HOST_REQUEST_LOCKS: weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, dict[str, asyncio.Lock]] = weakref.WeakKeyDictionary()
DEFAULT_HEADERS = {
    "User-Agent": "CLASVIORA-AI-dataset-engine/0.3 (+https://github.com/ChanchalDwivedi/Image-Auto-ML)",
    "Accept": "application/json",
    "Accept-Encoding": "gzip",
}
OPENVERSE_TOKEN_ENDPOINT = "https://api.openverse.org/v1/auth_tokens/token/"


@dataclass(frozen=True)
class ProviderAsset:
    provider: str
    source_id: str
    source_url: str
    image_url: str
    creator: str | None
    license_name: str
    license_version: str | None
    license_url: str
    attribution: str | None
    metadata_snapshot: dict[str, Any]

    def as_metadata(self) -> dict[str, Any]:
        return {
            "provider": self.provider, "source_id": self.source_id,
            "source_url": self.source_url, "image_url": self.image_url,
            "creator": self.creator, "license": self.license_name,
            "license_version": self.license_version, "license_url": self.license_url,
            "attribution": self.attribution, "metadata_snapshot": self.metadata_snapshot,
        }


class ProviderError(RuntimeError):
    pass


class ProviderRateLimited(ProviderError):
    def __init__(self, message: str, retry_after_seconds: int | None = None):
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


async def acquire_provider_slot(url: str) -> None:
    """Serialize requests per host and honor shared cooldowns in this worker."""
    host = httpx.URL(url).host
    if not host:
        raise ProviderError("Provider URL has no host")
    loop = asyncio.get_running_loop()
    locks = _HOST_REQUEST_LOCKS.setdefault(loop, {})
    lock = locks.setdefault(host, asyncio.Lock())
    async with lock:
        now = time.monotonic()
        interval = max(MIN_PROVIDER_REQUEST_INTERVAL_SECONDS, PROVIDER_REQUEST_INTERVALS.get(host, 0.0))
        next_request = max(
            _HOST_LAST_REQUEST_AT.get(host, 0.0) + interval,
            _HOST_COOLDOWN_UNTIL.get(host, 0.0),
        )
        if next_request > now:
            wait = next_request - now
            if wait > MAX_PROVIDER_SLOT_WAIT_SECONDS:
                raise ProviderRateLimited("Provider is temporarily rate limited", int(wait + 0.999))
            await asyncio.sleep(wait)
        _HOST_LAST_REQUEST_AT[host] = time.monotonic()


def defer_provider_host(url: str, seconds: int | float) -> None:
    host = httpx.URL(url).host
    if host:
        _HOST_COOLDOWN_UNTIL[host] = max(
            _HOST_COOLDOWN_UNTIL.get(host, 0.0), time.monotonic() + max(0.0, float(seconds))
        )


def provider_cooldown_remaining(url: str) -> float:
    host = httpx.URL(url).host
    return max(0.0, _HOST_COOLDOWN_UNTIL.get(host or "", 0.0) - time.monotonic())


async def _request_json(client: httpx.AsyncClient, url: str, params: dict[str, Any], *, headers: dict[str, str] | None = None,
                        attempts: int = 3) -> dict[str, Any]:
    for attempt in range(attempts):
        try:
            await acquire_provider_slot(url)
            response = await client.get(url, params=params, headers=headers)
        except httpx.HTTPError as exc:
            if attempt + 1 == attempts:
                raise ProviderError("Provider request failed") from exc
            await asyncio.sleep(min(0.25 * (2 ** attempt), 1.0))
            continue
        if response.status_code == 429:
            retry_after = retry_after_seconds(response.headers.get("retry-after"))
            delay = retry_after if retry_after is not None else min(
                DEFAULT_RATE_LIMIT_COOLDOWN_SECONDS * (2 ** attempt), 60
            )
            defer_provider_host(url, delay)
            if attempt + 1 < attempts:
                # Do not consume the remaining retry budget when the provider
                # has asked for a wait longer than this worker may block.
                if delay > MAX_PROVIDER_SLOT_WAIT_SECONDS:
                    raise ProviderRateLimited(f"Provider rate limited; retry after {delay}s", delay)
                continue
            raise ProviderRateLimited(f"Provider rate limited; retry after {delay}s", delay)
        if response.status_code >= 500:
            if attempt + 1 == attempts:
                raise ProviderError(f"Provider unavailable ({response.status_code})")
            await asyncio.sleep(min(0.25 * (2 ** attempt), 1.0))
            continue
        if response.status_code >= 400:
            raise ProviderError(f"Provider rejected request ({response.status_code})")
        try:
            value = response.json()
        except ValueError as exc:
            raise ProviderError("Provider returned invalid JSON") from exc
        if not isinstance(value, dict):
            raise ProviderError("Provider returned an unexpected response")
        return value
    raise ProviderError("Provider request failed")


def _text(value: Any) -> str | None:
    value = str(value or "").strip()
    return value or None


def _license_version(value: str) -> str | None:
    parts = value.rsplit(" ", 1)
    return parts[1] if len(parts) == 2 and parts[1][0].isdigit() else None


def _accepted(metadata: dict[str, Any]) -> bool:
    return collection_license_decision(metadata.get("license_name", metadata.get("license")), allow_cc_by=False) == "allow"


def retry_after_seconds(value: str | None) -> int | None:
    raw = (value or "").strip()
    if raw.isdigit():
        return max(0, int(raw))
    try:
        when = datetime.strptime(raw, "%a, %d %b %Y %H:%M:%S %Z").replace(tzinfo=timezone.utc)
    except ValueError:
        return None
    return max(0, int((when - datetime.now(timezone.utc)).total_seconds()))


class WikimediaCommonsAdapter:
    endpoint = "https://commons.wikimedia.org/w/api.php"

    def __init__(self):
        self._cooldown_until = 0.0

    async def search(self, query: str, *, page_size: int = 10, pages: int = 1, page_start: int = 1,
                     client: httpx.AsyncClient | None = None) -> list[ProviderAsset]:
        remaining = self._cooldown_until - time.monotonic()
        if remaining > 0:
            if remaining > MAX_PROVIDER_SLOT_WAIT_SECONDS:
                raise ProviderRateLimited("Wikimedia is temporarily rate limited", int(remaining + 0.999))
            await asyncio.sleep(remaining)
        page_size = max(1, min(page_size, MAX_PROVIDER_PAGE_SIZE))
        pages = max(1, min(pages, MAX_PAGES))
        own_client = client is None
        client = client or httpx.AsyncClient(
            transport=httpx.AsyncHTTPTransport(local_address="0.0.0.0"),
            timeout=httpx.Timeout(10.0, connect=3.0), follow_redirects=False, headers=DEFAULT_HEADERS)
        assets: list[ProviderAsset] = []
        page_start = max(1, int(page_start))
        try:
            for page_index in range(pages):
                offset = (page_start + page_index - 1) * page_size
                try:
                    payload = await _request_json(client, self.endpoint, {
                        "action": "query", "format": "json", "generator": "search",
                        "gsrsearch": query.strip(), "gsrnamespace": 6, "gsrlimit": page_size,
                        "prop": "imageinfo|info", "iiprop": "url|mime|size|extmetadata", "iiurlwidth": 1024,
                        "inprop": "url", "formatversion": 2, "gsroffset": offset,
                    })
                except ProviderRateLimited as exc:
                    cooldown = exc.retry_after_seconds if exc.retry_after_seconds is not None else DEFAULT_RATE_LIMIT_COOLDOWN_SECONDS
                    self._cooldown_until = max(self._cooldown_until, time.monotonic() + cooldown)
                    raise
                for page in payload.get("query", {}).get("pages", []):
                    info = (page.get("imageinfo") or [{}])[0]
                    extra = info.get("extmetadata") or {}
                    license_name = _text((extra.get("LicenseShortName") or {}).get("value"))
                    metadata = {
                        "provider": "wikimedia_commons", "source_id": str(page.get("pageid", "")),
                        "source_url": _text(page.get("fullurl")),
                        "image_url": _text(info.get("thumburl")) or _text(info.get("url")),
                        "creator": _text((extra.get("Artist") or {}).get("value")),
                        "license_name": normalize_license(license_name),
                        "license_version": _license_version(normalize_license(license_name) or ""),
                        "license_url": _text((extra.get("LicenseUrl") or {}).get("value")) or "https://creativecommons.org/public-domain/",
                        "attribution": _text((extra.get("Credit") or {}).get("value")),
                        "metadata_snapshot": page,
                    }
                    if metadata["source_url"] and metadata["image_url"] and _accepted(metadata):
                        assets.append(ProviderAsset(**metadata))
                if not payload.get("continue"):
                    break
        finally:
            if own_client:
                await client.aclose()
        return assets


class SmithsonianAdapter:
    """Opt-in Smithsonian Open Access discovery adapter.

    The API key is sent only to api.si.edu. Media is accepted only when the
    individual media record explicitly identifies CC0; parent-record rights or
    generic public-domain text are not sufficient for automation.
    """

    endpoint = "https://api.si.edu/openaccess/api/v1.0/search"
    provider = "smithsonian_open_access"

    def __init__(self, *, api_key: str | None = None):
        self.api_key = (api_key if api_key is not None else os.getenv("SMITHSONIAN_API_KEY", "")).strip()
        self._cooldown_until = 0.0

    @staticmethod
    def _media_rows(row: dict[str, Any]) -> list[dict[str, Any]]:
        online = row.get("online_media") or row.get("onlineMedia") or {}
        if isinstance(online, list):
            return [item for item in online if isinstance(item, dict)]
        if not isinstance(online, dict):
            return []
        media = online.get("media") or online.get("resources") or []
        return [item for item in media if isinstance(item, dict)]

    @staticmethod
    def _rights(media: dict[str, Any]) -> tuple[str | None, str | None, str | None]:
        values: list[Any] = []
        for key in ("rights", "usage", "usage_rights", "license", "license_url"):
            value = media.get(key)
            if value:
                values.extend(value if isinstance(value, list) else [value])
        for value in values:
            text = str(value).strip()
            if "cc0" in text.casefold() or "creative commons zero" in text.casefold():
                url = text if text.startswith(("http://", "https://")) else "https://creativecommons.org/publicdomain/zero/1.0/"
                return "cc0", url, text
        return None, None, None

    @classmethod
    def _asset_from_row(cls, row: dict[str, Any]) -> ProviderAsset | None:
        for media in cls._media_rows(row):
            license_name, license_url, rights_statement = cls._rights(media)
            if license_name != "cc0":
                continue
            image_url = _text(media.get("content") or media.get("url") or media.get("download_url"))
            source_id = _text(row.get("id") or row.get("unit_code") or row.get("object_id"))
            source_url = _text(row.get("url") or row.get("record_link"))
            if not source_id or not source_url or not image_url or not license_url:
                continue
            mime = str(media.get("type") or media.get("mime") or "").casefold()
            if mime and not mime.startswith("image/"):
                continue
            return ProviderAsset(
                provider=cls.provider, source_id=source_id, source_url=source_url,
                image_url=image_url, creator=_text(media.get("creator") or row.get("creator")),
                license_name=license_name, license_version="1.0", license_url=license_url,
                attribution=_text(media.get("credit") or row.get("credit")),
                metadata_snapshot={"record": row, "media": media, "rights_statement": rights_statement},
            )
        return None

    async def search(self, query: str, *, page_size: int = 10, pages: int = 1, page_start: int = 1,
                     client: httpx.AsyncClient | None = None) -> list[ProviderAsset]:
        if not self.api_key:
            raise ProviderError("Smithsonian credentials are not configured")
        remaining = self._cooldown_until - time.monotonic()
        if remaining > 0:
            if remaining > MAX_PROVIDER_SLOT_WAIT_SECONDS:
                raise ProviderRateLimited("Smithsonian is temporarily rate limited", int(remaining + 0.999))
            await asyncio.sleep(remaining)
        page_size = max(1, min(page_size, MAX_PROVIDER_PAGE_SIZE))
        pages = max(1, min(pages, MAX_PAGES))
        own_client = client is None
        client = client or httpx.AsyncClient(
            transport=httpx.AsyncHTTPTransport(local_address="0.0.0.0"),
            timeout=httpx.Timeout(10.0, connect=3.0), follow_redirects=False, headers=DEFAULT_HEADERS)
        assets: list[ProviderAsset] = []
        try:
            first = max(0, int(page_start) - 1)
            for page in range(first, first + pages):
                try:
                    payload = await _request_json(client, self.endpoint, {
                        "q": query.strip(), "start": page * page_size, "rows": page_size,
                    }, headers={"X-Api-Key": self.api_key})
                except ProviderRateLimited as exc:
                    cooldown = exc.retry_after_seconds if exc.retry_after_seconds is not None else DEFAULT_RATE_LIMIT_COOLDOWN_SECONDS
                    self._cooldown_until = max(self._cooldown_until, time.monotonic() + cooldown)
                    raise
                response = payload.get("response") if isinstance(payload.get("response"), dict) else payload
                rows = response.get("rows", []) if isinstance(response, dict) else []
                if not isinstance(rows, list):
                    raise ProviderError("Smithsonian returned an unexpected response")
                for row in rows:
                    if isinstance(row, dict):
                        asset = self._asset_from_row(row)
                        if asset is not None and _accepted(asset.as_metadata()):
                            assets.append(asset)
                if len(rows) < page_size:
                    break
        finally:
            if own_client:
                await client.aclose()
        return assets


class OpenverseAdapter:
    endpoint = "https://api.openverse.org/v1/images/"

    def __init__(self, *, client_id: str | None = None, client_secret: str | None = None):
        self.client_id = (client_id if client_id is not None else os.getenv("OPENVERSE_CLIENT_ID", "")).strip()
        self.client_secret = (client_secret if client_secret is not None else os.getenv("OPENVERSE_CLIENT_SECRET", "")).strip()
        self._access_token: str | None = None
        self._token_expires_at = 0.0
        self._cooldown_until = 0.0
        self._token_lock: asyncio.Lock | None = None

    async def _headers(self, client: Any) -> dict[str, str]:
        headers = dict(DEFAULT_HEADERS)
        if not self.client_id and not self.client_secret:
            return headers
        if not self.client_id or not self.client_secret:
            raise ProviderError("Openverse credentials are incomplete")
        now = time.monotonic()
        if self._access_token and now < self._token_expires_at:
            headers["Authorization"] = f"Bearer {self._access_token}"
            return headers
        if self._token_lock is None:
            self._token_lock = asyncio.Lock()
        async with self._token_lock:
            now = time.monotonic()
            if not self._access_token or now >= self._token_expires_at:
                transport_client = getattr(client, "client", client)
                response = None
                for token_attempt in range(2):
                    try:
                        await acquire_provider_slot(OPENVERSE_TOKEN_ENDPOINT)
                        response = await transport_client.post(
                            OPENVERSE_TOKEN_ENDPOINT,
                            data={"client_id": self.client_id, "client_secret": self.client_secret,
                                  "grant_type": "client_credentials"},
                            headers={"Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded"},
                        )
                    except httpx.HTTPError as exc:
                        raise ProviderError("Openverse authentication request failed") from exc
                    if response.status_code != 429:
                        break
                    seconds = retry_after_seconds(response.headers.get("retry-after"))
                    delay = seconds if seconds is not None else min(
                        DEFAULT_RATE_LIMIT_COOLDOWN_SECONDS * (2 ** token_attempt), 60
                    )
                    defer_provider_host(OPENVERSE_TOKEN_ENDPOINT, delay)
                    if token_attempt == 1:
                        raise ProviderRateLimited(
                            f"Openverse authentication rate limited; retry after {delay}s", delay,
                        )
                    await acquire_provider_slot(OPENVERSE_TOKEN_ENDPOINT)
                if response is None:
                    raise ProviderError("Openverse authentication request failed")
                if response.status_code >= 400:
                    raise ProviderError("Openverse authentication rejected")
                try:
                    payload = response.json()
                except ValueError as exc:
                    raise ProviderError("Openverse authentication returned invalid data") from exc
                token = payload.get("access_token") if isinstance(payload, dict) else None
                if not isinstance(token, str) or not token:
                    raise ProviderError("Openverse authentication returned no token")
                expires_in = payload.get("expires_in", 300) if isinstance(payload, dict) else 300
                try:
                    lifetime = max(60, int(expires_in))
                except (TypeError, ValueError):
                    lifetime = 300
                self._access_token = token
                self._token_expires_at = time.monotonic() + max(1, lifetime - 60)
            headers["Authorization"] = f"Bearer {self._access_token}"
        return headers

    async def search(self, query: str, *, page_size: int = 10, pages: int = 1, page_start: int = 1,
                     client: httpx.AsyncClient | None = None) -> list[ProviderAsset]:
        page_size = max(1, min(page_size, MAX_PROVIDER_PAGE_SIZE))
        pages = max(1, min(pages, MAX_PAGES))
        own_client = client is None
        client = client or httpx.AsyncClient(
            transport=httpx.AsyncHTTPTransport(local_address="0.0.0.0"),
            timeout=httpx.Timeout(10.0, connect=3.0), follow_redirects=False, headers=DEFAULT_HEADERS)
        assets: list[ProviderAsset] = []
        try:
            remaining = self._cooldown_until - time.monotonic()
            if remaining > 0:
                if remaining > MAX_PROVIDER_SLOT_WAIT_SECONDS:
                    raise ProviderRateLimited("Openverse is temporarily rate limited", int(remaining + 0.999))
                await asyncio.sleep(remaining)
            try:
                request_headers = await self._headers(client)
            except ProviderRateLimited as exc:
                cooldown = exc.retry_after_seconds if exc.retry_after_seconds is not None else DEFAULT_RATE_LIMIT_COOLDOWN_SECONDS
                self._cooldown_until = max(self._cooldown_until, time.monotonic() + cooldown)
                raise
            first_page = max(1, int(page_start))
            for page in range(first_page, first_page + pages):
                try:
                    payload = await _request_json(client, self.endpoint, {
                        "q": query.strip(), "page": page, "page_size": page_size,
                        "license": "cc0,pdm",
                    }, headers=request_headers)
                except ProviderRateLimited as exc:
                    cooldown = exc.retry_after_seconds if exc.retry_after_seconds is not None else DEFAULT_RATE_LIMIT_COOLDOWN_SECONDS
                    self._cooldown_until = max(self._cooldown_until, time.monotonic() + cooldown)
                    raise
                for item in payload.get("results", []):
                    if not isinstance(item, dict):
                        continue
                    metadata = {
                        "provider": "openverse", "source_id": _text(item.get("id")),
                        "source_url": _text(item.get("foreign_landing_url")) or _text(item.get("url")),
                        "image_url": _text(item.get("url")), "creator": _text(item.get("creator")),
                        "license_name": normalize_license(item.get("license")),
                        "license_version": _text(item.get("license_version")),
                        "license_url": _text(item.get("license_url")),
                        "attribution": _text(item.get("attribution")),
                        "metadata_snapshot": item,
                    }
                    if all(metadata.get(key) for key in ("source_id", "source_url", "image_url", "license_url")) and _accepted(metadata):
                        assets.append(ProviderAsset(**metadata))
        finally:
            if own_client:
                await client.aclose()
        return assets
