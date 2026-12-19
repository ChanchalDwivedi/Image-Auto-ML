"""Read-only Wikimedia Commons and Openverse discovery adapters.

Adapters normalize provider metadata only. They do not download images, create
projects, persist hosted records, or enable CC BY collection by default.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

import httpx

from app.data.licenses import collection_license_decision, normalize_license


MAX_PAGE_SIZE = 20
MAX_PAGES = 3
DEFAULT_HEADERS = {"User-Agent": "CLASVIORA-AI-dataset-demo/0.1", "Accept": "application/json"}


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


async def _request_json(client: httpx.AsyncClient, url: str, params: dict[str, Any], *, attempts: int = 3) -> dict[str, Any]:
    for attempt in range(attempts):
        try:
            response = await client.get(url, params=params)
        except httpx.HTTPError as exc:
            if attempt + 1 == attempts:
                raise ProviderError("Provider request failed") from exc
            await asyncio.sleep(min(0.25 * (2 ** attempt), 1.0))
            continue
        if response.status_code == 429 or response.status_code >= 500:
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


class WikimediaCommonsAdapter:
    endpoint = "https://commons.wikimedia.org/w/api.php"

    async def search(self, query: str, *, page_size: int = 10, pages: int = 1,
                     client: httpx.AsyncClient | None = None) -> list[ProviderAsset]:
        page_size = max(1, min(page_size, MAX_PAGE_SIZE))
        pages = max(1, min(pages, MAX_PAGES))
        own_client = client is None
        client = client or httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=3.0), follow_redirects=False, headers=DEFAULT_HEADERS)
        assets: list[ProviderAsset] = []
        continuation: dict[str, Any] = {}
        try:
            for _ in range(pages):
                payload = await _request_json(client, self.endpoint, {
                    "action": "query", "format": "json", "generator": "search",
                    "gsrsearch": query.strip(), "gsrnamespace": 6, "gsrlimit": page_size,
                    "prop": "imageinfo|info", "iiprop": "url|mime|size|extmetadata",
                    "inprop": "url", "formatversion": 2, **continuation,
                })
                for page in payload.get("query", {}).get("pages", []):
                    info = (page.get("imageinfo") or [{}])[0]
                    extra = info.get("extmetadata") or {}
                    license_name = _text((extra.get("LicenseShortName") or {}).get("value"))
                    metadata = {
                        "provider": "wikimedia_commons", "source_id": str(page.get("pageid", "")),
                        "source_url": _text(page.get("fullurl")), "image_url": _text(info.get("url")),
                        "creator": _text((extra.get("Artist") or {}).get("value")),
                        "license_name": normalize_license(license_name),
                        "license_version": _license_version(normalize_license(license_name) or ""),
                        "license_url": _text((extra.get("LicenseUrl") or {}).get("value")) or "https://creativecommons.org/public-domain/",
                        "attribution": _text((extra.get("Credit") or {}).get("value")),
                        "metadata_snapshot": page,
                    }
                    if metadata["source_url"] and metadata["image_url"] and _accepted(metadata):
                        assets.append(ProviderAsset(**metadata))
                continuation = payload.get("continue") or {}
                if not continuation:
                    break
        finally:
            if own_client:
                await client.aclose()
        return assets


class OpenverseAdapter:
    endpoint = "https://api.openverse.org/v1/images/"

    async def search(self, query: str, *, page_size: int = 10, pages: int = 1,
                     client: httpx.AsyncClient | None = None) -> list[ProviderAsset]:
        page_size = max(1, min(page_size, MAX_PAGE_SIZE))
        pages = max(1, min(pages, MAX_PAGES))
        own_client = client is None
        client = client or httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=3.0), follow_redirects=False, headers=DEFAULT_HEADERS)
        assets: list[ProviderAsset] = []
        try:
            for page in range(1, pages + 1):
                payload = await _request_json(client, self.endpoint, {
                    "q": query.strip(), "page": page, "page_size": page_size,
                    "license": "cc0,pdm",
                })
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
