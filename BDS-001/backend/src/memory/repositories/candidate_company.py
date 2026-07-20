"""Session-scoped CandidateCompany repository for BDS-001.

Candidate companies live in the n8n Data Store (episodic session layer)
during Stage 2 discovery and Stage 3 qualification. They are NOT persisted
to PostgreSQL — only QualifiedCompanies that pass ICP screening are promoted
to the long-term store.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Literal

from src.tools.n8n_client import N8NClient
from src.utils.logging import get_logger

log = get_logger(__name__)

QualificationStatus = Literal["pending", "qualified", "rejected", "duplicate"]

_STORE_PREFIX = "candidate_company"


class CandidateCompanyRepository:
    """CRUD for session-scoped CandidateCompany records in n8n Data Store."""

    def __init__(
        self,
        n8n: N8NClient | None = None,
        store_id: str = "bds001-session",
    ) -> None:
        self._n8n = n8n or N8NClient()
        self._store_id = store_id

    def _key(self, record_id: str) -> str:
        return f"{_STORE_PREFIX}:{record_id}"

    def create_batch(
        self,
        assignment_id: str,
        companies: list[dict],
    ) -> list[dict]:
        """Persist a batch of discovered candidate companies.

        Each company dict should have: company_name, company_domain,
        source_url, source_title, discovered_at (optional).

        Returns list of created records with generated IDs.
        """
        created = []
        for company in companies:
            record_id = str(uuid.uuid4())
            record = {
                "id": record_id,
                "assignment_id": assignment_id,
                "company_name": company["company_name"],
                "company_domain": company.get("company_domain", ""),
                "source_url": company.get("source_url", ""),
                "source_title": company.get("source_title", ""),
                "qualification_status": "pending",
                "rejection_reason": None,
                "duplicate_of_id": None,
                "priority_score": None,
                "discovered_at": company.get(
                    "discovered_at",
                    datetime.now(timezone.utc).isoformat(),
                ),
            }
            self._n8n.create_record(self._store_id, self._key(record_id), record)
            created.append(record)
            log.info(
                "Candidate company created",
                extra={"assignment_id": assignment_id, "domain": record["company_domain"]},
            )
        return created

    def get_pending(self, assignment_id: str) -> list[dict]:
        """Return all pending candidate companies for the given assignment."""
        all_records = self._n8n.get_records(self._store_id)
        return [
            r["data"]
            for r in all_records
            if r.get("key", "").startswith(_STORE_PREFIX)
            and r["data"].get("assignment_id") == assignment_id
            and r["data"].get("qualification_status") == "pending"
        ]

    def get_all_for_assignment(self, assignment_id: str) -> list[dict]:
        """Return all candidate companies (any status) for an assignment."""
        all_records = self._n8n.get_records(self._store_id)
        return [
            r["data"]
            for r in all_records
            if r.get("key", "").startswith(_STORE_PREFIX)
            and r["data"].get("assignment_id") == assignment_id
        ]

    def update_qualification_status(
        self,
        record_id: str,
        status: QualificationStatus,
        rejection_reason: str | None = None,
        duplicate_of_id: str | None = None,
        priority_score: float | None = None,
    ) -> dict:
        """Update qualification outcome for a single candidate company."""
        existing = self._n8n.get_records(self._store_id)
        key = self._key(record_id)
        record = next(
            (r["data"] for r in existing if r.get("key") == key),
            None,
        )
        if not record:
            raise ValueError(f"CandidateCompany {record_id} not found")

        record["qualification_status"] = status
        if rejection_reason is not None:
            record["rejection_reason"] = rejection_reason
        if duplicate_of_id is not None:
            record["duplicate_of_id"] = duplicate_of_id
        if priority_score is not None:
            record["priority_score"] = priority_score

        self._n8n.update_record(self._store_id, key, record)
        return record

    def clear_session(self, assignment_id: str) -> int:
        """Delete all candidate companies for a completed assignment.

        Returns the number of records deleted.
        """
        all_records = self._n8n.get_records(self._store_id)
        deleted = 0
        for r in all_records:
            if (
                r.get("key", "").startswith(_STORE_PREFIX)
                and r["data"].get("assignment_id") == assignment_id
            ):
                self._n8n.delete_record(self._store_id, r["key"])
                deleted += 1
        log.info(
            "Session cleared",
            extra={"assignment_id": assignment_id, "deleted": deleted},
        )
        return deleted
