"""Central JSON logging with conservative redaction and single-line encoding."""
from __future__ import annotations

import json
import logging
import os
import re
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

_SECRET_KEY = re.compile(r"password|passwd|token|secret|credential|authorization|cookie|api[_-]?key|private[_-]?key", re.I)
_PII_KEY = re.compile(r"email|phone|address|name|ssn|birth|personal", re.I)
_EMAIL = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
_BEARER = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+")
_INLINE_SECRET = re.compile(r"(?i)\b(password|passwd|token|secret|credential|api[_-]?key)\s*([=:])\s*([^\s,;&]+)")
_LONG_SECRET = re.compile(r"\b(?=[A-Za-z0-9_+/=-]{24,}\b)(?=.*[A-Za-z])(?=.*\d)[A-Za-z0-9_+/=-]+\b")


def sanitize(value: Any, key: str = "") -> Any:
    if _SECRET_KEY.search(key) or _PII_KEY.search(key):
        return "[REDACTED]"
    if isinstance(value, dict):
        return {str(k): sanitize(v, str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [sanitize(v, key) for v in value]
    if isinstance(value, str):
        safe = value.replace("\r", "\\r").replace("\n", "\\n").replace("\x00", "\\0")
        safe = _BEARER.sub("Bearer [REDACTED]", safe)
        safe = _INLINE_SECRET.sub(lambda m: f"{m.group(1)}{m.group(2)}[REDACTED]", safe)
        safe = _EMAIL.sub("[REDACTED_EMAIL]", safe)
        return _LONG_SECRET.sub("[REDACTED_SECRET]", safe)[:2048]
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return str(value).replace("\r", "\\r").replace("\n", "\\n")[:2048]


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        if isinstance(record.msg, dict):
            payload = record.msg
        else:
            payload = {"message": record.getMessage()}
        data = {"timestamp": datetime.now(timezone.utc).isoformat(), "level": record.levelname,
                "logger": record.name, **sanitize(payload)}
        return json.dumps(data, separators=(",", ":"), ensure_ascii=True)


def configure_logging() -> None:
    level_name = os.getenv("APP_LOG_LEVEL", "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)
    root = logging.getLogger()
    root.setLevel(level)
    if not root.handlers:
        stream = logging.StreamHandler()
        stream.setFormatter(JsonFormatter())
        root.addHandler(stream)
    for existing in root.handlers:
        existing.setFormatter(JsonFormatter())
    path = os.getenv("APP_LOG_FILE")
    if path and not any(getattr(h, "baseFilename", None) == str(Path(path).resolve()) for h in root.handlers):
        handler = RotatingFileHandler(path, maxBytes=int(os.getenv("APP_LOG_MAX_BYTES", "10485760")),
                                      backupCount=int(os.getenv("APP_LOG_BACKUP_COUNT", "5")), encoding="utf-8")
        handler.setFormatter(JsonFormatter())
        root.addHandler(handler)


def audit_event(*, actor_id: str | None, action: str, resource_id: str, correlation_id: str) -> None:
    """Emit a minimal audit event. Never pass request bodies or resource content."""
    logging.getLogger("security.audit").info({"kind": "audit", "actor_id": actor_id or "anonymous",
        "timestamp": datetime.now(timezone.utc).isoformat(), "action": action,
        "resource_id": resource_id, "correlation_id": correlation_id})
