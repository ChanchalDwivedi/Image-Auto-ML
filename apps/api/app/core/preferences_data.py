"""Bounded profile and preference writes under the separate API write role."""

from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import text

from app.core.config import Settings
from app.core.database import user_connection


def update_own_name(settings: Settings, user_id: UUID, name: str) -> dict[str, object]:
    with user_connection(settings, user_id, write=True) as connection:
        row = connection.execute(text("""
            UPDATE public.profiles SET full_name = :name, updated_at = now()
            WHERE id = :user_id RETURNING id, full_name, created_at, updated_at
        """), {"name": name, "user_id": user_id}).mappings().one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Profile unavailable")
    return dict(row)


def read_own_preferences(settings: Settings, user_id: UUID) -> dict[str, object]:
    with user_connection(settings, user_id) as connection:
        row = connection.execute(text("""
            SELECT theme, sidebar_collapsed, reduced_motion, updated_at
            FROM public.user_preferences WHERE user_id = :user_id
        """), {"user_id": user_id}).mappings().one_or_none()
    return dict(row) if row else {"theme": "system", "sidebar_collapsed": False,
                                   "reduced_motion": False, "updated_at": None}


def write_own_preferences(settings: Settings, user_id: UUID, *, theme: str,
                          sidebar_collapsed: bool, reduced_motion: bool) -> dict[str, object]:
    with user_connection(settings, user_id, write=True) as connection:
        row = connection.execute(text("""
            INSERT INTO public.user_preferences (user_id, theme, sidebar_collapsed, reduced_motion)
            VALUES (:user_id, :theme, :sidebar_collapsed, :reduced_motion)
            ON CONFLICT (user_id) DO UPDATE SET theme = EXCLUDED.theme,
                sidebar_collapsed = EXCLUDED.sidebar_collapsed,
                reduced_motion = EXCLUDED.reduced_motion, updated_at = now()
            RETURNING theme, sidebar_collapsed, reduced_motion, updated_at
        """), {"user_id": user_id, "theme": theme, "sidebar_collapsed": sidebar_collapsed,
               "reduced_motion": reduced_motion}).mappings().one()
    return dict(row)


def patch_own_preferences(settings: Settings, user_id: UUID, changes: dict[str, object]) -> dict[str, object]:
    columns = {"theme", "sidebar_collapsed", "reduced_motion"}
    # Pydantic has already validated types; this fixed set controls SQL identifiers.
    assignments = ", ".join(f"{key} = :{key}" for key in sorted(changes) if key in columns)
    with user_connection(settings, user_id, write=True) as connection:
        connection.execute(text("INSERT INTO public.user_preferences (user_id) VALUES (:user_id) ON CONFLICT (user_id) DO NOTHING"),
                           {"user_id": user_id})
        row = connection.execute(text(f"""
            UPDATE public.user_preferences SET {assignments}, updated_at = now()
            WHERE user_id = :user_id
            RETURNING theme, sidebar_collapsed, reduced_motion, updated_at
        """), {"user_id": user_id, **changes}).mappings().one()
    return dict(row)
