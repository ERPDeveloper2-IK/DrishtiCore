"""Tests for the DrishtiCore Gemini client (mocked SDK)."""

from unittest.mock import MagicMock, patch

import pytest

from app.core import llm_client as llm_module
from app.core.llm_client import GeminiClient, LLMError


def _make_client() -> GeminiClient:
    with patch.object(llm_module.genai, "configure"), patch.object(
        llm_module.genai, "GenerativeModel"
    ) as mock_model_cls:
        mock_model_cls.return_value = MagicMock()
        return GeminiClient(api_key="fake")


@pytest.mark.asyncio
async def test_generate_json_success() -> None:
    client = _make_client()
    fake_response = MagicMock()
    fake_response.text = '{"sql": "SELECT 1", "chart_type": "kpi"}'
    client._model.generate_content.return_value = fake_response

    result = await client.generate_json("hi")
    assert result == {"sql": "SELECT 1", "chart_type": "kpi"}


@pytest.mark.asyncio
async def test_generate_json_malformed_raises() -> None:
    client = _make_client()
    fake_response = MagicMock()
    fake_response.text = "not json"
    client._model.generate_content.return_value = fake_response

    with pytest.raises(LLMError) as exc:
        await client.generate_json("hi")
    assert exc.value.retryable is False


@pytest.mark.asyncio
async def test_generate_json_retries_then_fails() -> None:
    client = _make_client()
    client._model.generate_content.side_effect = RuntimeError("transient")

    with pytest.raises(LLMError) as exc:
        await client.generate_json("hi")
    assert exc.value.retryable is False
    assert client._model.generate_content.call_count == 3


def test_missing_api_key_raises() -> None:
    with patch.object(llm_module, "get_settings") as mock_settings:
        mock_settings.return_value.GEMINI_API_KEY = ""
        with pytest.raises(LLMError):
            GeminiClient(api_key=None)
