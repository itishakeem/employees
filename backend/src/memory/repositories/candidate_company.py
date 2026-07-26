"""Session-scoped CandidateCompany repository for BDS-001.

Candidate companies are persisted in PostgreSQL during Stage 2 discovery and
Stage 3 qualification. Qualified candidates are promoted to the
qualified_companies table; rejected/duplicate ones stay here for audit.

Previously backed by n8n Data Store — migrated to PostgreSQL when n8n was
removed from the active runtime (ADR-004). See migration 009.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Literal

from src.memory.db import get_connection
from src.utils.logging import get_logger

log = get_logger(__name__)

QualificationStatus = Literal["pending", "qualified", "rejected", "duplicate"]


class CandidateCompanyRepository:
    """CRUD for session-scoped CandidateCompany records in PostgreSQL."""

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
        with get_connection() as conn:
            with conn.cursor() as cur:
                for company in companies:
                    record_id = str(uuid.uuid4())
                    discovered_at = company.get(
                        "discovered_at",
                        datetime.now(timezone.utc).isoformat(),
                    )
                    cur.execute(
                        """
                        INSERT INTO candidate_companies
                            (id, assignment_id, company_name, company_domain,
                             source_url, source_title, qualification_status, discovered_at,
                             apparent_industry, apparent_region, size_signal,
                             icp_match_signal, exclusion_flag)
                        VALUES (%s, %s, %s, %s, %s, %s, 'pending', %s, %s, %s, %s, %s, %s)
                        RETURNING id, assignment_id, company_name, company_domain,
                                  source_url, source_title, qualification_status,
                                  rejection_reason, duplicate_of_id, priority_score,
                                  discovered_at, apparent_industry, apparent_region,
                                  size_signal, icp_match_signal, exclusion_flag;
                        """,
                        (
                            record_id,
                            assignment_id,
                            company.get("company_name", ""),
                            company.get("company_domain", ""),
                            company.get("source_url", ""),
                            company.get("source_title", ""),
                            discovered_at,
                            company.get("apparent_industry", ""),
                            company.get("apparent_region", ""),
                            company.get("size_signal", ""),
                            company.get("icp_match_signal", "low"),
                            company.get("exclusion_flag"),
                        ),
                    )
                    row = cur.fetchone()
                    cols = [d[0] for d in cur.description]
                    record = dict(zip(cols, row))
                    record["id"] = str(record["id"])
                    record["assignment_id"] = str(record["assignment_id"])
                    created.append(record)
                    log.info(
                        "Candidate company created",
                        extra={
                            "assignment_id": assignment_id,
                            "domain": record["company_domain"],
                        },
                    )
        return created

    def get_pending(self, assignment_id: str) -> list[dict]:
        """Return all pending candidate companies for the given assignment."""
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, assignment_id, company_name, company_domain,
                           source_url, source_title, qualification_status,
                           rejection_reason, duplicate_of_id, priority_score,
                           discovered_at, apparent_industry, apparent_region,
                           size_signal, icp_match_signal, exclusion_flag
                    FROM candidate_companies
                    WHERE assignment_id = %s AND qualification_status = 'pending';
                    """,
                    (assignment_id,),
                )
                cols = [d[0] for d in cur.description]
                rows = cur.fetchall()
        return [_row_to_dict(cols, r) for r in rows]

    def get_all_for_assignment(self, assignment_id: str) -> list[dict]:
        """Return all candidate companies (any status) for an assignment."""
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, assignment_id, company_name, company_domain,
                           source_url, source_title, qualification_status,
                           rejection_reason, duplicate_of_id, priority_score,
                           discovered_at, apparent_industry, apparent_region,
                           size_signal, icp_match_signal, exclusion_flag
                    FROM candidate_companies
                    WHERE assignment_id = %s;
                    """,
                    (assignment_id,),
                )
                cols = [d[0] for d in cur.description]
                rows = cur.fetchall()
        return [_row_to_dict(cols, r) for r in rows]

    def update_qualification_status(
        self,
        record_id: str,
        status: QualificationStatus,
        rejection_reason: str | None = None,
        duplicate_of_id: str | None = None,
        priority_score: float | None = None,
    ) -> dict:
        """Update qualification outcome for a single candidate company."""
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE candidate_companies
                    SET qualification_status = %s,
                        rejection_reason     = COALESCE(%s, rejection_reason),
                        duplicate_of_id      = COALESCE(%s::uuid, duplicate_of_id),
                        priority_score       = COALESCE(%s, priority_score)
                    WHERE id = %s
                    RETURNING id, assignment_id, company_name, company_domain,
                              source_url, source_title, qualification_status,
                              rejection_reason, duplicate_of_id, priority_score,
                              discovered_at;
                    """,
                    (
                        status,
                        rejection_reason,
                        duplicate_of_id,
                        priority_score,
                        record_id,
                    ),
                )
                row = cur.fetchone()
                if not row:
                    raise ValueError(f"CandidateCompany {record_id} not found")
                cols = [d[0] for d in cur.description]
        return _row_to_dict(cols, row)

    def clear_session(self, assignment_id: str) -> int:
        """Delete all candidate companies for a completed assignment.

        Returns the number of records deleted.
        """
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "DELETE FROM candidate_companies WHERE assignment_id = %s;",
                    (assignment_id,),
                )
                deleted = cur.rowcount
        log.info(
            "Session cleared",
            extra={"assignment_id": assignment_id, "deleted": deleted},
        )
        return deleted


def _row_to_dict(cols: list[str], row: tuple) -> dict:
    """Convert a psycopg2 row tuple to a fully JSON-serializable dict.

    Converts UUID → str, datetime/date → ISO string, Decimal → float
    so stage workflows can safely call json.dumps() on candidate dicts.
    """
    import decimal
    record = dict(zip(cols, row))
    for key, value in list(record.items()):
        if value is None:
            continue
        if hasattr(value, "isoformat"):        # datetime, date, time
            record[key] = value.isoformat()
        elif hasattr(value, "hex"):            # UUID
            record[key] = str(value)
        elif isinstance(value, decimal.Decimal):
            record[key] = float(value)
    return record
