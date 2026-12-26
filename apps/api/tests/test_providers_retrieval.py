import asyncio
import io
from datetime import date
from uuid import UUID

import httpx
import pytest
from PIL import Image

from app.data.licenses import AssetManifest, collection_license_decision
from app.data.providers import OpenverseAdapter, ProviderError, SmithsonianAdapter, WikimediaCommonsAdapter
from app.data.retrieval import retrieve_image, retrieve_to_private_storage, write_manifest
from app.data import providers
from app.data import retrieval


@pytest.fixture(autouse=True)
def reset_provider_cooldowns():
    # Cooldowns are intentionally shared by the worker process. Mocked provider
    # tests need a clean process-level state so one 429 test cannot poison peers.
    providers._HOST_LAST_REQUEST_AT.clear()
    providers._HOST_COOLDOWN_UNTIL.clear()
    yield
    providers._HOST_LAST_REQUEST_AT.clear()
    providers._HOST_COOLDOWN_UNTIL.clear()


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


def test_smithsonian_accepts_only_media_level_cc0_and_preserves_provenance():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "api.si.edu"
        assert request.headers["x-api-key"] == "server-only-key"
        assert "api_key" not in request.url.params
        return httpx.Response(200, json={"response": {"rows": [
            {"id": "cc0-record", "url": "https://www.si.edu/object/cc0-record", "online_media": {"media": [
                {"content": "https://ids.si.edu/image.jpg", "type": "image/jpeg", "rights": "CC0 1.0"}
            ]}},
            {"id": "restricted-record", "url": "https://www.si.edu/object/restricted-record", "rights": "CC0", "online_media": {"media": [
                {"content": "https://ids.si.edu/restricted.jpg", "type": "image/jpeg", "rights": "Usage conditions apply"}
            ]}},
            {"id": "ambiguous-record", "url": "https://www.si.edu/object/ambiguous-record", "online_media": {"media": [
                {"content": "https://ids.si.edu/ambiguous.jpg", "type": "image/jpeg", "rights": "No known copyright restriction"}
            ]}},
        ]}})

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await SmithsonianAdapter(api_key="server-only-key").search("similar specimen", page_size=20, client=client)

    assets = asyncio.run(run())
    assert len(assets) == 1
    assert assets[0].provider == "smithsonian_open_access"
    assert assets[0].source_id == "cc0-record"
    assert assets[0].license_name == "cc0"
    assert assets[0].metadata_snapshot["rights_statement"] == "CC0 1.0"


def test_smithsonian_missing_credentials_fail_closed_without_startup_dependency():
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda _: httpx.Response(500))) as client:
            await SmithsonianAdapter(api_key="").search("specimen", client=client)

    try:
        asyncio.run(run())
    except ProviderError as exc:
        assert str(exc) == "Smithsonian credentials are not configured"
    else:
        raise AssertionError("missing Smithsonian credentials were accepted")


def test_smithsonian_rate_limit_honors_retry_after():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"retry-after": "60"})

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            try:
                await SmithsonianAdapter(api_key="server-only-key").search("specimen", client=client)
            except ProviderError as exc:
                assert "retry after 60s" in str(exc)
                return
        raise AssertionError("rate limit was not raised")

    asyncio.run(run())


def test_smithsonian_invalid_credentials_return_sanitized_error():
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda _: httpx.Response(403))) as client:
            try:
                await SmithsonianAdapter(api_key="invalid-key").search("specimen", client=client)
            except ProviderError as exc:
                assert str(exc) == "Provider rejected request (403)"
                return
        raise AssertionError("invalid credentials were accepted")

    asyncio.run(run())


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


def test_provider_rate_limit_honors_retry_after_without_burning_budget():
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(429, headers={"retry-after": "120"})

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            try:
                await OpenverseAdapter().search("cat", client=client)
            except ProviderError as exc:
                assert str(exc) == "Provider rate limited; retry after 120s"
                return
        raise AssertionError("provider rate limit was not raised")

    asyncio.run(run())
    assert calls == 1


def test_openverse_credentials_cache_server_token_and_keep_it_out_of_search_payloads():
    calls = {"token": 0, "search": 0}
    seen_auth: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/auth_tokens/token/"):
            calls["token"] += 1
            assert request.method == "POST"
            assert request.headers["content-type"].startswith("application/x-www-form-urlencoded")
            assert b"client_secret" in request.content
            return httpx.Response(200, json={"access_token": "server-only-token", "expires_in": 3600})
        calls["search"] += 1
        seen_auth.append(request.headers.get("authorization"))
        return httpx.Response(200, json={"results": []})

    async def run():
        adapter = OpenverseAdapter(client_id="client-id", client_secret="client-secret")
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            await adapter.search("apple", client=client)
            await adapter.search("banana", client=client)

    asyncio.run(run())
    assert calls == {"token": 1, "search": 2}
    assert seen_auth == ["Bearer server-only-token", "Bearer server-only-token"]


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


def test_image_retrieval_retries_bounded_provider_throttling(monkeypatch):
    image = _jpeg()
    monkeypatch.setattr(retrieval, "safe_resolve", lambda host: ["93.184.216.34"])
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls < 3:
            return httpx.Response(429)
        return httpx.Response(200, headers={"content-type": "image/jpeg"}, content=image)

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await retrieve_image("https://example.org/image.jpg", client=client)

    data, content_type = asyncio.run(run())
    assert calls == 3
    assert content_type == "image/jpeg"
    assert data == image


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
