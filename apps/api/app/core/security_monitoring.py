"""Low-cardinality security signals with safe structured alert logging.

The emitted JSON log records can be consumed by the deployment's existing log
and alert platform. Event keys never contain request data, credentials, user IDs,
IP addresses, query strings, or resource identifiers.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import json
import logging
import os
import threading
import time

logger = logging.getLogger("security.alert")
_lock = threading.Lock()
_events: dict[str, deque[float]] = {}
_last_alert: dict[str, float] = {}


@dataclass(frozen=True)
class AlertRule:
    threshold: int
    window_seconds: int
    cooldown_seconds: int
    severity: str


_DEFAULTS: dict[str, AlertRule] = {
    "application_usage": AlertRule(300, 60, 300, "medium"),
    "authentication_failure": AlertRule(5, 300, 900, "high"),
    "authorization_failure": AlertRule(5, 300, 900, "high"),
    "suspicious_account_activity": AlertRule(5, 300, 900, "high"),
    "api_traffic": AlertRule(300, 60, 300, "medium"),
    "excessive_requests": AlertRule(10, 60, 300, "high"),
    "data_export": AlertRule(20, 300, 900, "medium"),
    "rate_limit_violation": AlertRule(5, 60, 300, "high"),
    "resource_anomaly": AlertRule(5, 60, 300, "critical"),
}


def _rule(event_type: str) -> AlertRule:
    base = _DEFAULTS[event_type]
    prefix = "SECURITY_ALERT_" + event_type.upper() + "_"
    try:
        threshold = int(os.getenv(prefix + "THRESHOLD", str(base.threshold)))
        window = int(os.getenv(prefix + "WINDOW_SECONDS", str(base.window_seconds)))
        cooldown = int(os.getenv(prefix + "COOLDOWN_SECONDS", str(base.cooldown_seconds)))
    except ValueError:
        return base
    severity = os.getenv(prefix + "SEVERITY", base.severity).lower()
    if threshold < 1 or window < 1 or cooldown < 0 or severity not in {"low", "medium", "high", "critical"}:
        return base
    return AlertRule(threshold, window, cooldown, severity)


def record_security_event(event_type: str) -> bool:
    """Record a known event and emit an alert when threshold/cooldown permits."""
    if event_type not in _DEFAULTS:
        return False
    rule = _rule(event_type)
    now = time.monotonic()
    with _lock:
        bucket = _events.setdefault(event_type, deque())
        cutoff = now - rule.window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        bucket.append(now)
        if len(bucket) < rule.threshold or now - _last_alert.get(event_type, float("-inf")) < rule.cooldown_seconds:
            return False
        _last_alert[event_type] = now
        count = len(bucket)
    logger.warning(json.dumps({"kind": "security_alert", "event": event_type,
                               "severity": rule.severity, "count": count,
                               "window_seconds": rule.window_seconds}, separators=(",", ":")))
    return True


def reset_security_events() -> None:
    """Clear in-memory counters; intended for isolated tests and worker restart."""
    with _lock:
        _events.clear()
        _last_alert.clear()
