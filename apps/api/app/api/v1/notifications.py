"""Authenticated in-app notification inbox."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.auth import VerifiedIdentity, require_identity
from app.core.config import Settings, get_settings
from app.core.notifications import clear_notifications, list_notifications, mark_all_notifications_read, mark_notification_read, push_is_configured, remove_push_subscription, save_push_subscription, unread_notification_count
from app.schemas.notifications import Notification, NotificationCapabilities, NotificationPage, NotificationSummary, PushSubscriptionRequest


router = APIRouter(prefix="/api/v1/notifications", tags=["notifications"])


@router.get("/capabilities", response_model=NotificationCapabilities)
def capabilities(_identity: VerifiedIdentity = Depends(require_identity), settings: Settings = Depends(get_settings)) -> NotificationCapabilities:
    return NotificationCapabilities(push_delivery=push_is_configured(settings))


@router.put("/push-subscription", response_model=dict[str, object])
def register_push(payload: PushSubscriptionRequest, identity: VerifiedIdentity = Depends(require_identity),
                 settings: Settings = Depends(get_settings)) -> dict[str, object]:
    return save_push_subscription(settings, identity.user_id, payload)


@router.delete("/push-subscription", response_model=dict[str, bool])
def unregister_push(endpoint: str = Query(..., min_length=1, max_length=2048),
                   identity: VerifiedIdentity = Depends(require_identity),
                   settings: Settings = Depends(get_settings)) -> dict[str, bool]:
    return {"removed": remove_push_subscription(settings, identity.user_id, endpoint)}


@router.get("/summary", response_model=NotificationSummary)
def summary(identity: VerifiedIdentity = Depends(require_identity),
            settings: Settings = Depends(get_settings)) -> NotificationSummary:
    return NotificationSummary(unread_count=unread_notification_count(settings, identity.user_id))


@router.get("", response_model=NotificationPage)
def list_inbox(page: int = Query(default=1, ge=1, le=100000),
               page_size: int = Query(default=20, ge=1, le=50),
               unread_only: bool = False,
               identity: VerifiedIdentity = Depends(require_identity),
               settings: Settings = Depends(get_settings)) -> NotificationPage:
    return NotificationPage(**list_notifications(settings, identity.user_id,
                                                page=page, page_size=page_size,
                                                unread_only=unread_only))


@router.patch("/{notification_id}/read", response_model=Notification)
def mark_read(notification_id: UUID, identity: VerifiedIdentity = Depends(require_identity),
              settings: Settings = Depends(get_settings)) -> Notification:
    return Notification(**mark_notification_read(settings, identity.user_id, notification_id))


@router.post("/read-all", response_model=dict[str, int])
def mark_all_read(identity: VerifiedIdentity = Depends(require_identity),
                  settings: Settings = Depends(get_settings)) -> dict[str, int]:
    return {"updated": mark_all_notifications_read(settings, identity.user_id)}


@router.delete("", response_model=dict[str, int])
def clear_inbox(identity: VerifiedIdentity = Depends(require_identity),
                settings: Settings = Depends(get_settings)) -> dict[str, int]:
    return {"deleted": clear_notifications(settings, identity.user_id)}
