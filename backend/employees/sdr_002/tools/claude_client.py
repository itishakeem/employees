"""SDR-002 Claude client — wraps the shared ClaudeClient with the SDR model.

Provider selection (independent of BDS-001), in priority order:
  1. SDR_GOOGLE_API_KEY  → Google Gemini via its OpenAI-compatible endpoint
  2. SDR_OPENROUTER_API_KEY → OpenRouter (OpenAI-compatible)
  3. otherwise → whatever the shared ClaudeClient resolves (Anthropic/OpenRouter)

All three go through the same OpenAI-compatible `complete()` path, so the two
digital employees can run on separate providers/accounts.
"""
from __future__ import annotations

# Google's OpenAI-compatible base URL for the Gemini API.
_GOOGLE_OPENAI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"

from src.config import Config
from src.tools.claude_client import (  # re-export
    ClaudeClient as _Base,
    extract_json,
    strip_json_fences,
)


class SDRClaudeClient(_Base):
    """Identical to ClaudeClient but uses config.sdr_generation_model, on its own
    provider (Google Gemini or OpenRouter) when a dedicated SDR key is set."""

    def __init__(self, config: Config) -> None:
        base_url = None
        api_key = None
        if config.sdr_google_api_key:
            base_url = _GOOGLE_OPENAI_BASE_URL
            api_key = config.sdr_google_api_key
        elif config.sdr_openrouter_api_key:
            base_url = "https://openrouter.ai/api/v1"
            api_key = config.sdr_openrouter_api_key

        if api_key:
            import openai

            self._prompts_dir = config.prompts_dir
            self._use_openrouter = True  # OpenAI-compatible chat.completions path
            self._or_client = openai.OpenAI(api_key=api_key, base_url=base_url)
            self._model = config.sdr_generation_model
            self._retryable = (
                openai.RateLimitError,
                openai.APIConnectionError,
                openai.APITimeoutError,
                openai.InternalServerError,
            )
        else:
            super().__init__(config)
            self._model = config.sdr_generation_model


__all__ = ["SDRClaudeClient", "extract_json", "strip_json_fences"]
