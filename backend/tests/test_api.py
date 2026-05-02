"""Tests for the DrishtiCore FastAPI surface."""

from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.schemas.api import TextResponse


@pytest.fixture()
def client():
    # Bypass live DB by patching ping and the GeminiClient init in the lifespan path.
    with patch("app.main.db_client.ping", return_value=True), \
         patch("app.modules.dispatch_sql.handler.GeminiClient") as mock_llm_cls:
        mock_llm_cls.return_value = AsyncMock()
        from app.main import app  # import after patching
        with TestClient(app) as c:
            yield c


def test_health_returns_drishticore_metadata(client: TestClient) -> None:
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["service"] == "DrishtiCore"
    assert body["status"] == "ok"
    assert "version" in body


def test_ask_empty_question_returns_400(client: TestClient) -> None:
    res = client.post("/ask", json={"question": "", "history": []})
    assert res.status_code == 400
    body = res.json()
    assert body["kind"] == "text"
    assert body["message"].startswith("Sorry")


def test_ask_too_long_question_returns_400(client: TestClient) -> None:
    res = client.post("/ask", json={"question": "x" * 600, "history": []})
    assert res.status_code == 400


def test_ask_valid_question_returns_botresponse(client: TestClient) -> None:
    fake_response = TextResponse(message="hi from fake module")

    async def fake_route(question, history):
        return fake_response

    # Replace the live router with a stub.
    from app.main import app
    app.state.router.route = fake_route  # type: ignore[assignment]

    res = client.post("/ask", json={"question": "hello", "history": []})
    assert res.status_code == 200
    body = res.json()
    assert body["kind"] == "text"
    assert body["message"] == "hi from fake module"
