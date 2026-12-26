"""Bounded, private image retrieval for normalized provider assets."""

from __future__ import annotations

import json
import asyncio
import uuid
from dataclasses import asdict, dataclass
from io import BytesIO
from pathlib import Path
from urllib.parse import urljoin

import httpx
from PIL import Image, ImageFile

from app.core.storage import job_temp_root, private_child, project_storage_root
from app.core.pipeline_settings import (
    IMAGE_FETCH_ATTEMPTS,
    MAX_IMAGE_DOWNLOAD_BYTES,
    MAX_IMAGE_PIXELS,
    MAX_IMAGE_RATE_LIMIT_COOLDOWN_SECONDS,
    MAX_IMAGE_REDIRECTS,
)
from app.data.licenses import AssetManifest
from app.data.providers import acquire_provider_slot, defer_provider_host, provider_cooldown_remaining, retry_after_seconds
from app.data.security import validate_download_headers, validate_image_signature
from app.data.ssrf import safe_resolve, sha256_hex, validate_remote_url, validate_resolved_addresses


MAX_DOWNLOAD_BYTES = MAX_IMAGE_DOWNLOAD_BYTES
MAX_PIXELS = MAX_IMAGE_PIXELS
MAX_REDIRECTS = MAX_IMAGE_REDIRECTS
MAX_RATE_LIMIT_COOLDOWN_SECONDS = MAX_IMAGE_RATE_LIMIT_COOLDOWN_SECONDS
DEFAULT_HEADERS = {
    "User-Agent": "CLASVIORA-AI-dataset-engine/0.3 (+https://github.com/ChanchalDwivedi/Image-Auto-ML)",
    "Accept": "image/avif,image/webp,image/apng,image/jpeg,image/png,image/*;q=0.8",
    "Accept-Encoding": "gzip",
}
Image.MAX_IMAGE_PIXELS = MAX_PIXELS
ImageFile.LOAD_TRUNCATED_IMAGES = False


@dataclass(frozen=True)
class DownloadedImage:
    path: Path
    checksum_sha256: str
    content_type: str
    width: int
    height: int
    size_bytes: int


async def _fetch_once(client: httpx.AsyncClient, url: str) -> tuple[bytes | None, str | None, str | None]:
    validated = validate_remote_url(url)
    host = httpx.URL(validated).host
    if not host:
        raise ValueError("Image URL has no host")
    validate_resolved_addresses(safe_resolve(host))
    for attempt in range(IMAGE_FETCH_ATTEMPTS):
        cooldown = provider_cooldown_remaining(validated)
        if cooldown > MAX_RATE_LIMIT_COOLDOWN_SECONDS:
            raise ValueError("Image source is rate limited; retry later")
        try:
            await acquire_provider_slot(validated)
            response = await client.get(validated, follow_redirects=False)
        except httpx.HTTPError as exc:
            if attempt + 1 == IMAGE_FETCH_ATTEMPTS:
                raise ValueError("Image retrieval failed") from exc
            await asyncio.sleep(min(0.25 * (2 ** attempt), 1.0))
            continue
        if response.status_code == 429:
            retry_after = retry_after_seconds(response.headers.get("retry-after"))
            delay = retry_after if retry_after is not None else min(5 * (2 ** attempt), 60)
            defer_provider_host(validated, delay)
            if attempt + 1 == IMAGE_FETCH_ATTEMPTS:
                raise ValueError("Image source is rate limited; retry later")
            if delay > MAX_RATE_LIMIT_COOLDOWN_SECONDS:
                raise ValueError("Image source is rate limited; retry later")
            continue
        if response.status_code >= 500:
            if attempt + 1 == IMAGE_FETCH_ATTEMPTS:
                raise ValueError("Image provider rejected the image request")
            await asyncio.sleep(min(0.25 * (2 ** attempt), 1.0))
            continue
        break
    if 300 <= response.status_code < 400:
        location = response.headers.get("location")
        if not location:
            raise ValueError("Redirect did not provide a location")
        return None, None, urljoin(validated, location)
    if response.status_code >= 400:
        raise ValueError("Image provider rejected the image request")
    content_type = response.headers.get("content-type", "").split(";", 1)[0].strip().casefold()
    raw_length = response.headers.get("content-length")
    validate_download_headers(content_type=content_type, content_length=int(raw_length) if raw_length else None,
                              max_bytes=MAX_DOWNLOAD_BYTES)
    data = response.content
    if len(data) > MAX_DOWNLOAD_BYTES or not validate_image_signature(data[:16]):
        raise ValueError("Response is not a supported image")
    try:
        with Image.open(BytesIO(data)) as image:
            image.verify()
        with Image.open(BytesIO(data)) as image:
            width, height = image.size
            if width < 1 or height < 1 or width * height > MAX_PIXELS:
                raise ValueError("Image dimensions exceed the configured limit")
    except (OSError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ValueError("Image failed validation") from exc
    return data, content_type, None


async def retrieve_image(url: str, *, client: httpx.AsyncClient | None = None) -> tuple[bytes, str]:
    own_client = client is None
    client = client or httpx.AsyncClient(timeout=httpx.Timeout(15.0, connect=4.0), follow_redirects=False, headers=DEFAULT_HEADERS)
    try:
        current = url
        for _ in range(MAX_REDIRECTS + 1):
            data, content_type, redirect = await _fetch_once(client, current)
            if data is not None and content_type is not None:
                return data, content_type
            current = redirect or ""
        raise ValueError("Too many image redirects")
    finally:
        if own_client:
            await client.aclose()


async def retrieve_to_private_storage(url: str, *, project_id, job_id, root: Path | None = None,
                                     client: httpx.AsyncClient | None = None) -> DownloadedImage:
    data, content_type = await retrieve_image(url, client=client)
    destination = job_temp_root(project_id, job_id, root=root)
    destination.mkdir(parents=True, exist_ok=True)
    path = private_child(destination, f"{uuid.uuid4().hex}.image")
    try:
        path.write_bytes(data)
        with Image.open(path) as image:
            width, height = image.size
        return DownloadedImage(path, sha256_hex(data), content_type, width, height, len(data))
    except Exception:
        path.unlink(missing_ok=True)
        raise


def write_manifest(manifest: AssetManifest, *, project_id, root: Path | None = None) -> Path:
    destination = project_storage_root(project_id, root=root) / "manifests"
    destination.mkdir(parents=True, exist_ok=True)
    path = private_child(destination, f"{uuid.uuid4().hex}.json")
    path.write_text(json.dumps(asdict(manifest), default=str, sort_keys=True), encoding="utf-8")
    return path
