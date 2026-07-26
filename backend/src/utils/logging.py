"""Structured JSON logging for BDS-001.

Every log record emits JSON with fixed fields: timestamp, level, message,
request_id, stage, and optionally confidence_score. Use get_logger() in
every module.
"""
from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any


class _JSONFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "message": record.getMessage(),
            "logger": record.name,
        }
        # Propagate structured extras set via log.info("...", extra={...})
        for key in ("request_id", "stage", "confidence_score", "assignment_id", "company", "error", "bid"):
            if hasattr(record, key):
                payload[key] = getattr(record, key)

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, ensure_ascii=False)


def _build_handler() -> logging.StreamHandler:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(_JSONFormatter())
    return handler


_root_configured = False


def configure_root_logger(level: str = "INFO") -> None:
    """Call once at application startup to configure JSON logging globally."""
    global _root_configured
    if _root_configured:
        return
    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    root.handlers.clear()
    root.addHandler(_build_handler())
    _root_configured = True


def get_logger(name: str) -> logging.Logger:
    """Return a logger configured for JSON output.

    Usage:
        log = get_logger(__name__)
        log.info("Stage complete", extra={"stage": "discovery", "assignment_id": aid})
    """
    configure_root_logger()
    return logging.getLogger(name)
