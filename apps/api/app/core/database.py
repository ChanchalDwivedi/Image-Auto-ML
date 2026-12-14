"""Least-privilege PostgreSQL access scoped to a verified user per transaction."""

from functools import lru_cache
from contextlib import contextmanager
from collections.abc import Iterator
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings


@lru_cache(maxsize=2)
def get_engine(url: str) -> Engine:
    return create_engine(url, pool_pre_ping=True, pool_size=2, max_overflow=2)


@contextmanager
def user_connection(settings: Settings, user_id: UUID, *, write: bool = False) -> Iterator[Connection]:
    """Bind the verified subject for one transaction under a constrained DB role."""
    if not settings.database_url:
        raise HTTPException(status_code=503, detail="Data service unavailable")
    try:
        with get_engine(settings.database_url).begin() as connection:
            # Role names are constants, never request input. SET LOCAL resets at commit.
            connection.execute(text("SET LOCAL ROLE image_automl_api_write" if write else "SET LOCAL ROLE image_automl_api"))
            connection.execute(text("SELECT set_config('app.verified_user_id', :user_id, true)"), {"user_id": str(user_id)})
            yield connection
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Data service unavailable") from None


def read_own_profile(settings: Settings, user_id: UUID) -> dict[str, object]:
    with user_connection(settings, user_id) as connection:
            row = connection.execute(
                text(
                    "SELECT p.id, p.full_name, p.created_at, p.updated_at, r.role "
                    "FROM public.profiles AS p "
                    "JOIN public.user_roles AS r ON r.user_id = p.id "
                    "WHERE p.id = :user_id"
                ),
                {"user_id": user_id},
            ).mappings().one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Profile unavailable")
    return dict(row)
