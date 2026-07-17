from contextlib import asynccontextmanager
import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse

from app.api.router import api_router
from app.auth.session import clear_all_sessions
from app.core.config import get_config, reset_config_cache
from app.core.errors import register_exception_handlers
from app.core.exceptions import ConfigError
from app.middleware.request_context import RequestContextMiddleware
from app.startup.validation import validate_startup

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    reset_config_cache()
    clear_all_sessions()
    try:
        config = get_config()
    except ConfigError as exc:
        raise RuntimeError(f"Не удалось загрузить конфигурацию: {exc}") from exc

    warnings, fatal = validate_startup()
    for issue in warnings:
        logger.warning("[%s] %s", issue.code, issue.message)
    for issue in fatal:
        logger.error("[%s] %s", issue.code, issue.message)
    if fatal:
        raise RuntimeError(
            "Критические ошибки запуска: " + "; ".join(i.message for i in fatal)
        )

    app.title = config.app.app.name
    app.version = config.app.app.version
    yield
    clear_all_sessions()
    reset_config_cache()


app = FastAPI(
    title="Insurance AI Agent",
    description="Многоагентная AI-платформа для урегулирования страховых случаев",
    version="0.1.0",
    lifespan=lifespan,
)

_config = get_config()
app.add_middleware(RequestContextMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[_config.app.frontend.url],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
register_exception_handlers(app)
app.include_router(api_router, prefix="/api")

_STATIC_DIR = Path(__file__).parent / "static"


@app.get("/")
def root() -> RedirectResponse:
    return RedirectResponse(url="/app")


@app.get("/app")
def chat_ui() -> FileResponse:
    """Встроенный чат без Node.js — открывается прямо из backend."""
    return FileResponse(_STATIC_DIR / "chat.html")
