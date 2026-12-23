"""Least-privilege PostgreSQL access scoped to a verified user per transaction."""

from functools import lru_cache
from contextlib import contextmanager
from collections.abc import Iterator
import logging
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings

logger = logging.getLogger(__name__)


def _db_error_details(exc: SQLAlchemyError) -> str:
    original = getattr(exc, "orig", None)
    code = getattr(original, "sqlstate", None) or getattr(original, "pgcode", None)
    return f"error_type={type(exc).__name__} sqlstate={code or 'unknown'}"


@lru_cache(maxsize=2)
def get_engine(url: str) -> Engine:
    return create_engine(url, pool_pre_ping=True, pool_size=2, max_overflow=2)


def dispose_engine(url: str) -> None:
    """Close pooled connections for one process without widening the pool."""
    engine = get_engine(url)
    engine.dispose()
    get_engine.cache_clear()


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
    except SQLAlchemyError as exc:
        logger.error("api database transaction failed %s", _db_error_details(exc))
        raise HTTPException(status_code=503, detail="Data service unavailable") from None


@contextmanager
def worker_connection(database_url: str, project_id: UUID, job_id: UUID) -> Iterator[Connection]:
    """Run one worker transaction under the database-provisioned worker role.

    The URL must identify the separately provisioned worker login. It is never
    derived from the API or migration URL. The role switch and scoped settings
    are transaction-local so a pooled connection cannot retain job context.
    """
    if not database_url:
        raise RuntimeError("worker database is not configured")
    with get_engine(database_url).begin() as connection:
        connection.execute(text("SET LOCAL ROLE image_automl_worker"))
        connection.execute(text("SELECT set_config('app.worker_project_id', :value, true)"), {"value": str(project_id)})
        connection.execute(text("SELECT set_config('app.worker_job_id', :value, true)"), {"value": str(job_id)})
        yield connection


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
