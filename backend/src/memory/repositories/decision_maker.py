"""DecisionMakerProfile repository for BDS-001.

Stores publicly-sourced stakeholder profiles for qualified companies.

Security constraint: public_contact_info MUST only contain information
available without authentication or paid access. This is enforced at the
repository layer by checking for private-data patterns.
"""
from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone

from src.memory.db import get_connection
from src.utils.logging import get_logger

log = get_logger(__name__)

# Patterns that suggest private / paid-data sourcing
_PRIVATE_DATA_PATTERNS = [
    r"@(?!linkedin\.com|twitter\.com|x\.com)",  # email addresses (non-social)
    r"\+\d{7,}",                                  # phone numbers
    r"apollo\.io",
    r"hunter\.io",
    r"zoominfo\.com",
    r"clearbit\.com",
]


_VALID_ROLE_CATEGORIES = {"founder", "ceo", "owner", "director", "operations_manager", "department_manager", "other"}
_ROLE_CATEGORY_MAP = {
    "executive": "ceo", "manager": "department_manager",
    "operations": "operations_manager", "co-founder": "founder",
    "co_founder": "founder", "c-suite": "ceo", "c_suite": "ceo",
    "vp": "director", "vice president": "director",
}


def _norm_role_category(raw: str) -> str:
    s = (raw or "").lower().strip()
    if s in _VALID_ROLE_CATEGORIES:
        return s
    return _ROLE_CATEGORY_MAP.get(s, "other")


def _is_public_contact_info(value: str | None) -> bool:
    """Return True if value contains no private-data patterns."""
    if not value:
        return True
    for pattern in _PRIVATE_DATA_PATTERNS:
        if re.search(pattern, value, re.IGNORECASE):
            return False
    return True


class PrivateContactInfoError(ValueError):
    """Raised when public_contact_info contains private / paid-data."""


class DecisionMakerRepository:

    def create_batch(
        self,
        qualified_company_id: str,
        assignment_id: str,
        decision_makers: list[dict],
    ) -> list[dict]:
        """Insert multiple DecisionMakerProfile records.

        Each dict should have: full_name, role, role_category,
        source_url, confidence_score, and optionally linkedin_url,
        public_contact_info.

        Raises PrivateContactInfoError if any public_contact_info
        contains private-data patterns.
        """
        if not decision_makers:
            return []

        created = []
        with get_connection() as conn:
            for dm in decision_makers:
                contact_info = dm.get("public_contact_info")
                if not _is_public_contact_info(contact_info):
                    raise PrivateContactInfoError(
                        f"public_contact_info for {dm.get('full_name', '?')} "
                        "contains private/paid-data patterns and cannot be stored"
                    )

                record_id = str(uuid.uuid4())
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO decision_maker_profiles (
                            id, qualified_company_id, assignment_id,
                            full_name, role, role_category,
                            linkedin_url, public_contact_info,
                            source_url, confidence_score, identified_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        RETURNING *;
                        """,
                        (
                            record_id,
                            qualified_company_id,
                            assignment_id,
                            dm["full_name"],
                            dm.get("role", ""),
                            _norm_role_category(dm.get("role_category", "other")),
                            dm.get("linkedin_url"),
                            contact_info,
                            dm.get("source_url", ""),
                            dm.get("confidence_score", 0.0),
                            datetime.now(timezone.utc),
                        ),
                    )
                    row = cur.fetchone()
                    cols = [d[0] for d in cur.description]
                    created.append(dict(zip(cols, row)))

        log.info(
            "DecisionMakers created",
            extra={
                "qualified_company_id": qualified_company_id,
                "count": len(created),
            },
        )
        return created

    def get_by_qualified_company(self, qualified_company_id: str) -> list[dict]:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM decision_maker_profiles WHERE qualified_company_id = %s ORDER BY confidence_score DESC;",
                    (qualified_company_id,),
                )
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]

    def get_by_assignment(self, assignment_id: str) -> list[dict]:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM decision_maker_profiles WHERE assignment_id = %s ORDER BY confidence_score DESC;",
                    (assignment_id,),
                )
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in cur.fetchall()]

