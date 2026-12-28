"""Current-role, current-factor MFA enforcement for application data access."""

from dataclasses import dataclass
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import text

from app.core.auth import VerifiedIdentity
from app.core.config import Settings
from app.core.database import user_connection


@dataclass(frozen=True)
class AdminMfaState:
    is_admin: bool
    has_verified_totp: bool


def current_admin_mfa_state(settings: Settings, user_id: UUID) -> AdminMfaState:
    """Read only this identity's role and current verified TOTP status."""
    with user_connection(settings, user_id) as connection:
        row = connection.execute(
            text("""
                WITH current_role AS (
                    SELECT EXISTS (
                        SELECT 1 FROM public.user_roles
                        WHERE user_id = :user_id AND role = 'admin'
                    ) AS is_admin
                )
                SELECT is_admin,
                    CASE WHEN is_admin
                        THEN private.user_has_verified_totp(:user_id)
                        ELSE false
                    END AS has_verified_totp
                FROM current_role
            """),
            {"user_id": user_id},
        ).mappings().one()
    return AdminMfaState(
        is_admin=row["is_admin"] is True,
        has_verified_totp=row["has_verified_totp"] is True,
    )


def enforce_admin_mfa(settings: Settings, identity: VerifiedIdentity) -> AdminMfaState:
    state = current_admin_mfa_state(settings, identity.user_id)
    if state.is_admin and (identity.aal != "aal2" or not state.has_verified_totp):
        raise HTTPException(
            status_code=403,
            detail={"code": "admin_mfa_required", "message": "Complete administrator MFA to continue."},
            headers={"Cache-Control": "private, no-store"},
        )
    return state
