"""DigitalEmployeeOpportunity repository for BDS-001.

Enforces: recommended_capability must be a business capability description,
not a technology product name (e.g. "Automated intake triage" not "GPT-4").
"""
from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone

from src.memory.db import get_connection
from src.utils.logging import get_logger

log = get_logger(__name__)

# Technology product names that must NOT appear as a recommended_capability
_TECH_PRODUCT_PATTERNS = [
    r"\bgpt-?\d\b", r"\bchatgpt\b", r"\bclaude\b", r"\bgemini\b", r"\bllm\b",
    r"\bai model\b", r"\bai tool\b", r"\bmachine learning model\b",
    r"\bpython\b", r"\bsalesforce\b", r"\bhubspot\b", r"\bzapier\b",
    r"\bn8n\b", r"\bmake\.com\b", r"\bworkato\b", r"\bopenai\b",
    r"\banthropic\b", r"\bcohere\b",
]


def _is_business_capability(capability: str) -> bool:
    """Return True if capability describes a business outcome, not a technology."""
    lower = capability.lower()
    for pattern in _TECH_PRODUCT_PATTERNS:
        if re.search(pattern, lower):
            return False
    return True


class TechProductCapabilityError(ValueError):
    """Raised when recommended_capability names a technology product instead of a business capability."""


class OpportunityRepository:

    def create(
        self,
        qualified_company_id: str,
        assignment_id: str,
        bottleneck_id: str,
        digital_employee_name: str,
        recommended_capability: str,
        value_dimensions: list[str],
        expected_business_outcome: str,
        priority: str = "medium",
        confidence_score: float = 0.0,
    ) -> dict:
        """Insert a DigitalEmployeeOpportunity record.

        Raises TechProductCapabilityError if recommended_capability names
        a specific technology product.
        """
        if not _is_business_capability(recommended_capability):
            raise TechProductCapabilityError(
                f"recommended_capability '{recommended_capability}' appears to name a technology "
                "product. Use a business capability description instead "
                "(e.g. 'Automated contract intake triage' not 'GPT-4 integration')."
            )

        valid_priorities = {"high", "medium", "low"}
        if priority not in valid_priorities:
            priority = "medium"

        record_id = str(uuid.uuid4())
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO digital_employee_opportunities (
                        id, qualified_company_id, assignment_id, bottleneck_id,
                        digital_employee_id, digital_employee_name, recommended_capability,
                        value_dimensions, expected_business_outcome,
                        priority, confidence_score, identified_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING *;
                    """,
                    (
                        record_id,
                        qualified_company_id,
                        assignment_id,
                        bottleneck_id,
                        "bds-001",                  # digital_employee_id FK
                        digital_employee_name,
                        recommended_capability,
                        [str(v) for v in (value_dimensions or [])],  # text[] — pass list
                        expected_business_outcome,
                        priority,
                        min(max(float(confidence_score), 0.0), 1.0),
                        datetime.now(timezone.utc),
                    ),
                )
                row = cur.fetchone()
                cols = [d[0] for d in cur.description]
                record = dict(zip(cols, row))

        log.info(
            "Opportunity created",
            extra={
                "assignment_id": assignment_id,
                "bottleneck_id": bottleneck_id,
                "priority": priority,
            },
        )
        return record

    def get_by_bottleneck(self, bottleneck_id: str) -> list[dict]:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM digital_employee_opportunities WHERE bottleneck_id = %s ORDER BY priority DESC;",
                    (bottleneck_id,),
                )
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]

    def get_by_assignment(self, assignment_id: str) -> list[dict]:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM digital_employee_opportunities WHERE assignment_id = %s ORDER BY priority DESC, confidence_score DESC;",
                    (assignment_id,),
                )
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]

    def get_by_id(self, record_id: str) -> dict:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM digital_employee_opportunities WHERE id = %s;",
                    (record_id,),
                )
                row = cur.fetchone()
                if not row:
                    raise ValueError(f"Opportunity {record_id} not found")
                cols = [d[0] for d in cur.description]
                return dict(zip(cols, row))

