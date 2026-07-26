"""Semantic memory: offer library lookup with keyword-overlap scoring."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


_library: list[dict[str, Any]] | None = None
_LIBRARY_PATH = Path(__file__).parent.parent / "data" / "offer-library.json"


def _load() -> list[dict[str, Any]]:
    global _library
    if _library is None:
        with _library_path().open(encoding="utf-8") as fh:
            _library = json.load(fh).get("offers", [])
    return _library


def _library_path() -> Path:
    return _LIBRARY_PATH


def _tokenize(text: str) -> set[str]:
    return {w.lower() for w in re.findall(r"[a-z]+", text.lower())}


def find_best_offer(industry: str, bottleneck: str) -> dict[str, Any] | None:
    """Return the highest-overlap offer for the given industry and bottleneck."""
    offers = _load()
    if not offers:
        return None

    query_tokens = _tokenize(industry) | _tokenize(bottleneck)
    best: dict[str, Any] | None = None
    best_score = -1

    for offer in offers:
        offer_tokens = _tokenize(offer.get("name", "")) | _tokenize(offer.get("description", ""))
        overlap = len(query_tokens & offer_tokens)
        if overlap > best_score:
            best_score = overlap
            best = offer

    return best if best_score > 0 else None


def reload() -> None:
    """Force reload from disk (useful in tests)."""
    global _library
    _library = None
