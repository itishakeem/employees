"""QualifiedCompany repository for BDS-001.

Promotes CandidateCompanies that pass ICP screening into the
long-term PostgreSQL store (qualified_companies table).

Schema columns: id, assignment_id, candidate_id, company_name, company_domain,
  industry, geographic_region, legitimacy_verified, operational_status,
  priority_score, qualified_at, previously_researched, prior_discovery_id
"""
from __future__ import annotations

import decimal
import uuid
from datetime import datetime, timezone

from src.memory.db import get_connection
from src.utils.logging import get_logger

log = get_logger(__name__)


def _normalize(record: dict) -> dict:
    """Convert psycopg2 types to JSON-serializable Python primitives."""
    out = {}
    for k, v in record.items():
        if v is None:
            out[k] = v
        elif hasattr(v, "isoformat"):        # datetime, date
            out[k] = v.isoformat()
        elif hasattr(v, "hex"):              # UUID
            out[k] = str(v)
        elif isinstance(v, decimal.Decimal):
            out[k] = float(v)
        else:
            out[k] = v
    return out


class QualifiedCompanyRepository:

    def create_from_candidate(
        self,
        candidate: dict,
        assignment_id: str,
        icp_id: str = "",              # accepted for API compat — not stored (no column)
        priority_score: float = 0.0,
        qualification_notes: str | None = None,  # not stored (no column)
        geographic_region: str = "",
    ) -> dict:
        """Promote a candidate to a qualified company.

        Returns a fully JSON-serializable QualifiedCompany dict.
        """
        record_id = str(uuid.uuid4())
        candidate_id = candidate.get("id", str(uuid.uuid4()))
        company_name = candidate["company_name"]
        company_domain = candidate.get("company_domain", "")
        industry = candidate.get("industry", candidate.get("apparent_industry", "unknown"))
        geo_region = geographic_region or candidate.get("apparent_region", "")

        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO qualified_companies (
                        id, assignment_id, candidate_id,
                        company_name, company_domain, industry, geographic_region,
                        priority_score, operational_status, qualified_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'uncertain', %s)
                    ON CONFLICT (company_domain, assignment_id) DO UPDATE
                        SET priority_score = EXCLUDED.priority_score,
                            qualified_at   = EXCLUDED.qualified_at
                    RETURNING *;
                    """,
                    (
                        record_id, assignment_id, candidate_id,
                        company_name, company_domain, industry, geo_region,
                        min(max(float(priority_score), 0.0), 1.0),
                        datetime.now(timezone.utc),
                    ),
                )
                row = cur.fetchone()
                cols = [d[0] for d in cur.description]
                record = _normalize(dict(zip(cols, row)))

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
        order_clause = "ORDER BY priority_score DESC" if order_by_priority else ""
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT * FROM qualified_companies WHERE assignment_id = %s {order_clause};",
                    (assignment_id,),
                )
                cols = [d[0] for d in cur.description]
                return [_normalize(dict(zip(cols, row))) for row in cur.fetchall()]

    def get_by_domain(self, company_domain: str) -> dict | None:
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
                return _normalize(dict(zip(cols, row)))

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
                return _normalize(dict(zip(cols, row)))

    def update_priority_score(self, record_id: str, priority_score: float) -> dict:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE qualified_companies SET priority_score = %s WHERE id = %s RETURNING *;",
                    (min(max(float(priority_score), 0.0), 1.0), record_id),
                )
                row = cur.fetchone()
                if not row:
                    raise ValueError(f"QualifiedCompany {record_id} not found")
                cols = [d[0] for d in cur.description]
                return _normalize(dict(zip(cols, row)))
