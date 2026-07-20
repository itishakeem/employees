"""QualifiedCompany repository for BDS-001.

Promotes CandidateCompanies that pass ICP screening into the
long-term PostgreSQL store (qualified_companies table).
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from src.memory.db import get_connection
from src.utils.logging import get_logger

log = get_logger(__name__)


class QualifiedCompanyRepository:
    """CRUD for QualifiedCompany records in PostgreSQL."""

    def create_from_candidate(
        self,
        candidate: dict,
        assignment_id: str,
        icp_id: str,
        priority_score: float = 0.0,
        qualification_notes: str | None = None,
    ) -> dict:
        """Promote a candidate to a qualified company.

        Args:
            candidate: CandidateCompany dict (must have company_name, company_domain, industry).
            assignment_id: The assignment this company is being researched for.
            icp_id: The ICP version used for qualification.
            priority_score: Float 0–1 computed by priority_scorer.
            qualification_notes: Optional reasoning captured from Claude.

        Returns:
            Inserted QualifiedCompany record dict.
        """
        record_id = str(uuid.uuid4())
        company_name = candidate["company_name"]
        company_domain = candidate.get("company_domain", "")
        industry = candidate.get("industry", "")

        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO qualified_companies (
                        id, assignment_id, icp_id,
                        company_name, company_domain, industry,
                        priority_score, qualification_notes,
                        operational_status, qualified_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'active', %s)
                    RETURNING *;
                    """,
                    (
                        record_id,
                        assignment_id,
                        icp_id,
                        company_name,
                        company_domain,
                        industry,
                        priority_score,
                        qualification_notes,
                        datetime.now(timezone.utc),
                    ),
                )
                row = cur.fetchone()
                cols = [d[0] for d in cur.description]
                record = dict(zip(cols, row))

        log.info(
            "Company qualified",
            extra={
                "assignment_id": assignment_id,
                "company": company_name,
                "domain": company_domain,
                "priority_score": priority_score,
            },
        )
        return record

    def get_by_assignment(
        self,
        assignment_id: str,
        order_by_priority: bool = True,
    ) -> list[dict]:
        """Return all qualified companies for an assignment, optionally sorted by priority."""
        order_clause = "ORDER BY priority_score DESC" if order_by_priority else ""
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT * FROM qualified_companies WHERE assignment_id = %s {order_clause};",
                    (assignment_id,),
                )
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]

    def get_by_domain(self, company_domain: str) -> dict | None:
        """Look up a qualified company by exact domain match (cross-assignment)."""
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM qualified_companies WHERE company_domain = %s LIMIT 1;",
                    (company_domain,),
                )
                row = cur.fetchone()
                if not row:
                    return None
                cols = [d[0] for d in cur.description]
                return dict(zip(cols, row))

    def get_by_id(self, record_id: str) -> dict:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM qualified_companies WHERE id = %s;",
                    (record_id,),
                )
                row = cur.fetchone()
                if not row:
                    raise ValueError(f"QualifiedCompany {record_id} not found")
                cols = [d[0] for d in cur.description]
                return dict(zip(cols, row))

    def update_priority_score(self, record_id: str, priority_score: float) -> dict:
        """Update the priority score for a qualified company."""
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE qualified_companies SET priority_score = %s WHERE id = %s RETURNING *;",
                    (priority_score, record_id),
                )
                row = cur.fetchone()
                if not row:
                    raise ValueError(f"QualifiedCompany {record_id} not found")
                cols = [d[0] for d in cur.description]
                return dict(zip(cols, row))
