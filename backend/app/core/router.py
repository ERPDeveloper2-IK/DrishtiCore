"""DrishtiCore — Intent Router.

Picks the highest-confidence module for a question and delegates execution.
"""

import asyncio
import logging

from app.modules.base import Module
from app.schemas.api import BotResponse, ChatTurn, TextResponse

logger = logging.getLogger("drishticore.router")

_DEFAULT_THRESHOLD = 0.3
_FALLBACK_MESSAGE = (
    "I'm not sure how to answer that yet. Try asking about dispatches by branch, "
    "by month, or totals for this year."
)


class IntentRouter:
    """Run all modules' can_handle in parallel, execute the best match."""

    def __init__(self, modules: list[Module], threshold: float = _DEFAULT_THRESHOLD) -> None:
        self._modules: list[Module] = list(modules)
        self._threshold = threshold

    def register(self, module: Module) -> None:
        self._modules.append(module)
        logger.info("DrishtiCore: registered module '%s'", module.name)

    @property
    def module_names(self) -> list[str]:
        return [m.name for m in self._modules]

    async def route(self, question: str, history: list[ChatTurn]) -> BotResponse:
        if not self._modules:
            logger.warning("DrishtiCore: router has no modules registered")
            return TextResponse(message=_FALLBACK_MESSAGE)

        scores = await asyncio.gather(
            *(m.can_handle(question, history) for m in self._modules),
            return_exceptions=True,
        )

        best_idx = -1
        best_score = -1.0
        for i, score in enumerate(scores):
            if isinstance(score, Exception):
                logger.warning(
                    "DrishtiCore: module '%s' raised in can_handle: %s",
                    self._modules[i].name,
                    score,
                )
                continue
            if score > best_score:
                best_score = float(score)
                best_idx = i

        if best_idx == -1 or best_score < self._threshold:
            logger.info("DrishtiCore: no module above threshold (best=%.2f)", best_score)
            return TextResponse(message=_FALLBACK_MESSAGE)

        chosen = self._modules[best_idx]
        logger.info(
            "DrishtiCore: routing to '%s' (confidence=%.2f)", chosen.name, best_score
        )
        try:
            return await chosen.execute(question, history)
        except Exception as exc:  # noqa: BLE001
            logger.exception("DrishtiCore: module '%s' raised in execute", chosen.name)
            return TextResponse(message=f"Sorry — {exc}")
