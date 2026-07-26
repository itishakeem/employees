"""Working memory: per-campaign in-memory context store."""

from __future__ import annotations

import uuid
from typing import Any


_store: dict[uuid.UUID, dict[str, Any]] = {}


def set(campaign_id: uuid.UUID, key: str, value: Any) -> None:
    _store.setdefault(campaign_id, {})[key] = value


def get(campaign_id: uuid.UUID, key: str, default: Any = None) -> Any:
    return _store.get(campaign_id, {}).get(key, default)


def get_all(campaign_id: uuid.UUID) -> dict[str, Any]:
    return dict(_store.get(campaign_id, {}))


def clear(campaign_id: uuid.UUID) -> None:
    _store.pop(campaign_id, None)
