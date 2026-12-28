"""Read-only overview; the database function checks the role under RLS bypass."""

import logging
import os
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import text

from app.core.config import Settings
from app.core.database import user_connection
from app.core.retention import ASSISTANT_HISTORY_DAYS, MODEL_ARTIFACT_DAYS, RAW_DATASET_DAYS

logger = logging.getLogger(__name__)


def read_admin_overview(settings: Settings, user_id: UUID) -> dict[str, object]:
    with user_connection(settings, user_id) as connection:
        # This bounds aggregate scans even if the database grows substantially.
        connection.execute(text("SET LOCAL statement_timeout = '2000ms'"))
        row = connection.execute(text("SELECT * FROM public.admin_overview_counts()")) \
            .mappings().one_or_none()
    if row is None:
        raise HTTPException(status_code=403, detail="Admin access required")
    overview = {**dict(row)}
    if "queue_depth" not in overview:
        return {**overview, "worker_available": None}
    try:
        from app.worker.celery_app import celery_app
        overview["worker_available"] = bool(celery_app and celery_app.control.inspect(timeout=1).ping())
    except Exception:
        overview["worker_available"] = False
    overview["provider_configured"] = bool(os.getenv("GEMINI_API_KEY") and os.getenv("GEMINI_MODEL"))
    alerts: list[str] = []
    if overview.get("queue_depth", 0) and not overview["worker_available"]:
        alerts.append("Queued jobs are waiting for an available worker.")
    if overview.get("retention_due_count", 0):
        alerts.append("Resources are due for retention cleanup.")
    if not overview["provider_configured"]:
        alerts.append("The analysis provider is not configured.")
    overview["alerts"] = alerts
    return overview


def read_admin_users(settings: Settings, user_id: UUID, *, search: str, role: str | None, page: int, page_size: int) -> dict[str, object]:
    with user_connection(settings, user_id) as connection:
        connection.execute(text("SET LOCAL statement_timeout = '2000ms'"))
        result = connection.execute(
            text("SELECT public.admin_users_list(:owner_id, :search, :role, :page, :page_size)"),
            {"owner_id": settings.admin_owner_user_id, "search": search, "role": role,
             "page": page, "page_size": page_size},
        ).scalar_one_or_none()
    if result is None:
        raise HTTPException(status_code=403, detail="Admin access required")
    # The owner is configured separately from the admin role. PostgreSQL's
    # `(user_id = NULL)` comparison yields NULL until that configuration exists,
    # while the API contract and UI need a concrete boolean for every account.
    normalized = dict(result)
    users = normalized.get("users")
    if isinstance(users, list):
        normalized["users"] = [
            {**user, "is_owner": user.get("is_owner") is True} if isinstance(user, dict) else user
            for user in users
        ]
    normalized["can_manage_roles"] = (
        settings.admin_owner_user_id is not None
        and user_id == settings.admin_owner_user_id
        and normalized.get("owner_configured") is True
    )
    return normalized


def change_admin_user_role(settings: Settings, actor_id: UUID, target_id: UUID, *, role: str, confirmation: str) -> dict[str, object]:
    if settings.admin_owner_user_id is None:
        logger.warning("Admin role change denied category=owner_not_configured")
        raise HTTPException(status_code=503, detail="Administrator role management is unavailable")
    if actor_id != settings.admin_owner_user_id:
        logger.warning("Admin role change denied category=owner_required")
        raise HTTPException(status_code=403, detail="Only the website owner can manage administrator permissions")
    with user_connection(settings, actor_id, write=True) as connection:
        connection.execute(text("SET LOCAL statement_timeout = '2000ms'"))
        connection.execute(
            text("SELECT set_config('app.admin_owner_user_id', :owner_id, true)"),
            {"owner_id": str(settings.admin_owner_user_id)},
        )
        result = connection.execute(
            text("SELECT public.admin_set_user_role(:target_id, :role, :confirmation)"),
            {"target_id": target_id, "role": role, "confirmation": confirmation},
        ).scalar_one_or_none()
    if result is None:
        raise HTTPException(status_code=503, detail="Admin operation unavailable")
    status = result.get("status")
    if status == "forbidden":
        logger.warning("Admin role change denied category=database_authorization")
        raise HTTPException(status_code=403, detail="Only the website owner can manage administrator permissions")
    if status == "target_not_found":
        raise HTTPException(status_code=404, detail="User not found")
    if status == "confirmation_required":
        raise HTTPException(status_code=422, detail="Confirmation did not match the requested role change")
    if status == "owner_not_configured":
        raise HTTPException(status_code=503, detail="Administrator role management is unavailable")
    if status == "owner_required":
        logger.warning("Admin role change denied category=database_authorization")
        raise HTTPException(status_code=403, detail="Only the website owner can manage administrator permissions")
    if status in {"owner_protected", "self_change_blocked", "last_admin_protected"}:
        raise HTTPException(status_code=409, detail="This administrator role cannot be changed")
    if status not in {"updated", "unchanged"}:
        raise HTTPException(status_code=422, detail="The requested role change is invalid")
    return {"user_id": target_id, "role": result["role"]}


def read_admin_module(
    settings: Settings,
    user_id: UUID,
    module: str,
    *,
    search: str,
    status: str | None,
    page: int,
    page_size: int,
) -> dict[str, object]:
    if module in {"projects", "jobs", "analytics", "feedback", "logs"}:
        with user_connection(settings, user_id) as connection:
            connection.execute(text("SET LOCAL statement_timeout = '3000ms'"))
            result = connection.execute(
                text("SELECT public.admin_module_data(:module, :search, :status, :page, :page_size)"),
                {"module": module, "search": search, "status": status, "page": page, "page_size": page_size},
            ).scalar_one_or_none()
        if result is None:
            raise HTTPException(status_code=403, detail="Admin access required")
        if result.get("status") in {"invalid_filter", "invalid_request"}:
            raise HTTPException(status_code=422, detail="Invalid admin module filter")
        return result

    with user_connection(settings, user_id) as connection:
        connection.execute(text("SET LOCAL statement_timeout = '2000ms'"))
        runtime_result = connection.execute(
            text("SELECT public.admin_runtime_module_read(:module, :owner_id)"),
            {"module": module, "owner_id": settings.admin_owner_user_id},
        ).scalar_one_or_none()
    if runtime_result is None:
        raise HTTPException(status_code=403, detail="Admin access required")
    if runtime_result.get("status") == "invalid_module":
        raise HTTPException(status_code=404, detail="Admin module not found")
    if module == "resources":
        overview = read_admin_overview(settings, user_id)
        return {
            "worker_available": overview.get("worker_available"),
            "tracked_artifact_storage_bytes": overview.get("storage_bytes", 0),
            "cpu_utilization_percent": None,
            "gpu_utilization_percent": None,
            "memory_bytes": None,
            "disk_capacity_bytes": None,
            "unavailable_metrics": ["CPU", "GPU", "RAM", "worker disk capacity"],
            "message": "The current worker does not publish host resource telemetry.",
        }
    if module == "providers":
        return {
            "providers": [{
                "name": "Gemini",
                "model": os.getenv("GEMINI_MODEL") or None,
                "configured": bool(os.getenv("GEMINI_API_KEY") and os.getenv("GEMINI_MODEL")),
                "availability": "not_probed",
                "usage_tracking": "unavailable",
                "cost_tracking": "unavailable",
            }],
            "message": "The platform does not persist provider usage, rate-limit, or cost records.",
        }
    if module == "settings":
        try:
            from app.worker.celery_app import celery_app
            concurrency = celery_app.conf.worker_concurrency if celery_app else None
        except Exception:
            concurrency = None
        return {
            "editable": False,
            "source": "Current application defaults and server environment",
            "owner_configured": runtime_result["owner_configured"],
            "gemini_model": os.getenv("GEMINI_MODEL") or None,
            "worker_concurrency": concurrency,
            "retention_days": {
                "raw_datasets": RAW_DATASET_DAYS,
                "model_artifacts": MODEL_ARTIFACT_DAYS,
                "assistant_history": ASSISTANT_HISTORY_DAYS,
            },
            "maintenance_mode": "not_configured",
            "message": "Persistent admin-editable global overrides are not implemented yet.",
        }
    raise HTTPException(status_code=404, detail="Admin module not found")


def update_admin_feedback(settings: Settings, actor_id: UUID, feedback_id: UUID, *, status: str, category: str, admin_note: str) -> dict[str, object]:
    with user_connection(settings, actor_id, write=True) as connection:
        connection.execute(text("SET LOCAL statement_timeout = '2000ms'"))
        result = connection.execute(
            text("SELECT public.admin_update_feedback(:feedback_id, :status, :category, :admin_note)"),
            {"feedback_id": feedback_id, "status": status, "category": category, "admin_note": admin_note},
        ).scalar_one_or_none()
    if result is None:
        raise HTTPException(status_code=503, detail="Admin operation unavailable")
    result_status = result.get("status")
    if result_status == "forbidden":
        raise HTTPException(status_code=403, detail="Admin access required")
    if result_status == "not_found":
        raise HTTPException(status_code=404, detail="Feedback item not found")
    if result_status != "updated":
        raise HTTPException(status_code=422, detail="Invalid feedback update")
    return result
