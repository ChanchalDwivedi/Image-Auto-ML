"""Least-privilege PostgreSQL access scoped to a verified user per transaction."""

from functools import lru_cache
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings


@lru_cache(maxsize=2)
def get_engine(url: str) -> Engine:
    return create_engine(url, pool_pre_ping=True, pool_size=2, max_overflow=2)


def read_own_profile(settings: Settings, user_id: UUID) -> dict[str, object]:
    if not settings.database_url:
        raise HTTPException(status_code=503, detail="Profile service unavailable")
    try:
        with get_engine(settings.database_url).begin() as connection:
            # The login role must only be able to assume this SELECT-only role.
            connection.execute(text("SET LOCAL ROLE image_automl_api"))
            connection.execute(text("SELECT set_config('app.verified_user_id', :user_id, true)"), {"user_id": str(user_id)})
            row = connection.execute(
                text(
                    "SELECT p.id, p.full_name, p.created_at, r.role "
                    "FROM public.profiles AS p "
                    "JOIN public.user_roles AS r ON r.user_id = p.id "
                    "WHERE p.id = :user_id"
                ),
                {"user_id": user_id},
            ).mappings().one_or_none()
    except SQLAlchemyError:
        # Do not return DB errors or connection details to the caller.
        raise HTTPException(status_code=503, detail="Profile service unavailable") from None
    if row is None:
        raise HTTPException(status_code=404, detail="Profile unavailable")
    return dict(row)
