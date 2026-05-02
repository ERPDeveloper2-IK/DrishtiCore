"""Tests for the DrishtiCore IntentRouter."""

import pytest

from app.core.router import IntentRouter
from app.modules.base import Module
from app.schemas.api import ChartResponse, ChatTurn, TextResponse


class _FakeModule(Module):
    def __init__(self, name: str, score: float, response: TextResponse | ChartResponse) -> None:
        self.name = name
        self._score = score
        self._response = response
        self.executed = False

    async def can_handle(self, question: str, history: list[ChatTurn]) -> float:
        return self._score

    async def execute(self, question: str, history: list[ChatTurn]) -> TextResponse | ChartResponse:
        self.executed = True
        return self._response


class _BoomModule(Module):
    name = "boom"

    async def can_handle(self, question: str, history: list[ChatTurn]) -> float:
        return 0.99

    async def execute(self, question: str, history: list[ChatTurn]) -> TextResponse:
        raise RuntimeError("kaboom")


@pytest.mark.asyncio
async def test_high_confidence_module_executes() -> None:
    a = _FakeModule("a", 0.9, TextResponse(message="A wins"))
    b = _FakeModule("b", 0.1, TextResponse(message="B wins"))
    router = IntentRouter([a, b])

    response = await router.route("hi", [])
    assert isinstance(response, TextResponse)
    assert response.message == "A wins"
    assert a.executed is True
    assert b.executed is False


@pytest.mark.asyncio
async def test_no_match_returns_fallback() -> None:
    a = _FakeModule("a", 0.1, TextResponse(message="should not run"))
    router = IntentRouter([a])
    response = await router.route("?", [])
    assert isinstance(response, TextResponse)
    assert "not sure" in response.message.lower()
    assert a.executed is False


@pytest.mark.asyncio
async def test_execute_exception_returns_friendly_text() -> None:
    router = IntentRouter([_BoomModule()])
    response = await router.route("explode please", [])
    assert isinstance(response, TextResponse)
    assert response.message.lower().startswith("sorry")
