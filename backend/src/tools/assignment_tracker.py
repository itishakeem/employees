"""Assignment state tracker for BDS-001.

Provides a stateful wrapper around AssignmentRepository to track the
current stage of a running discovery session in working memory and
propagate transitions to the database.
"""
from __future__ import annotations

from src.memory.repositories.assignment import (
    AssignmentRepository,
    InvalidTransitionError,
    VALID_TRANSITIONS,
)
from src.memory.working import WorkingMemory
from src.utils.logging import get_logger

log = get_logger(__name__)

# Stage names in execution order (for progress reporting)
STAGE_ORDER = [
    "pending", "planning", "discovery", "qualification",
    "research", "decision_makers", "analysis", "bottlenecks",
    "opportunities", "roi", "reporting", "complete",
]


class AssignmentTracker:
    """Stateful tracker for a single running discovery assignment.

    Usage:
        tracker = AssignmentTracker(assignment_id, repo, working_memory)
        tracker.advance_stage("planning")
        tracker.advance_stage("discovery")
        tracker.mark_complete()
    """

    def __init__(
        self,
        assignment_id: str,
        repo: AssignmentRepository,
        working_memory: WorkingMemory,
    ) -> None:
        self.assignment_id = assignment_id
        self._repo = repo
        self._wm = working_memory
        self._reload()

    def _reload(self) -> None:
        record = self._repo.get_by_id(self.assignment_id)
        self._stage = record["stage"]
        self._status = record["status"]
        self._wm.write("current_stage", self._stage)

    @property
    def current_stage(self) -> str:
        return self._stage

    @property
    def current_status(self) -> str:
        return self._status

    def advance_stage(self, target_stage: str) -> str:
        """Move the assignment to *target_stage*.

        Raises InvalidTransitionError if the transition is not valid.
        Returns the new stage name.
        """
        updated = self._repo.update_stage(self.assignment_id, target_stage)
        self._stage = updated["stage"]
        self._wm.write("current_stage", self._stage)
        log.info(
            "Stage advanced",
            extra={"assignment_id": self.assignment_id, "stage": self._stage},
        )
        return self._stage

    def mark_escalated(self) -> str:
        """Pause the assignment at the current stage — escalation required."""
        updated = self._repo.mark_escalated(self.assignment_id)
        self._stage = updated["stage"]
        self._status = updated["status"]
        self._wm.write("current_stage", "escalated")
        log.info(
            "Assignment escalated",
            extra={"assignment_id": self.assignment_id, "stage": "escalated"},
        )
        return "escalated"

    def resume_from_escalation(self, resume_stage: str) -> str:
        """Resume the assignment at *resume_stage* after human response."""
        updated = self._repo.mark_resumed(self.assignment_id, resume_stage)
        self._stage = updated["stage"]
        self._status = updated["status"]
        self._wm.write("current_stage", self._stage)
        log.info(
            "Assignment resumed",
            extra={"assignment_id": self.assignment_id, "stage": self._stage},
        )
        return self._stage

    def mark_complete(self) -> None:
        """Mark the assignment as fully complete (stage=complete, status=complete)."""
        self._repo.update_stage(self.assignment_id, "complete")
        self._repo.update_status(self.assignment_id, "complete")
        self._stage = "complete"
        self._status = "complete"
        self._wm.write("current_stage", "complete")
        log.info(
            "Assignment complete",
            extra={"assignment_id": self.assignment_id, "stage": "complete"},
        )

    def mark_needs_validation(self) -> None:
        """Mark the assignment as needing human validation without escalation."""
        self._repo.update_status(self.assignment_id, "needs_validation")
        self._status = "needs_validation"

    def next_allowed_stages(self) -> list[str]:
        """Return the stages this assignment can legally transition to."""
        return VALID_TRANSITIONS.get(self._stage, [])

    def progress_percent(self) -> int:
        """Return approximate completion percentage (0–100)."""
        try:
            idx = STAGE_ORDER.index(self._stage)
            return int((idx / (len(STAGE_ORDER) - 1)) * 100)
        except ValueError:
            return 0
