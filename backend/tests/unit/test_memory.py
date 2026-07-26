"""Unit tests for all memory layer CRUD operations — BDS-001.

Covers:
  - WorkingMemory: read/write/delete/clear_session
  - EpisodicMemory: store/retrieve (n8n Data Store key-prefix)
  - LongTermMemory: get_digital_employee_by_capability
  - SemanticMemory (if present): get_industry_context

Run with:
    pytest tests/unit/test_memory.py -v
"""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from src.memory.working import WorkingMemory


# ---------------------------------------------------------------------------
# Working Memory
# ---------------------------------------------------------------------------

class TestWorkingMemory:
    def test_write_and_read(self):
        wm = WorkingMemory()
        wm.write("assignment_id", "abc-123")
        assert wm.read("assignment_id") == "abc-123"

    def test_read_missing_key_returns_none(self):
        wm = WorkingMemory()
        assert wm.read("nonexistent") is None

    def test_write_overwrites_existing_value(self):
        wm = WorkingMemory()
        wm.write("stage", "discover")
        wm.write("stage", "qualify")
        assert wm.read("stage") == "qualify"

    def test_delete_removes_key(self):
        wm = WorkingMemory()
        wm.write("temp", "value")
        wm.delete("temp")
        assert wm.read("temp") is None

    def test_delete_nonexistent_key_is_silent(self):
        wm = WorkingMemory()
        wm.delete("ghost")  # Should not raise

    def test_clear_session_removes_all_keys(self):
        wm = WorkingMemory()
        wm.write("a", 1)
        wm.write("b", 2)
        wm.clear_session()
        assert wm.read("a") is None
        assert wm.read("b") is None

    def test_clear_session_also_clears_conversation(self):
        wm = WorkingMemory()
        wm.append_user("Hello")
        wm.append_assistant("Hi")
        assert len(wm.get_history()) == 2
        wm.clear_session()
        assert wm.get_history() == []

    def test_conversation_history_ordering(self):
        wm = WorkingMemory()
        wm.append_user("Question")
        wm.append_assistant("Answer")
        history = wm.get_history()
        assert history[0]["role"] == "user"
        assert history[1]["role"] == "assistant"

    def test_clear_history_does_not_clear_store(self):
        wm = WorkingMemory()
        wm.write("key", "value")
        wm.append_user("msg")
        wm.clear_history()
        assert wm.read("key") == "value"
        assert wm.get_history() == []

    def test_get_context_for_prompt_all_keys(self):
        wm = WorkingMemory()
        wm.write("x", 1)
        wm.write("y", 2)
        ctx = wm.get_context_for_prompt()
        assert ctx == {"x": 1, "y": 2}

    def test_get_context_for_prompt_selected_keys(self):
        wm = WorkingMemory()
        wm.write("x", 1)
        wm.write("y", 2)
        ctx = wm.get_context_for_prompt(["x"])
        assert ctx == {"x": 1}
        assert "y" not in ctx

    def test_get_context_for_prompt_missing_key_skipped(self):
        wm = WorkingMemory()
        wm.write("x", 1)
        ctx = wm.get_context_for_prompt(["x", "missing"])
        assert "missing" not in ctx


# ---------------------------------------------------------------------------
# Episodic Memory (PostgreSQL-backed longterm_kv — migrated from n8n Data
# Store per ADR-004; mocked at the get_connection() boundary, not via
# constructor injection — EpisodicMemory takes no constructor arguments).
# ---------------------------------------------------------------------------

class TestEpisodicMemory:
    def _mock_conn(self, fetchone_return=None):
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = fetchone_return
        mock_cursor.__enter__.return_value = mock_cursor
        mock_cursor.__exit__.return_value = False

        mock_conn = MagicMock()
        mock_conn.cursor.return_value = mock_cursor
        mock_conn.__enter__.return_value = mock_conn
        mock_conn.__exit__.return_value = False
        return mock_conn, mock_cursor

    def test_store_creates_record(self):
        from src.memory.episodic import EpisodicMemory

        mock_conn, mock_cursor = self._mock_conn()

        with patch("src.memory.episodic.get_connection", return_value=mock_conn):
            em = EpisodicMemory()
            em.write("candidate_company:abc", {"company_name": "Acme"})

        mock_cursor.execute.assert_called_once()
        assert "INSERT INTO longterm_kv" in mock_cursor.execute.call_args.args[0]

    def test_retrieve_returns_stored_record(self):
        from src.memory.episodic import EpisodicMemory

        mock_conn, _ = self._mock_conn(
            fetchone_return=[{"company_name": "Acme", "domain": "acme.co.uk"}]
        )

        with patch("src.memory.episodic.get_connection", return_value=mock_conn):
            em = EpisodicMemory()
            result = em.read("candidate_company:abc")

        assert result["company_name"] == "Acme"

    def test_retrieve_missing_key_returns_none(self):
        from src.memory.episodic import EpisodicMemory

        mock_conn, _ = self._mock_conn(fetchone_return=None)

        with patch("src.memory.episodic.get_connection", return_value=mock_conn):
            em = EpisodicMemory()
            result = em.read("candidate_company:nonexistent")

        assert result is None


# ---------------------------------------------------------------------------
# Long-Term Memory — get_digital_employee_by_capability
# ---------------------------------------------------------------------------

class TestLongTermMemoryDELibrary:
    @patch("src.memory.longterm.get_connection")
    def test_get_digital_employee_by_capability_returns_list(self, mock_conn):
        from src.memory.longterm import LongTermMemory

        mock_cur = MagicMock()
        mock_cur.description = [("id",), ("name",), ("expected_roi_category",), ("applicable_industries",)]
        mock_cur.fetchall.return_value = [
            ("de-001", "BDS-001", "high", '["legal", "finance"]'),
        ]
        mock_cur.__enter__ = lambda s: s
        mock_cur.__exit__ = MagicMock(return_value=False)

        mock_conn_obj = MagicMock()
        mock_conn_obj.cursor.return_value = mock_cur
        mock_conn_obj.__enter__ = lambda s: s
        mock_conn_obj.__exit__ = MagicMock(return_value=False)
        mock_conn.return_value = mock_conn_obj

        ltm = LongTermMemory()
        results = ltm.get_digital_employee_by_capability("administrative_overhead", "legal")

        assert isinstance(results, list)
        assert len(results) >= 1

    @patch("src.memory.longterm.get_connection")
    def test_get_digital_employee_by_capability_empty_when_no_match(self, mock_conn):
        from src.memory.longterm import LongTermMemory

        mock_cur = MagicMock()
        mock_cur.description = [("id",), ("name",), ("expected_roi_category",), ("applicable_industries",)]
        mock_cur.fetchall.return_value = []
        mock_cur.__enter__ = lambda s: s
        mock_cur.__exit__ = MagicMock(return_value=False)

        mock_conn_obj = MagicMock()
        mock_conn_obj.cursor.return_value = mock_cur
        mock_conn_obj.__enter__ = lambda s: s
        mock_conn_obj.__exit__ = MagicMock(return_value=False)
        mock_conn.return_value = mock_conn_obj

        ltm = LongTermMemory()
        results = ltm.get_digital_employee_by_capability("unknown_category", "unknown_industry")

        assert results == []

    @patch("src.memory.longterm.get_connection")
    def test_longterm_write_and_read_kv(self, mock_conn):
        from src.memory.longterm import LongTermMemory
        import json as _json

        mock_cur = MagicMock()
        mock_cur.fetchone.return_value = (_json.dumps({"setting": "value"}),)
        mock_cur.__enter__ = lambda s: s
        mock_cur.__exit__ = MagicMock(return_value=False)

        mock_conn_obj = MagicMock()
        mock_conn_obj.cursor.return_value = mock_cur
        mock_conn_obj.__enter__ = lambda s: s
        mock_conn_obj.__exit__ = MagicMock(return_value=False)
        mock_conn.return_value = mock_conn_obj

        ltm = LongTermMemory()
        result = ltm.read("some_key")

        assert result == {"setting": "value"}
