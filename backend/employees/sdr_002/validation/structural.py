"""Structural validator: Pydantic-based required-field check per message type."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, model_validator


class ColdEmailContent(BaseModel):
    subject: str
    opening: str
    observation: str
    bottleneck: str
    ai_opportunity: str
    expected_outcome: str
    cta: str
    closing: str


class LinkedInShortContent(BaseModel):
    message_body: str
    # Self-reported by the model but NOT trusted — LLMs can't reliably count
    # characters, so requiring it to match message_body length spuriously fails
    # otherwise-valid output. The real 300-char LinkedIn limit is enforced against
    # the actual message_body in the content validator.
    char_count: int | None = None


class EmailFollowupContent(BaseModel):
    subject: str
    new_value_point: str
    message_body: str

    @model_validator(mode="after")
    def new_value_point_non_empty(self) -> "EmailFollowupContent":
        if not self.new_value_point.strip():
            raise ValueError("new_value_point must not be empty (Principle X)")
        return self


class CallNotesContent(BaseModel):
    company_summary: str
    key_bottlenecks: list[str]
    ai_opportunity: str
    recommended_talking_points: list[str]
    objection_preparation: list[str]
    roi_context: str


_VALIDATORS: dict[str, type[BaseModel]] = {
    "cold_email": ColdEmailContent,
    "linkedin_connection": LinkedInShortContent,
    "linkedin_followup": LinkedInShortContent,
    "email_followup_1": EmailFollowupContent,
    "email_followup_2": EmailFollowupContent,
    "email_breakup": EmailFollowupContent,
    "call_notes": CallNotesContent,
}


class StructuralValidationError(ValueError):
    pass


def validate(message_type: str, content: dict[str, Any]) -> None:
    """Raise StructuralValidationError if content is missing required fields."""
    model_cls = _VALIDATORS.get(message_type)
    if model_cls is None:
        raise StructuralValidationError(f"Unknown message_type: {message_type!r}")
    try:
        model_cls.model_validate(content)
    except Exception as exc:
        raise StructuralValidationError(
            f"Structural validation failed for {message_type!r}: {exc}"
        ) from exc
