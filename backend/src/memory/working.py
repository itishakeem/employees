"""Working memory session manager for BDS-001.

Session-scoped: stores the Claude conversation history and intermediate
stage results for the current discovery run. All state is lost when the
session is cleared or the process ends.
"""
from __future__ import annotations

from typing import Any

from src.memory import MemoryLayer


class WorkingMemory(MemoryLayer):
    def __init__(self) -> None:
        self._store: dict[str, Any] = {}
        self._conversation: list[dict] = []

    # ------------------------------------------------------------------
    # MemoryLayer interface
    # ------------------------------------------------------------------

    def read(self, key: str) -> Any | None:
        return self._store.get(key)

    def write(self, key: str, value: Any) -> None:
        self._store[key] = value

    def delete(self, key: str) -> None:
        self._store.pop(key, None)

    # ------------------------------------------------------------------
    # Conversation history (Claude multi-turn)
    # ------------------------------------------------------------------

    def append_user(self, content: str) -> None:
        self._conversation.append({"role": "user", "content": content})

    def append_assistant(self, content: str) -> None:
        self._conversation.append({"role": "assistant", "content": content})

    def get_history(self) -> list[dict]:
        return list(self._conversation)

    def clear_history(self) -> None:
        self._conversation.clear()

    # ------------------------------------------------------------------
    # Context injection helpers
    # ------------------------------------------------------------------

    def get_context_for_prompt(self, keys: list[str] | None = None) -> dict:
        """Return a subset of the store for injection into a stage prompt.

        If *keys* is None, returns the full store. Otherwise, returns only
        the requested keys (silently omits missing ones).
        """
        if keys is None:
            return dict(self._store)
        return {k: self._store[k] for k in keys if k in self._store}

    # ------------------------------------------------------------------
    # Session lifecycle
    # ------------------------------------------------------------------

    def clear_session(self) -> None:
        """Reset all in-session state. Called after report delivery."""
        self._store.clear()
        self._conversation.clear()
