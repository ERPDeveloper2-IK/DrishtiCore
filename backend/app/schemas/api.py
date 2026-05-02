"""DrishtiCore — API request and response models."""

from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field


ChatRole = Literal["user", "assistant"]
ChartType = Literal["bar", "line", "pie", "kpi"]


class ChatTurn(BaseModel):
    role: ChatRole
    content: str = Field(min_length=1, max_length=2000)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    history: list[ChatTurn] = Field(default_factory=list, max_length=20)


class TextResponse(BaseModel):
    kind: Literal["text"] = "text"
    message: str


class ChartResponse(BaseModel):
    kind: Literal["chart"] = "chart"
    message: str
    chartType: ChartType
    data: list[dict[str, str | int | float | None]]
    xKey: str
    yKey: str
    sql: str | None = None


BotResponse = Annotated[
    Union[TextResponse, ChartResponse],
    Field(discriminator="kind"),
]
