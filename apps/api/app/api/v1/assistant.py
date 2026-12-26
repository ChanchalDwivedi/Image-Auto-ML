"""Public FAQ and authenticated, read-only support endpoints."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from app.ai.gemini import AnalysisUnavailable
from app.assistant import (answer_user_question, assistant_failure, delete_session,
                           guest_answer, history_for_model, history_for_user,
                           save_exchange, sessions_for_user)
from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings


router = APIRouter(prefix="/api/v1/assistant", tags=["assistant"])


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    question: str = Field(min_length=3, max_length=1000)


class AuthQuestion(Question):
    session_id: UUID | None = None
    project_id: UUID | None = None


class AnswerResponse(BaseModel):
    answer: str
    citations: list[str]
    navigation: str | None
    source: Literal["gemini", "grounded", "faq", "unavailable"]
    session_id: UUID | None = None
    unavailable_reason: str | None = None


class HistoryResponse(BaseModel):
    session_id: UUID
    messages: list[dict[str, str]]
    has_more: bool


class SessionSummary(BaseModel):
    id: UUID
    created_at: datetime
    expires_at: datetime
    preview: str


class SessionListResponse(BaseModel):
    sessions: list[SessionSummary]


@router.post("/guest", response_model=AnswerResponse)
def guest_faq(value: Question) -> AnswerResponse:
    # Anonymous users do not trigger provider billing. The public preview is
    # informational; account-aware answers require verified identity.
    return AnswerResponse(**guest_answer())


@router.post("/messages", response_model=AnswerResponse)
async def ask_assistant(value: AuthQuestion, identity: VerifiedIdentity = Depends(require_identity),
                        settings: Settings = Depends(get_settings)) -> AnswerResponse:
    try:
        history = history_for_model(settings, identity.user_id, value.session_id) if value.session_id else []
        answer = await answer_user_question(settings, identity.user_id, value.question, history, value.project_id)
    except HTTPException as error:
        if error.status_code == 503:
            return AnswerResponse(**assistant_failure("data_unavailable"), session_id=None,
                                  unavailable_reason="data_unavailable")
        if error.status_code == 429:
            return AnswerResponse(**assistant_failure("quota"), session_id=value.session_id,
                                  unavailable_reason="quota")
        raise
    except LookupError:
        return AnswerResponse(**assistant_failure("data_unavailable"), session_id=None,
                              unavailable_reason="data_unavailable")
    except AnalysisUnavailable as error:
        reason = "quota" if error.reason == "quota" else "provider_unavailable"
        return AnswerResponse(**assistant_failure(reason), session_id=value.session_id,
                              unavailable_reason=reason)
    try:
        session_id = save_exchange(settings, identity.user_id, value.session_id, value.question, answer)
    except HTTPException as error:
        if error.status_code != 503:
            raise
        return AnswerResponse(**assistant_failure("data_unavailable"), session_id=None,
                              unavailable_reason="data_unavailable")
    return AnswerResponse(**answer, session_id=session_id)


@router.get("/sessions", response_model=SessionListResponse)
def list_assistant_sessions(limit: int = Query(default=10, ge=1, le=20),
                            identity: VerifiedIdentity = Depends(require_identity),
                            settings: Settings = Depends(get_settings)) -> SessionListResponse:
    return SessionListResponse(sessions=[SessionSummary(**item) for item in sessions_for_user(settings, identity.user_id, limit)])


@router.delete("/sessions/{session_id}", status_code=204)
def remove_session(session_id: UUID, identity: VerifiedIdentity = Depends(require_identity),
                   settings: Settings = Depends(get_settings)) -> None:
    delete_session(settings, identity.user_id, session_id)


@router.get("/sessions/{session_id}", response_model=HistoryResponse)
def get_session(session_id: UUID, limit: int = Query(default=40, ge=1, le=40),
                offset: int = Query(default=0, ge=0, le=10000),
                identity: VerifiedIdentity = Depends(require_identity),
                settings: Settings = Depends(get_settings)) -> HistoryResponse:
    result = history_for_user(settings, identity.user_id, session_id, limit=limit, offset=offset)
    return HistoryResponse(session_id=session_id, messages=result["messages"], has_more=result["has_more"])
