"""Assistant route wiring and safe provider failure contracts."""

from app.api.v1.assistant import router


def test_authenticated_assistant_routes_are_mounted():
    paths = {(route.path, tuple(sorted(route.methods or set()))) for route in router.routes}
    assert ("/api/v1/assistant/messages", ("POST",)) in paths
    assert ("/api/v1/assistant/sessions", ("GET",)) in paths
    assert any(path == "/api/v1/assistant/sessions/{session_id}" and "GET" in methods for path, methods in paths)
    assert any(path == "/api/v1/assistant/sessions/{session_id}" and "DELETE" in methods for path, methods in paths)
