"""DrishtiCore — FastAPI entry point."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import APP_NAME, __version__
from app.config import get_settings
from app.core import db_client
from app.core.router import IntentRouter
from app.modules.dispatch_sql.handler import DispatchSQLModule
from app.schemas.api import AskRequest, TextResponse

logger = logging.getLogger("drishticore")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)


def build_router() -> IntentRouter:
    return IntentRouter(modules=[DispatchSQLModule()])


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    router = build_router()
    app.state.router = router

    logger.info("%s v%s starting...", APP_NAME, __version__)
    logger.info("DrishtiCore: registered modules: %s", router.module_names)
    logger.info("DrishtiCore: CORS origins: %s", settings.cors_origin_list)

    db_status = db_client.ping()
    logger.info("DrishtiCore: DB ping = %s", "ok" if db_status else "down")
    if not settings.GEMINI_API_KEY:
        logger.warning("DrishtiCore: GEMINI_API_KEY is not set — /ask will fail until configured")

    yield
    logger.info("%s shutting down", APP_NAME)


app = FastAPI(
    title=APP_NAME,
    version=__version__,
    description="Insight chatbot for operational data",
    lifespan=lifespan,
)

_settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=_settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def _validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    logger.info("DrishtiCore: validation error on %s: %s", request.url.path, exc.errors())
    return JSONResponse(
        status_code=400,
        content=TextResponse(
            message="Sorry — DrishtiCore could not understand that request."
        ).model_dump(),
    )


@app.exception_handler(Exception)
async def _unhandled_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("DrishtiCore: unhandled error on %s", request.url.path)
    return JSONResponse(
        status_code=500,
        content=TextResponse(
            message="Sorry — DrishtiCore hit an unexpected error. Please try again."
        ).model_dump(),
    )


@app.get("/health")
async def health() -> dict[str, str]:
    settings = get_settings()
    db_ok = db_client.ping()
    return {
        "status": "ok",
        "service": APP_NAME,
        "version": __version__,
        "db": "ok" if db_ok else "down",
        "llm": "configured" if settings.GEMINI_API_KEY else "missing",
    }


@app.post("/ask")
async def ask(request: AskRequest) -> dict[str, object]:
    router: IntentRouter = app.state.router
    response = await router.route(request.question, request.history)
    return response.model_dump()
