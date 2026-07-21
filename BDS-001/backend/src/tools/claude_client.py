"""AI reasoning client for BDS-001.

Supports two backends selected by config:
  - Anthropic SDK (default): uses ANTHROPIC_API_KEY + CLAUDE_MODEL
  - OpenRouter (when OPENROUTER_API_KEY is set): OpenAI-compatible endpoint
    at https://openrouter.ai/api/v1 — works with any free or paid model.

Both backends expose the same `complete()` interface so all stage workflows
are unaffected by the backend choice.
"""
from __future__ import annotations

import time
from pathlib import Path

from src.config import Config

_MAX_RETRIES = 4
_BASE_DELAY = 1.0   # seconds
_MAX_TOKENS = 8192
_REQUEST_TIMEOUT = 90   # seconds — hard cap so free models can't block forever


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
            self._rate_limit_exc = openai.RateLimitError
        else:
            import anthropic
            self._client = anthropic.Anthropic(api_key=config.anthropic_api_key)
            self._model = config.claude_model
            self._rate_limit_exc = anthropic.RateLimitError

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

    def _complete_anthropic(
        self,
        system: str,
        user_message: str,
        conversation_history: list[dict] | None,
        max_tokens: int,
    ) -> str:
        import anthropic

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
            except anthropic.RateLimitError:
                if attempt == _MAX_RETRIES - 1:
                    raise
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
        import openai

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
            except openai.RateLimitError:
                if attempt == _MAX_RETRIES - 1:
                    raise
                time.sleep(delay)
                delay *= 2

        raise RuntimeError("ClaudeClient (OpenRouter): exhausted retries without success.")
