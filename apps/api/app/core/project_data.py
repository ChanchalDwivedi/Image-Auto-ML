"""Read-only project queries. The verified subject is the sole ownership input."""

from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import text

from app.core.config import Settings
from app.core.database import user_connection


_SORT = {"created_at": "p.created_at", "updated_at": "p.updated_at", "name": "p.name", "status": "p.status"}
_BASE = """
    SELECT p.id, p.name, p.status, p.created_at, p.updated_at,
           p.selected_architectures AS architectures,
           (SELECT count(*) FROM public.project_classes c WHERE c.project_id = p.id) AS class_count
    FROM public.projects p
"""
_DETAIL = """
    SELECT p.id, p.name, p.status, p.created_at, p.updated_at,
           p.revision, p.input_version, p.wizard_step, p.selected_architectures AS architectures,
           (SELECT count(*) FROM public.project_classes c WHERE c.project_id = p.id) AS class_count
    FROM public.projects p
"""


def list_own_projects(settings: Settings, user_id: UUID, *, search: str, status: str | None,
                      sort: str, order: str, page: int, page_size: int) -> dict[str, object]:
    # Sort fragments come only from the fixed allowlist; all user data is bound.
    ordering = _SORT[sort]
    direction = "ASC" if order == "asc" else "DESC"
    where = "p.owner_id = :user_id AND p.deleted_at IS NULL"
    params = {"user_id": user_id, "limit": page_size, "offset": (page - 1) * page_size}
    if status is not None:
        where += " AND p.status = :status"
        params["status"] = status
    if search:
        where += " AND position(lower(:search) in lower(p.name)) > 0"
        params["search"] = search
    with user_connection(settings, user_id) as connection:
        total = connection.execute(text(f"SELECT count(*) FROM public.projects p WHERE {where}"), params).scalar_one()
        rows = connection.execute(text(f"{_BASE} WHERE {where} ORDER BY {ordering} {direction}, p.id ASC LIMIT :limit OFFSET :offset"), params).mappings().all()
    return {"items": [dict(row) for row in rows], "total": total, "page": page, "page_size": page_size}


def read_own_project(settings: Settings, user_id: UUID, project_id: UUID) -> dict[str, object]:
    with user_connection(settings, user_id) as connection:
        project = connection.execute(text(f"{_DETAIL} WHERE p.id = :project_id AND p.owner_id = :user_id AND p.deleted_at IS NULL"),
                                     {"project_id": project_id, "user_id": user_id}).mappings().one_or_none()
        if project is None:
            raise HTTPException(status_code=404, detail="Project not found")
        classes = connection.execute(text("SELECT id, name, description FROM public.project_classes WHERE project_id = :project_id ORDER BY created_at, id"),
                                     {"project_id": project_id}).mappings().all()
    return {**dict(project), "classes": [dict(row) for row in classes]}


def dashboard_summary(settings: Settings, user_id: UUID) -> dict[str, object]:
    with user_connection(settings, user_id) as connection:
        counts = connection.execute(text("""
            SELECT count(*) AS project_count,
                   count(*) FILTER (WHERE status IN ('queued', 'processing')) AS processing_count,
                   count(*) FILTER (WHERE status = 'completed') AS completed_count
            FROM public.projects WHERE owner_id = :user_id AND deleted_at IS NULL
        """), {"user_id": user_id}).mappings().one()
        recent = connection.execute(text(f"{_BASE} WHERE p.owner_id = :user_id AND p.deleted_at IS NULL ORDER BY p.updated_at DESC, p.id ASC LIMIT 5"),
                                    {"user_id": user_id}).mappings().all()
    return {**dict(counts), "model_count": None, "recent_projects": [dict(row) for row in recent]}
