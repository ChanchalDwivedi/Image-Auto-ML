"""Authenticated account lifecycle endpoints."""

from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict

from app.core.account_deletion import delete_account
from app.core.auth import VerifiedIdentity, require_recent_identity
from app.core.config import Settings, get_settings

router = APIRouter(prefix="/api/v1/account", tags=["account"])


class AccountDeletionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmation: Literal["DELETE"]


@router.post("/deletion", status_code=200)
def request_account_deletion(
    value: AccountDeletionRequest,
    identity: VerifiedIdentity = Depends(require_recent_identity),
    settings: Settings = Depends(get_settings),
) -> dict[str, object]:
    return delete_account(settings, identity.user_id, value.confirmation)
