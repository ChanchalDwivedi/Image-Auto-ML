"""FastAPI entrypoint."""

from fastapi import FastAPI, Request
from starlette.middleware.trustedhost import TrustedHostMiddleware
from uuid import uuid4
import re

from app.core.config import get_settings, load_dotenv
from app.core.logging_config import audit_event, configure_logging
from app.core.request_limits import RequestLimitMiddleware

# Processing imports the Celery app at module load time. Load the API's local
# environment first so VALKEY_URL is available before that router is imported.
load_dotenv()
configure_logging()

from app.api.v1.profile import router as profile_router
from app.api.v1.projects import router as projects_router
from app.api.v1.processing import router as processing_router
from app.api.v1.evaluation import router as evaluation_router
from app.api.v1.model_dashboard import router as model_dashboard_router
from app.api.v1.exports import router as exports_router
from app.api.v1.playground import router as playground_router
from app.api.v1.lifecycle import router as lifecycle_router
from app.api.v1.preferences import router as preferences_router
from app.api.v1.notifications import router as notifications_router
from app.api.v1.admin import router as admin_router
from app.api.v1.assistant import router as assistant_router
from app.api.v1.account import router as account_router
from app.api.v1.privacy import router as privacy_router
from app.api.v1.internal_auth import router as internal_auth_router
from app.api.v1.auth_context import router as auth_context_router
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(get_settings().allowed_hosts))
app.add_middleware(RequestLimitMiddleware)
app.include_router(profile_router)
app.include_router(projects_router)
app.include_router(processing_router)
app.include_router(evaluation_router)
app.include_router(model_dashboard_router)
app.include_router(exports_router)
app.include_router(playground_router)
app.include_router(lifecycle_router)
app.include_router(preferences_router)
app.include_router(notifications_router)
app.include_router(admin_router)
app.include_router(assistant_router)
app.include_router(account_router)
app.include_router(privacy_router)
app.include_router(internal_auth_router)
app.include_router(auth_context_router)


@app.middleware("http")
async def correlated_audit_logging(request: Request, call_next):
    supplied = request.headers.get("x-request-correlation", "")
    correlation_id = supplied if re.fullmatch(r"[A-Za-z0-9_-]{1,64}", supplied) else uuid4().hex
    request.state.correlation_id = correlation_id
    response = await call_next(request)
    response.headers["X-Request-Correlation"] = correlation_id
    if request.url.path.startswith("/api/") and request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        # Path only: request bodies, query parameters and headers are never logged.
        resource_id = next((value for key, value in request.path_params.items()
                            if key.endswith("_id") or key == "id"), "unresolved")
        actor = getattr(request.state, "user_id", None)
        audit_event(actor_id=str(actor) if actor else None,
                    action=f"data.{request.method.lower()}", resource_id=str(resource_id),
                    correlation_id=correlation_id)
    return response


@app.middleware("http")
async def add_response_security_headers(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/v1/"):
        response.headers["Cache-Control"] = "private, no-store"
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


@app.get("/health", include_in_schema=False)
def health() -> dict[str, str]:
    return {"status": "ok"}
