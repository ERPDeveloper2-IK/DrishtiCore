"""DrishtiCore — base contract for pluggable modules."""

from abc import ABC, abstractmethod

from app.schemas.api import BotResponse, ChatTurn


class Module(ABC):
    """A handler for one class of question."""

    name: str = "base"

    @abstractmethod
    async def can_handle(self, question: str, history: list[ChatTurn]) -> float:
        """Return a confidence score in [0.0, 1.0] for this question."""

    @abstractmethod
    async def execute(self, question: str, history: list[ChatTurn]) -> BotResponse:
        """Produce a BotResponse for the question."""
