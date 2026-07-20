"""Central configuration loader for BDS-001.

Loads .env via python-dotenv and validates all required keys on startup.
Raises ConfigError with the missing key name so the failure is immediately
actionable.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


class ConfigError(Exception):
    """Raised when a required environment variable is absent."""


def _require(key: str) -> str:
    value = os.environ.get(key)
    if not value:
        raise ConfigError(f"Required environment variable '{key}' is not set.")
    return value


def _optional(key: str, default: str = "") -> str:
    return os.environ.get(key, default)


def _int(key: str, default: int) -> int:
    raw = os.environ.get(key)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        raise ConfigError(f"Environment variable '{key}' must be an integer, got: {raw!r}")


def _float(key: str, default: float) -> float:
    raw = os.environ.get(key)
    if raw is None:
        return default
    try:
        val = float(raw)
    except ValueError:
        raise ConfigError(f"Environment variable '{key}' must be a float, got: {raw!r}")
    if not (0.0 < val < 1.0):
        raise ConfigError(f"Environment variable '{key}' must be between 0 and 1 exclusive, got: {val}")
    return val


@dataclass(frozen=True)
class Config:
    # AI providers — Anthropic direct
    anthropic_api_key: str   # empty when OpenRouter is active
    claude_model: str

    # AI providers — OpenRouter (takes priority when set)
    openrouter_api_key: str
    openrouter_model: str

    # Tavily
    tavily_api_key: str

    # PostgreSQL
    postgres_host: str
    postgres_port: int
    postgres_db: str
    postgres_user: str
    postgres_password: str

    # n8n
    n8n_host: str
    n8n_api_key: str

    # Escalation
    escalation_channel: str
    escalation_email: str

    # Discovery quality
    confidence_threshold: float

    @property
    def use_openrouter(self) -> bool:
        return bool(self.openrouter_api_key)

    @property
    def postgres_dsn(self) -> str:
        return (
            f"host={self.postgres_host} "
            f"port={self.postgres_port} "
            f"dbname={self.postgres_db} "
            f"user={self.postgres_user} "
            f"password={self.postgres_password}"
        )

    @property
    def prompts_dir(self) -> Path:
        return Path(__file__).parent / "prompts"


def load_config() -> Config:
    """Load and validate all configuration from the environment."""
    openrouter_api_key = _optional("OPENROUTER_API_KEY", "")
    # ANTHROPIC_API_KEY is only required when not using OpenRouter
    anthropic_api_key = (
        _optional("ANTHROPIC_API_KEY", "")
        if openrouter_api_key
        else _require("ANTHROPIC_API_KEY")
    )
    if not openrouter_api_key and not anthropic_api_key:
        raise ConfigError("Set ANTHROPIC_API_KEY or OPENROUTER_API_KEY.")
    return Config(
        anthropic_api_key=anthropic_api_key,
        claude_model=_optional("CLAUDE_MODEL", "claude-sonnet-4-6"),
        openrouter_api_key=openrouter_api_key,
        openrouter_model=_optional("OPENROUTER_MODEL", "meta-llama/llama-3.1-8b-instruct:free"),
        tavily_api_key=_require("TAVILY_API_KEY"),
        postgres_host=_require("POSTGRES_HOST"),
        postgres_port=_int("POSTGRES_PORT", 5432),
        postgres_db=_require("POSTGRES_DB"),
        postgres_user=_require("POSTGRES_USER"),
        postgres_password=_require("POSTGRES_PASSWORD"),
        n8n_host=_optional("N8N_HOST", ""),   # Optional — n8n removed from active runtime (ADR-004)
        n8n_api_key=_optional("N8N_API_KEY", ""),
        escalation_channel=_optional("ESCALATION_CHANNEL", "email"),
        escalation_email=_optional("ESCALATION_EMAIL", ""),
        confidence_threshold=_float("CONFIDENCE_THRESHOLD", 0.60),
    )
