"""FastAPI entrypoint."""

from fastapi import FastAPI, Request
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.core.config import get_settings, load_dotenv

# Processing imports the Celery app at module load time. Load the API's local
# environment first so VALKEY_URL is available before that router is imported.
load_dotenv()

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
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(get_settings().allowed_hosts))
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


@app.middleware("http")
async def prevent_private_api_cache(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/v1/"):
        response.headers["Cache-Control"] = "private, no-store"
    return response


@app.get("/health", include_in_schema=False)
def health() -> dict[str, str]:
    return {"status": "ok"}
