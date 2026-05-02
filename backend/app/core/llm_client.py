"""DrishtiCore — Gemini LLM client.

The LLM only generates text. It never executes SQL or talks to the database.
"""

import asyncio
import json
import logging
from typing import Any

import google.generativeai as genai

from app.config import get_settings

logger = logging.getLogger("drishticore.llm")

_MODEL_NAME = "gemini-2.5-flash"
_MAX_RETRIES = 2
_BACKOFF_BASE_SECONDS = 1.0


class LLMError(Exception):
    """Raised when the LLM call cannot produce a usable response."""

    def __init__(self, message: str, retryable: bool = False) -> None:
        super().__init__(message)
        self.retryable = retryable


class GeminiClient:
    """Thin async wrapper around google-generativeai with retries + JSON mode."""

    def __init__(self, api_key: str | None = None, model_name: str = _MODEL_NAME) -> None:
        settings = get_settings()
        key = api_key or settings.GEMINI_API_KEY
        if not key:
            raise LLMError("DrishtiCore: GEMINI_API_KEY is not configured", retryable=False)
        genai.configure(api_key=key)
        self._model = genai.GenerativeModel(model_name)
        self._model_name = model_name

    async def generate_json(self, prompt: str) -> dict[str, Any]:
        """Call Gemini and parse the response as JSON. Retries transient failures."""
        last_error: Exception | None = None
        for attempt in range(_MAX_RETRIES + 1):
            try:
                response = await asyncio.to_thread(
                    self._model.generate_content,
                    prompt,
                    generation_config={
                        "response_mime_type": "application/json",
                        "temperature": 0.1,
                    },
                )
                text = (response.text or "").strip()
                if not text:
                    raise LLMError("DrishtiCore LLM returned an empty response", retryable=True)
                try:
                    return json.loads(text)
                except json.JSONDecodeError as exc:
                    raise LLMError(
                        f"DrishtiCore LLM returned malformed JSON: {exc}",
                        retryable=False,
                    ) from exc
            except LLMError as exc:
                last_error = exc
                if not exc.retryable or attempt == _MAX_RETRIES:
                    raise
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                logger.warning(
                    "LLM call failed (attempt %d/%d): %s", attempt + 1, _MAX_RETRIES + 1, exc
                )
                if attempt == _MAX_RETRIES:
                    raise LLMError(
                        f"DrishtiCore LLM failed after {_MAX_RETRIES + 1} attempts: {exc}",
                        retryable=False,
                    ) from exc
            await asyncio.sleep(_BACKOFF_BASE_SECONDS * (2**attempt))
        # Defensive — loop should always either return or raise.
        raise LLMError(
            f"DrishtiCore LLM exhausted retries: {last_error}", retryable=False
        )
