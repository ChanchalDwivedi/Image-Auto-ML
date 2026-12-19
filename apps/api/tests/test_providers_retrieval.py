import asyncio
import io
from datetime import date
from uuid import UUID

import httpx
from PIL import Image

from app.data.licenses import AssetManifest, collection_license_decision
from app.data.providers import OpenverseAdapter, ProviderError, WikimediaCommonsAdapter
from app.data.retrieval import retrieve_image, retrieve_to_private_storage, write_manifest
from app.data import retrieval


def _jpeg() -> bytes:
    output = io.BytesIO()
    Image.new("RGB", (8, 8), (20, 40, 60)).save(output, format="JPEG")
    return output.getvalue()


def test_collection_gate_keeps_cc_by_disabled():
    assert collection_license_decision("CC0") == "allow"
    assert collection_license_decision("CC BY 4.0") == "review"


def test_openverse_normalizes_only_permitted_metadata_and_bounds_page_size():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url)
        return httpx.Response(200, json={"results": [
            {"id": "ok", "url": "https://images.example.org/cat.jpg", "foreign_landing_url": "https://example.org/cat",
             "creator": "Creator", "license": "cc0", "license_version": "1.0", "license_url": "https://creativecommons.org/publicdomain/zero/1.0/", "attribution": "Creator"},
            {"id": "review", "url": "https://images.example.org/review.jpg", "foreign_landing_url": "https://example.org/review",
             "license": "by", "license_version": "4.0", "license_url": "https://creativecommons.org/licenses/by/4.0/"},
        ]})

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
                return await OpenverseAdapter().search("cats", page_size=999, pages=1, client=client)

    assets = asyncio.run(run())
    assert len(assets) == 1 and assets[0].source_id == "ok"
    assert seen[0].params["page_size"] == "20"


def test_wikimedia_normalizes_cc0_metadata():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"query": {"pages": [{
            "pageid": 17, "fullurl": "https://commons.wikimedia.org/wiki/File:Cat.jpg",
            "imageinfo": [{"url": "https://upload.wikimedia.org/cat.jpg", "extmetadata": {
                "LicenseShortName": {"value": "CC0"}, "Artist": {"value": "A"},
                "LicenseUrl": {"value": "https://creativecommons.org/publicdomain/zero/1.0/"},
            }}],
        }]}})

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await WikimediaCommonsAdapter().search("cat", client=client)

    assets = asyncio.run(run())
    assert assets[0].provider == "wikimedia_commons"
    assert assets[0].source_id == "17"
    assert assets[0].creator == "A"


def test_provider_retry_is_bounded():
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(503)

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            try:
                await OpenverseAdapter().search("cat", client=client)
            except ProviderError:
                return
        raise AssertionError("provider error was not raised")

    asyncio.run(run())
    assert calls == 3


def test_secure_retrieval_redirect_signature_manifest_and_cleanup(tmp_path, monkeypatch):
    image = _jpeg()
    monkeypatch.setattr(retrieval, "safe_resolve", lambda host: ["93.184.216.34"])

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/start":
            return httpx.Response(302, headers={"location": "/image.jpg"})
        return httpx.Response(200, headers={"content-type": "image/jpeg", "content-length": str(len(image))}, content=image)

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            downloaded = await retrieve_to_private_storage(
                "https://example.org/start", project_id=UUID("11111111-1111-4111-8111-111111111111"),
                job_id=UUID("22222222-2222-4222-8222-222222222222"), root=tmp_path, client=client)
            manifest = AssetManifest("openverse", "https://example.org/source", "https://example.org/image.jpg",
                                     "Creator", "cc0", "https://creativecommons.org/publicdomain/zero/1.0/",
                                     date.today(), "cat", downloaded.checksum_sha256, "Creator", "1.0", {"id": "x"})
            return downloaded, write_manifest(manifest, project_id=UUID("11111111-1111-4111-8111-111111111111"), root=tmp_path)

    downloaded, manifest_path = asyncio.run(run())
    assert downloaded.width == 8 and downloaded.height == 8 and downloaded.path.is_file()
    assert manifest_path.is_file()
    downloaded.path.unlink()


def test_private_url_is_rejected_before_transport():
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda _: httpx.Response(200))) as client:
            await retrieve_image("https://127.0.0.1/image.jpg", client=client)

    try:
        asyncio.run(run())
    except Exception as exc:
        assert "private" in str(exc).casefold() or "special" in str(exc).casefold()
    else:
        raise AssertionError("private URL was accepted")
