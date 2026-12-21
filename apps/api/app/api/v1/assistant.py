"""Public FAQ and authenticated, read-only support endpoints."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.ai.gemini import AnalysisUnavailable
from app.assistant import (ask_gemini, context_for_user, delete_session, faq_answer,
                           history_for_user, reserve_usage, save_exchange)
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
    source: Literal["gemini", "faq"]
    session_id: UUID | None = None
    unavailable_reason: str | None = None


class HistoryResponse(BaseModel):
    session_id: UUID
    messages: list[dict[str, str]]


@router.post("/guest", response_model=AnswerResponse)
def guest_faq(value: Question) -> AnswerResponse:
    # Guest requests never access project data, persistent chat, or paid provider quota.
    return AnswerResponse(**faq_answer(value.question))


@router.post("/messages", response_model=AnswerResponse)
async def ask_assistant(value: AuthQuestion, identity: VerifiedIdentity = Depends(require_identity),
                        settings: Settings = Depends(get_settings)) -> AnswerResponse:
    history = history_for_user(settings, identity.user_id, value.session_id) if value.session_id else []
    documents, project = context_for_user(settings, identity.user_id, value.project_id, value.question)
    try:
        from app.ai.gemini import GeminiConfig

        config = GeminiConfig.from_environment()
        reserve_usage(settings, identity.user_id)
        answer = await ask_gemini(value.question, documents, project, history, config=config)
        unavailable_reason = None
    except AnalysisUnavailable as error:
        answer = faq_answer(value.question)
        unavailable_reason = "quota" if error.reason == "quota" else "provider_unavailable"
    session_id = save_exchange(settings, identity.user_id, value.session_id, value.question, answer)
    return AnswerResponse(**answer, session_id=session_id, unavailable_reason=unavailable_reason)


@router.delete("/sessions/{session_id}", status_code=204)
def remove_session(session_id: UUID, identity: VerifiedIdentity = Depends(require_identity),
                   settings: Settings = Depends(get_settings)) -> None:
    delete_session(settings, identity.user_id, session_id)


@router.get("/sessions/{session_id}", response_model=HistoryResponse)
def get_session(session_id: UUID, identity: VerifiedIdentity = Depends(require_identity),
                settings: Settings = Depends(get_settings)) -> HistoryResponse:
    return HistoryResponse(session_id=session_id, messages=history_for_user(settings, identity.user_id, session_id))
