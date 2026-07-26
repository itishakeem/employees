"""Base pytest fixtures shared across all test suites."""
import os
import uuid
from datetime import date, datetime
from unittest.mock import MagicMock, AsyncMock

import pytest


# ---------------------------------------------------------------------------
# Environment defaults (override with actual .env for integration tests)
# ---------------------------------------------------------------------------

os.environ.setdefault("ANTHROPIC_API_KEY", "test-key")
os.environ.setdefault("CLAUDE_MODEL", "claude-sonnet-4-6")
os.environ.setdefault("TAVILY_API_KEY", "test-key")
os.environ.setdefault("POSTGRES_HOST", "localhost")
os.environ.setdefault("POSTGRES_PORT", "5432")
os.environ.setdefault("POSTGRES_DB", "bds001_test")
os.environ.setdefault("POSTGRES_USER", "bds001")
os.environ.setdefault("POSTGRES_PASSWORD", "test")
os.environ.setdefault("N8N_HOST", "http://localhost:5678")
os.environ.setdefault("N8N_API_KEY", "test-key")
os.environ.setdefault("ESCALATION_CHANNEL", "email")
os.environ.setdefault("ESCALATION_EMAIL", "test@technova.ai")
os.environ.setdefault("CONFIDENCE_THRESHOLD", "0.60")


# ---------------------------------------------------------------------------
# Database fixture (skipped if Postgres unreachable)
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def db_connection():
    """Real Postgres connection for integration tests.

    Skips automatically when the test database is not running so that
    unit tests never break in CI environments without Postgres.
    """
    try:
        import psycopg2
        conn = psycopg2.connect(
            host=os.environ["POSTGRES_HOST"],
            port=int(os.environ["POSTGRES_PORT"]),
            dbname=os.environ["POSTGRES_DB"],
            user=os.environ["POSTGRES_USER"],
            password=os.environ["POSTGRES_PASSWORD"],
            connect_timeout=3,
        )
        yield conn
        conn.close()
    except Exception:
        pytest.skip("Postgres not available — skipping DB integration test")


# ---------------------------------------------------------------------------
# Mock Claude client
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_claude_client():
    """Mock of src.tools.claude_client.ClaudeClient.

    Default behaviour: complete() returns a generic text response.
    Override in individual tests with mock_claude_client.complete.return_value = ...
    """
    client = MagicMock()
    client.complete.return_value = "Mock Claude response."
    return client


# ---------------------------------------------------------------------------
# Mock Tavily client
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_tavily_client():
    """Mock of src.tools.web_search.TavilyClient.

    Default behaviour: search() returns a list with one stub SourceCitation dict.
    Override in individual tests for specific search scenarios.
    """
    client = MagicMock()
    client.search.return_value = [
        {
            "url": "https://example.com/company",
            "title": "Example Company — About Us",
            "content": "Example Company is a B2B SaaS provider founded in 2015.",
            "source_type": "official_site",
            "recency_months": 2,
            "retrieved_at": datetime.utcnow().isoformat(),
        }
    ]
    client.fetch_url.return_value = {
        "url": "https://example.com",
        "content": "Example Company homepage content.",
        "retrieved_at": datetime.utcnow().isoformat(),
    }
    return client


# ---------------------------------------------------------------------------
# Sample ICP definition
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_icp():
    """A minimal but valid ICP definition for use in discovery tests."""
    return {
        "id": str(uuid.uuid4()),
        "name": "SME Professional Services ANZ",
        "version": 1,
        "target_industry": "Professional Services",
        "geographic_region": "Australia & New Zealand",
        "company_size_min": 10,
        "company_size_max": 200,
        "annual_revenue_min_aud": 1_000_000,
        "annual_revenue_max_aud": 50_000_000,
        "must_have_criteria": [
            "Active operations in AU or NZ",
            "Identifiable manual workflow or administrative burden",
            "Decision maker reachable via public channels",
        ],
        "exclude_criteria": [
            "Listed publicly (ASX / NZX)",
            "Already TechNova customer",
            "Government or non-profit entity",
        ],
        "created_by": "sales-manager-001",
        "created_at": date.today().isoformat(),
        "superseded_at": None,
        "is_active": True,
    }


# ---------------------------------------------------------------------------
# Sample research assignment
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_assignment(sample_icp):
    """A minimal valid ResearchAssignment input payload."""
    return {
        "id": str(uuid.uuid4()),
        "icp_id": sample_icp["id"],
        "target_industry": sample_icp["target_industry"],
        "geographic_region": sample_icp["geographic_region"],
        "research_objective": "Identify SME professional services firms in ANZ with manual invoicing and reporting workflows suitable for Digital Employee automation.",
        "sales_manager_id": "sales-manager-001",
        "max_companies": 5,
        "priority": "standard",
    }
