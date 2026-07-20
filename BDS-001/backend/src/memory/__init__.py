"""Memory layer abstractions for BDS-001.

Four concrete memory types map to the blueprint's layered memory model:

  WorkingMemory   — session-scoped Claude conversation context (in-process)
  EpisodicMemory  — past discoveries in n8n Data Store
  LongTermMemory  — organisational knowledge in PostgreSQL
  SemanticMemory  — industry/domain knowledge in PostgreSQL

Each layer exposes a minimal read / write / delete surface.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class MemoryLayer(ABC):
    """Abstract base for all BDS-001 memory layers."""

    @abstractmethod
    def read(self, key: str) -> Any | None:
        """Retrieve a value by key. Returns None when not found."""

    @abstractmethod
    def write(self, key: str, value: Any) -> None:
        """Store a value under the given key."""

    @abstractmethod
    def delete(self, key: str) -> None:
        """Remove a value by key. Silent if not found."""


class WorkingMemory(MemoryLayer):
    """Session-scoped, in-process memory. Backed by a plain dict."""
    def read(self, key: str) -> Any | None: ...
    def write(self, key: str, value: Any) -> None: ...
    def delete(self, key: str) -> None: ...


class EpisodicMemory(MemoryLayer):
    """Past-discovery memory backed by the n8n Data Store."""
    def read(self, key: str) -> Any | None: ...
    def write(self, key: str, value: Any) -> None: ...
    def delete(self, key: str) -> None: ...


class LongTermMemory(MemoryLayer):
    """Organisational knowledge backed by PostgreSQL."""
    def read(self, key: str) -> Any | None: ...
    def write(self, key: str, value: Any) -> None: ...
    def delete(self, key: str) -> None: ...


class SemanticMemory(MemoryLayer):
    """General domain knowledge backed by PostgreSQL."""
    def read(self, key: str) -> Any | None: ...
    def write(self, key: str, value: Any) -> None: ...
    def delete(self, key: str) -> None: ...


__all__ = ["MemoryLayer", "WorkingMemory", "EpisodicMemory", "LongTermMemory", "SemanticMemory"]
