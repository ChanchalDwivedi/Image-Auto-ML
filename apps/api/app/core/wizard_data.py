"""Transactional, owner-scoped draft and analysis persistence."""

import hashlib
import json
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import text

from app.core.config import Settings
from app.core.database import user_connection
from app.schemas.analysis import AnalysisResult
from app.schemas.projects import DraftInputs, DraftPatch


def _fingerprint(name: str, classes: list[dict[str, str]]) -> str:
    canonical = json.dumps({"name": name, "classes": classes}, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _classes(connection, project_id: UUID) -> list[dict[str, object]]:
    rows = connection.execute(text("""
        SELECT id, name, description FROM public.project_classes
        WHERE project_id = :project_id ORDER BY position
    """), {"project_id": project_id}).mappings().all()
    return [dict(row) for row in rows]


def _inputs(classes: list[dict[str, object]]) -> list[dict[str, str]]:
    return [{"name": str(item["name"]), "description": str(item["description"])} for item in classes]


def create_draft(settings: Settings, user_id: UUID, inputs: DraftInputs) -> UUID:
    with user_connection(settings, user_id, write=True) as connection:
        project_id = connection.execute(text("""
            INSERT INTO public.projects (owner_id, name) VALUES (:owner_id, :name) RETURNING id
        """), {"owner_id": user_id, "name": inputs.name}).scalar_one()
        connection.execute(text("""
            INSERT INTO public.project_classes (project_id, position, name, description)
            VALUES (:project_id, :position, :name, :description)
        """), [{"project_id": project_id, "position": index, "name": item.name, "description": item.description}
               for index, item in enumerate(inputs.classes)])
    return project_id


def read_draft(settings: Settings, user_id: UUID, project_id: UUID) -> dict[str, object]:
    with user_connection(settings, user_id) as connection:
        row = connection.execute(text("""
            SELECT id, name, status, created_at, updated_at, revision, input_version, wizard_step,
                   selected_architectures AS architectures
            FROM public.projects WHERE id = :project_id AND owner_id = :user_id
        """), {"project_id": project_id, "user_id": user_id}).mappings().one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Project not found")
        if row["status"] != "draft":
            raise HTTPException(status_code=404, detail="Draft not found")
        classes = _classes(connection, project_id)
        analysis = connection.execute(text("""
            SELECT id, input_version, fingerprint, model, result, confirmed_at
            FROM public.project_analyses
            WHERE project_id = :project_id AND input_version = :input_version
        """), {"project_id": project_id, "input_version": row["input_version"]}).mappings().one_or_none()
    result = dict(row)
    result.update(class_count=len(classes), classes=classes, completed_models=None, progress_percent=None)
    current_fingerprint = _fingerprint(str(row["name"]), _inputs(classes))
    result["analysis"] = dict(analysis) if analysis and analysis["fingerprint"] == current_fingerprint else None
    return result


def update_draft(settings: Settings, user_id: UUID, project_id: UUID, patch: DraftPatch) -> None:
    with user_connection(settings, user_id, write=True) as connection:
        row = connection.execute(text("""
            SELECT name, status, revision, input_version, wizard_step, selected_architectures
            FROM public.projects WHERE id = :project_id AND owner_id = :user_id FOR UPDATE
        """), {"project_id": project_id, "user_id": user_id}).mappings().one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Project not found")
        if row["status"] != "draft":
            raise HTTPException(status_code=409, detail="Only draft projects can be edited")
        if row["revision"] != patch.expected_revision:
            raise HTTPException(status_code=409, detail="Draft changed elsewhere. Reload before saving")
        current_classes = _inputs(_classes(connection, project_id))
        next_name = patch.name if patch.name is not None else row["name"]
        next_classes = [item.model_dump() for item in patch.classes] if patch.classes is not None else current_classes
        inputs_changed = next_name != row["name"] or next_classes != current_classes
        next_architectures = ([] if inputs_changed else (patch.selected_architectures if patch.selected_architectures is not None else row["selected_architectures"]))
        next_wizard_step = patch.wizard_step if patch.wizard_step is not None else row["wizard_step"]
        changed = inputs_changed or list(next_architectures) != list(row["selected_architectures"]) or next_wizard_step != row["wizard_step"]
        if not changed:
            return
        if inputs_changed:
            connection.execute(text("DELETE FROM public.project_classes WHERE project_id = :project_id"), {"project_id": project_id})
            connection.execute(text("""
                INSERT INTO public.project_classes (project_id, position, name, description)
                VALUES (:project_id, :position, :name, :description)
            """), [{"project_id": project_id, "position": index, **item} for index, item in enumerate(next_classes)])
        connection.execute(text("""
            UPDATE public.projects SET name = :name, revision = revision + 1, wizard_step = :wizard_step,
                input_version = input_version + :input_increment,
                selected_architectures = :architectures, updated_at = now()
            WHERE id = :project_id AND owner_id = :user_id
        """), {"name": next_name, "input_increment": 1 if inputs_changed else 0,
               "architectures": list(next_architectures), "wizard_step": next_wizard_step,
               "project_id": project_id, "user_id": user_id})


def begin_analysis(settings: Settings, user_id: UUID, project_id: UUID) -> tuple[dict[str, object] | None, dict[str, object]]:
    with user_connection(settings, user_id, write=True) as connection:
        # Serialize admission across this user's projects before consuming quota.
        connection.execute(text("SELECT pg_advisory_xact_lock(hashtext(:user_id))"), {"user_id": str(user_id)})
        row = connection.execute(text("""
            SELECT name, status, input_version, analysis_requested_at
            FROM public.projects WHERE id = :project_id AND owner_id = :user_id FOR UPDATE
        """), {"project_id": project_id, "user_id": user_id}).mappings().one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Project not found")
        if row["status"] != "draft":
            raise HTTPException(status_code=409, detail="Only drafts can be analyzed")
        classes = _inputs(_classes(connection, project_id))
        fingerprint = _fingerprint(row["name"], classes)
        cached = connection.execute(text("""
            SELECT id, input_version, fingerprint, model, result, confirmed_at
            FROM public.project_analyses WHERE project_id = :project_id AND input_version = :input_version
        """), {"project_id": project_id, "input_version": row["input_version"]}).mappings().one_or_none()
        if cached and cached["fingerprint"] == fingerprint:
            return dict(cached), {"name": row["name"], "classes": classes, "input_version": row["input_version"], "fingerprint": fingerprint}
        recent = row["analysis_requested_at"]
        if recent and recent > datetime.now(timezone.utc) - timedelta(seconds=30):
            raise HTTPException(status_code=429, detail="Analysis was requested recently. Wait before retrying")
        minute_count = connection.execute(text("""
            SELECT count(*) FROM public.projects
            WHERE owner_id = :user_id AND analysis_requested_at > now() - interval '1 minute'
        """), {"user_id": user_id}).scalar_one()
        if minute_count >= 2:
            raise HTTPException(status_code=429, detail="Analysis rate limit reached. Wait before retrying")
        connection.execute(text("UPDATE public.projects SET analysis_requested_at = now() WHERE id = :project_id"),
                           {"project_id": project_id})
    return None, {"name": row["name"], "classes": classes, "input_version": row["input_version"], "fingerprint": fingerprint}


def store_analysis(settings: Settings, user_id: UUID, project_id: UUID, snapshot: dict[str, object],
                   model: str, result: AnalysisResult) -> dict[str, object]:
    with user_connection(settings, user_id, write=True) as connection:
        row = connection.execute(text("""
            SELECT name, input_version FROM public.projects
            WHERE id = :project_id AND owner_id = :user_id AND status = 'draft' FOR UPDATE
        """), {"project_id": project_id, "user_id": user_id}).mappings().one_or_none()
        if row is None or row["input_version"] != snapshot["input_version"] or row["name"] != snapshot["name"]:
            raise HTTPException(status_code=409, detail="Draft changed during analysis. Run analysis again")
        current_classes = _inputs(_classes(connection, project_id))
        if _fingerprint(row["name"], current_classes) != snapshot["fingerprint"]:
            raise HTTPException(status_code=409, detail="Draft changed during analysis. Run analysis again")
        connection.execute(text("""
            INSERT INTO public.project_analyses (project_id, input_version, fingerprint, model, result)
            VALUES (:project_id, :input_version, :fingerprint, :model, CAST(:result AS jsonb))
            ON CONFLICT (project_id, input_version) DO NOTHING
        """), {"project_id": project_id, "input_version": snapshot["input_version"],
               "fingerprint": snapshot["fingerprint"], "model": model,
               "result": result.model_dump_json()})
        saved = connection.execute(text("""
            SELECT id, input_version, fingerprint, model, result, confirmed_at
            FROM public.project_analyses WHERE project_id = :project_id AND input_version = :input_version
        """), {"project_id": project_id, "input_version": snapshot["input_version"]}).mappings().one()
    return dict(saved)


def confirm_analysis(settings: Settings, user_id: UUID, project_id: UUID) -> dict[str, object]:
    with user_connection(settings, user_id, write=True) as connection:
        project = connection.execute(text("""
            SELECT input_version FROM public.projects WHERE id = :project_id AND owner_id = :user_id AND status = 'draft' FOR UPDATE
        """), {"project_id": project_id, "user_id": user_id}).mappings().one_or_none()
        if project is None:
            raise HTTPException(status_code=404, detail="Draft not found")
        analysis = connection.execute(text("""
            SELECT id, input_version, fingerprint, model, result, confirmed_at FROM public.project_analyses
            WHERE project_id = :project_id AND input_version = :input_version FOR UPDATE
        """), {"project_id": project_id, "input_version": project["input_version"]}).mappings().one_or_none()
        if analysis is None:
            raise HTTPException(status_code=409, detail="Analyze the current draft first")
        result = AnalysisResult.model_validate(analysis["result"])
        if result.feasibility == "red" or any(issue.severity == "blocking" for issue in result.issues):
            raise HTTPException(status_code=409, detail="Resolve blocking issues before confirmation")
        connection.execute(text("UPDATE public.project_analyses SET confirmed_at = now() WHERE id = :id"), {"id": analysis["id"]})
        confirmed = connection.execute(text("""
            SELECT id, input_version, fingerprint, model, result, confirmed_at FROM public.project_analyses WHERE id = :id
        """), {"id": analysis["id"]}).mappings().one()
    return dict(confirmed)
