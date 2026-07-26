"""AI reasoning client for BDS-001.

Supports two backends selected by config:
  - Anthropic SDK (default): uses ANTHROPIC_API_KEY + CLAUDE_MODEL
  - OpenRouter (when OPENROUTER_API_KEY is set): OpenAI-compatible endpoint
    at https://openrouter.ai/api/v1 — works with any free or paid model.

Both backends expose the same `complete()` interface so all stage workflows
are unaffected by the backend choice.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from src.config import Config
from src.utils.logging import get_logger

log = get_logger(__name__)

_MAX_RETRIES = 4
_BASE_DELAY = 1.0   # seconds
_MAX_TOKENS = 8192
_REQUEST_TIMEOUT = 90   # seconds — hard cap so free models can't block forever
_JSON_MAX_ATTEMPTS = 3  # re-prompts when a model returns unparseable JSON


def strip_json_fences(raw: str) -> str:
    """Remove markdown code fences that free models wrap around JSON responses.

    Handles ```json ... ```, ``` ... ```, and leading/trailing whitespace.
    Returns the raw string unchanged if no fences are detected.
    """
    text = raw.strip()
    if text.startswith("```"):
        # Drop the opening fence line (```json or ```)
        first_newline = text.find("\n")
        if first_newline != -1:
            text = text[first_newline + 1:]
        # Drop the closing fence
        if text.rstrip().endswith("```"):
            text = text.rstrip()[:-3]
    return text.strip()


def _extract_balanced(text: str, open_ch: str, close_ch: str) -> str | None:
    """Return the first balanced open_ch..close_ch span in text, or None.

    Tracks string literals so brackets inside JSON strings don't skew the depth
    count. Used to salvage a JSON value that a model wrapped in prose.
    """
    start = text.find(open_ch)
    if start == -1:
        return None
    depth = 0
    in_str = False
    esc = False
    for i in range(start, len(text)):
        c = text[i]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
        else:
            if c == '"':
                in_str = True
            elif c == open_ch:
                depth += 1
            elif c == close_ch:
                depth -= 1
                if depth == 0:
                    return text[start:i + 1]
    return None


def extract_json(raw: str):
    """Parse JSON from a model response, tolerating fences and surrounding prose.

    Order of attempts:
      1. Strip markdown fences and parse directly.
      2. Salvage the first balanced {...} object from anywhere in the text.
      3. Salvage the first balanced [...] array from anywhere in the text.

    Raises json.JSONDecodeError if nothing parseable is found.
    """
    text = strip_json_fences(raw)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    for open_ch, close_ch in (("{", "}"), ("[", "]")):
        candidate = _extract_balanced(text, open_ch, close_ch)
        if candidate:
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                continue
    raise json.JSONDecodeError("No parseable JSON found in model response", raw, 0)


class ClaudeClient:
    def __init__(self, config: Config) -> None:
        self._prompts_dir = config.prompts_dir
        self._use_openrouter = config.use_openrouter

        if config.use_openrouter:
            import openai
            self._or_client = openai.OpenAI(
                api_key=config.openrouter_api_key,
                base_url="https://openrouter.ai/api/v1",
            )
            self._model = config.openrouter_model
            # Transient failures worth retrying with backoff: rate limits, dropped
            # connections, timeouts, and provider-side 5xx (common on free tiers).
            self._retryable = (
                openai.RateLimitError,
                openai.APIConnectionError,
                openai.APITimeoutError,
                openai.InternalServerError,
            )
        else:
            import anthropic
            self._client = anthropic.Anthropic(api_key=config.anthropic_api_key)
            self._model = config.claude_model
            self._retryable = (
                anthropic.RateLimitError,
                anthropic.APIConnectionError,
                anthropic.APITimeoutError,
                anthropic.InternalServerError,
            )

    def _load_prompt(self, prompt_path: str | Path) -> str:
        path = Path(prompt_path)
        if not path.is_absolute():
            path = self._prompts_dir / path
        return path.read_text(encoding="utf-8")

    def complete(
        self,
        user_message: str,
        system_prompt_path: str | Path | None = None,
        system_prompt_text: str | None = None,
        conversation_history: list[dict] | None = None,
        max_tokens: int = _MAX_TOKENS,
    ) -> str:
        """Send a message and return the text response.

        Args:
            user_message: The user-turn content.
            system_prompt_path: Path to a .md file containing the system prompt.
            system_prompt_text: Inline system prompt (alternative to path).
            conversation_history: Prior messages for multi-turn context.
            max_tokens: Maximum tokens in the response.
        """
        if system_prompt_path and system_prompt_text:
            raise ValueError("Provide system_prompt_path OR system_prompt_text, not both.")

        system = (
            self._load_prompt(system_prompt_path)
            if system_prompt_path
            else (system_prompt_text or "")
        )

        if self._use_openrouter:
            return self._complete_openrouter(system, user_message, conversation_history, max_tokens)
        return self._complete_anthropic(system, user_message, conversation_history, max_tokens)

    def complete_json(
        self,
        user_message: str,
        system_prompt_path: str | Path | None = None,
        system_prompt_text: str | None = None,
        conversation_history: list[dict] | None = None,
        max_tokens: int = _MAX_TOKENS,
        max_attempts: int = _JSON_MAX_ATTEMPTS,
    ):
        """Like complete(), but returns parsed JSON.

        Retries with a corrective reminder when the model returns something that
        can't be parsed as JSON — the single most common free-model failure mode.
        Raises ValueError if no attempt yields valid JSON.
        """
        msg = user_message
        last_err: Exception | None = None
        for attempt in range(1, max_attempts + 1):
            raw = self.complete(
                user_message=msg,
                system_prompt_path=system_prompt_path,
                system_prompt_text=system_prompt_text,
                conversation_history=conversation_history,
                max_tokens=max_tokens,
            )
            try:
                return extract_json(raw)
            except json.JSONDecodeError as exc:
                last_err = exc
                log.warning(
                    "complete_json: unparseable response, retrying",
                    extra={"attempt": attempt, "max_attempts": max_attempts},
                )
                msg = (
                    user_message
                    + "\n\n---\nYour previous response could not be parsed as JSON. "
                    "Return ONLY a single valid JSON value — no markdown fences, no "
                    "commentary before or after."
                )
        raise ValueError(
            f"Model did not return valid JSON after {max_attempts} attempts"
        ) from last_err

    def _complete_anthropic(
        self,
        system: str,
        user_message: str,
        conversation_history: list[dict] | None,
        max_tokens: int,
    ) -> str:
        messages = list(conversation_history or [])
        messages.append({"role": "user", "content": user_message})

        delay = _BASE_DELAY
        for attempt in range(_MAX_RETRIES):
            try:
                response = self._client.messages.create(
                    model=self._model,
                    max_tokens=max_tokens,
                    system=system,
                    messages=messages,
                )
                return response.content[0].text
            except self._retryable as exc:
                if attempt == _MAX_RETRIES - 1:
                    raise
                log.warning(
                    "Anthropic call failed, retrying with backoff",
                    extra={"attempt": attempt + 1, "error": type(exc).__name__},
                )
                time.sleep(delay)
                delay *= 2

        raise RuntimeError("ClaudeClient: exhausted retries without success.")

    def _complete_openrouter(
        self,
        system: str,
        user_message: str,
        conversation_history: list[dict] | None,
        max_tokens: int,
    ) -> str:
        # OpenAI-compatible format: system prompt is a role="system" message
        messages: list[dict] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.extend(conversation_history or [])
        messages.append({"role": "user", "content": user_message})

        delay = _BASE_DELAY
        for attempt in range(_MAX_RETRIES):
            try:
                response = self._or_client.chat.completions.create(
                    model=self._model,
                    max_tokens=max_tokens,
                    messages=messages,
                    timeout=_REQUEST_TIMEOUT,
                )
                return response.choices[0].message.content or ""
            except self._retryable as exc:
                if attempt == _MAX_RETRIES - 1:
                    raise
                log.warning(
                    "OpenRouter call failed, retrying with backoff",
                    extra={"attempt": attempt + 1, "error": type(exc).__name__},
                )
                time.sleep(delay)
                delay *= 2

        raise RuntimeError("ClaudeClient (OpenRouter): exhausted retries without success.")
