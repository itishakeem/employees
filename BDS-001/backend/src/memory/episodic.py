"""Episodic memory layer for BDS-001 — backed by n8n Data Store.

Stores completed discovery records and the company registry used for
duplicate detection across sessions. All records are keyed by company
domain for exact-match lookup; name-fuzzy search is performed in-process
using rapidfuzz.
"""
from __future__ import annotations

from typing import Any

from rapidfuzz import fuzz

from src.memory import MemoryLayer
from src.tools.n8n_client import N8NClient

_DISCOVERY_STORE = "bds001-discoveries"
_DOMAIN_STORE = "bds001-domain-registry"


class EpisodicMemory(MemoryLayer):
    def __init__(self, n8n: N8NClient) -> None:
        self._n8n = n8n

    # ------------------------------------------------------------------
    # MemoryLayer interface (generic key/value)
    # ------------------------------------------------------------------

    def read(self, key: str) -> Any | None:
        records = self._n8n.get_records(_DISCOVERY_STORE, {"key": key})
        if records:
            return records[0].get("value")
        return None

    def write(self, key: str, value: Any) -> None:
        self._n8n.upsert_record(_DISCOVERY_STORE, key, value)

    def delete(self, key: str) -> None:
        try:
            self._n8n.delete_record(_DISCOVERY_STORE, key)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Discovery-specific operations
    # ------------------------------------------------------------------

    def store_discovery(self, company_domain: str, record: dict) -> None:
        """Persist a completed discovery record keyed by company domain."""
        self._n8n.upsert_record(_DOMAIN_STORE, company_domain, record)

    def get_by_domain(self, domain: str) -> dict | None:
        """Exact domain match. Returns the stored discovery record or None."""
        records = self._n8n.get_records(_DOMAIN_STORE, {"key": domain})
        if records:
            return records[0].get("value")
        return None

    def get_by_name_fuzzy(
        self,
        company_name: str,
        industry: str | None = None,
        threshold: float = 0.85,
    ) -> list[dict]:
        """Fuzzy name match using token sort ratio.

        Returns all past discovery records whose company_name fuzzy-matches
        *company_name* at or above *threshold*. Optionally filters by
        industry before scoring to reduce false positives.
        """
        all_records = self._n8n.get_records(_DOMAIN_STORE)
        matches: list[dict] = []

        normalised_query = _normalise_name(company_name)

        for record in all_records:
            value = record.get("value", {})
            stored_name = value.get("company_name", "")
            stored_industry = value.get("industry", "")

            if industry and stored_industry.lower() != industry.lower():
                continue

            score = fuzz.token_sort_ratio(
                normalised_query, _normalise_name(stored_name)
            ) / 100.0

            if score >= threshold:
                matches.append({**value, "_fuzzy_score": score})

        return matches

    def list_all(self) -> list[dict]:
        """Return all stored discovery records (for weekly summary)."""
        return [r.get("value", {}) for r in self._n8n.get_records(_DOMAIN_STORE)]


def _normalise_name(name: str) -> str:
    """Strip common legal suffixes and lowercase for fuzzy comparison."""
    suffixes = [
        " ltd", " limited", " llc", " inc", " incorporated",
        " corp", " corporation", " pty", " pty ltd", " plc",
        " gmbh", " ag", " bv",
    ]
    lower = name.lower().strip()
    for suffix in suffixes:
        if lower.endswith(suffix):
            lower = lower[: -len(suffix)].strip()
    return lower
