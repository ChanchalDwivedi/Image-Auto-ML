"""Owner scoped privacy choices and a no-store personal data export."""
import json
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import text

from app.core.auth import VerifiedIdentity, require_recent_identity
from app.core.config import Settings, get_settings
from app.core.database import user_connection

router = APIRouter(prefix="/api/v1/privacy", tags=["privacy"])
POLICY_VERSION = "2026-12-28-v1"
PURPOSE = "assistant_external_processing"

class ConsentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    purpose: Literal["assistant_external_processing"]
    granted: bool
    policy_version: Literal["2026-12-28-v1"]

def _consent_row(settings: Settings, user_id):
    with user_connection(settings, user_id) as connection:
        row = connection.execute(text("SELECT purpose, granted, policy_version, consented_at, withdrawn_at, updated_at FROM public.privacy_consents WHERE user_id=:user AND purpose=:purpose"), {"user": user_id, "purpose": PURPOSE}).mappings().one_or_none()
    return dict(row) if row else {"purpose": PURPOSE, "granted": False, "policy_version": POLICY_VERSION, "consented_at": None, "withdrawn_at": None, "updated_at": None}

@router.get("/consents")
def get_consents(identity: VerifiedIdentity = Depends(require_recent_identity), settings: Settings = Depends(get_settings)):
    return {"consents": [_consent_row(settings, identity.user_id)]}

@router.put("/consents")
def set_consent(value: ConsentUpdate, identity: VerifiedIdentity = Depends(require_recent_identity), settings: Settings = Depends(get_settings)):
    now = datetime.now(timezone.utc)
    with user_connection(settings, identity.user_id, write=True) as connection:
        connection.execute(text("""INSERT INTO public.privacy_consents(user_id,purpose,granted,policy_version,consented_at,withdrawn_at,updated_at)
          VALUES (:user,:purpose,:granted,:version,CASE WHEN :granted THEN :now ELSE NULL END,CASE WHEN :granted THEN NULL ELSE :now END,:now)
          ON CONFLICT(user_id,purpose) DO UPDATE SET granted=EXCLUDED.granted, policy_version=EXCLUDED.policy_version,
          consented_at=CASE WHEN EXCLUDED.granted THEN EXCLUDED.consented_at ELSE privacy_consents.consented_at END,
          withdrawn_at=CASE WHEN EXCLUDED.granted THEN NULL ELSE EXCLUDED.withdrawn_at END,updated_at=EXCLUDED.updated_at"""),
                          {"user": identity.user_id, "purpose": PURPOSE, "granted": value.granted, "version": POLICY_VERSION, "now": now})
    return _consent_row(settings, identity.user_id)

@router.get("/export")
def export_personal_data(identity: VerifiedIdentity = Depends(require_recent_identity), settings: Settings = Depends(get_settings)) -> Response:
    with user_connection(settings, identity.user_id) as connection:
        profile = connection.execute(text("SELECT full_name,created_at,updated_at FROM public.profiles WHERE id=:user"), {"user":identity.user_id}).mappings().one_or_none()
        projects = connection.execute(text("SELECT id,name,status,created_at,updated_at FROM public.projects WHERE owner_id=:user ORDER BY created_at"), {"user":identity.user_id}).mappings().all()
        preferences = connection.execute(text("SELECT theme,sidebar_collapsed,reduced_motion,updated_at FROM public.user_preferences WHERE user_id=:user"), {"user":identity.user_id}).mappings().one_or_none()
        consents = connection.execute(text("SELECT purpose,granted,policy_version,consented_at,withdrawn_at,updated_at FROM public.privacy_consents WHERE user_id=:user ORDER BY purpose"), {"user":identity.user_id}).mappings().all()
        classes = connection.execute(text("SELECT pc.project_id,pc.name,pc.description,pc.created_at FROM public.project_classes pc JOIN public.projects p ON p.id=pc.project_id WHERE p.owner_id=:user ORDER BY pc.project_id,pc.created_at"), {"user":identity.user_id}).mappings().all()
    def plain(rows):
        return [dict(row) for row in rows] if isinstance(rows, list) else (dict(rows) if rows else None)
    payload = {"generated_at": datetime.now(timezone.utc).isoformat(), "account": {"email": identity.email, "profile": plain(profile)}, "projects": plain(projects), "project_classes": plain(classes), "preferences": plain(preferences), "consents": plain(consents), "scope": "Account profile, projects, project classes, preferences, and consent records. Authentication credentials and large model/image artifacts are not included."}
    body = json.dumps(payload, default=lambda value: value.isoformat() if hasattr(value,"isoformat") else str(value), ensure_ascii=False, indent=2)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return Response(body, media_type="application/json", headers={"Content-Disposition": f'attachment; filename="personal-data-{stamp}.json"', "Cache-Control": "private, no-store", "Pragma": "no-cache", "X-Content-Type-Options": "nosniff"})
