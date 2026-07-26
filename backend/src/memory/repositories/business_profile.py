"""BusinessProfile repository for BDS-001.

Schema (actual):
  id, qualified_company_id, assignment_id,
  products_services (text[]), revenue_model (text), customer_segments (text[]),
  company_size_estimate (text), growth_stage (enum: startup|growth|established|enterprise),
  digital_presence_summary (text), sources (jsonb, CHECK ≥1),
  confidence_score (numeric 0-1), information_age_flag (boolean),
  researched_at (timestamptz, default now())
"""
from __future__ import annotations

import decimal
import json
import uuid
from datetime import datetime, timezone

from src.memory.db import get_connection
from src.utils.logging import get_logger

log = get_logger(__name__)

_VALID_GROWTH_STAGES = {"startup", "growth", "established", "enterprise"}
# Map legacy values the LLM might return → valid enum values
_STAGE_MAP = {"mature": "established", "early": "startup", "scale": "growth"}


def _norm_growth_stage(raw: str) -> str:
    s = (raw or "").lower().strip()
    if s in _VALID_GROWTH_STAGES:
        return s
    return _STAGE_MAP.get(s, "established")


def _normalize(record: dict) -> dict:
    """Convert psycopg2 types to JSON-serializable Python primitives."""
    out = {}
    for k, v in record.items():
        if v is None:
            out[k] = v
        elif hasattr(v, "isoformat"):
            out[k] = v.isoformat()
        elif hasattr(v, "hex"):
            out[k] = str(v)
        elif isinstance(v, decimal.Decimal):
            out[k] = float(v)
        else:
            out[k] = v
    return out


class BusinessProfileRepository:

    def create(
        self,
        qualified_company_id: str,
        assignment_id: str,
        products_services: list[str],
        revenue_model: str,
        customer_segments: list[str],
        company_size_estimate: str,
        growth_stage: str,
        sources: list[dict],
        confidence_score: float,
        information_age_flag: bool = False,
        digital_presence_summary: str = "",
        # Legacy kwargs accepted for API compat — not stored (columns don't exist)
        workflow_summary: str | None = None,
        customer_journey_summary: str | None = None,
        communication_methods: list[str] | None = None,
        administrative_processes: list[str] | None = None,
    ) -> dict:
        """Insert a new BusinessProfile. Returns fully JSON-serializable dict."""
        if not sources:
            raise ValueError("BusinessProfile requires at least one source citation")

        record_id = str(uuid.uuid4())
        safe_stage = _norm_growth_stage(growth_stage)
        # Ensure lists contain only strings
        products_list = [str(p) for p in (products_services or ["Unknown"])]
        segments_list = [str(s) for s in (customer_segments or [])]

        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO business_profiles (
                        id, qualified_company_id, assignment_id,
                        products_services, revenue_model, customer_segments,
                        company_size_estimate, growth_stage,
                        digital_presence_summary, sources,
                        confidence_score, information_age_flag, researched_at
                    ) VALUES (
                        %s, %s, %s,
                        %s, %s, %s,
                        %s, %s::growth_stage,
                        %s, %s::jsonb,
                        %s, %s, %s
                    ) RETURNING *;
                    """,
                    (
                        record_id,
                        qualified_company_id,
                        assignment_id,
                        products_list,           # text[] — pass Python list directly
                        revenue_model or "",
                        segments_list,           # text[]
                        company_size_estimate or "",
                        safe_stage,
                        digital_presence_summary or "",
                        json.dumps(sources),
                        min(max(float(confidence_score), 0.0), 1.0),
                        information_age_flag,
                        datetime.now(timezone.utc),
                    ),
                )
                row = cur.fetchone()
                cols = [d[0] for d in cur.description]
                record = _normalize(dict(zip(cols, row)))

        log.info(
            "BusinessProfile created",
            extra={
                "qualified_company_id": qualified_company_id,
                "confidence_score": confidence_score,
                "source_count": len(sources),
            },
        )
        return record

    def get_by_qualified_company(self, qualified_company_id: str) -> dict | None:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM business_profiles WHERE qualified_company_id = %s ORDER BY researched_at DESC LIMIT 1;",
                    (qualified_company_id,),
                )
                row = cur.fetchone()
                if not row:
                    return None
                cols = [d[0] for d in cur.description]
                return _normalize(dict(zip(cols, row)))

    def get_by_id(self, record_id: str) -> dict:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM business_profiles WHERE id = %s;", (record_id,))
                row = cur.fetchone()
                if not row:
                    raise ValueError(f"BusinessProfile {record_id} not found")
                cols = [d[0] for d in cur.description]
                return _normalize(dict(zip(cols, row)))
