from datetime import UTC, datetime
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.middleware.request_context import get_request_id


class ApiErrorBody(BaseModel):
    code: str
    message: str
    details: dict[str, Any] | list[Any] | str | None = None
    request_id: str
    timestamp: str


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def build_error_response(
    *,
    code: str,
    message: str,
    details: dict[str, Any] | list[Any] | str | None = None,
    status_code: int = 500,
) -> JSONResponse:
    body = ApiErrorBody(
        code=code,
        message=message,
        details=details,
        request_id=get_request_id(),
        timestamp=_now_iso(),
    )
    return JSONResponse(status_code=status_code, content=body.model_dump(mode="json"))


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
        detail = exc.detail
        if isinstance(detail, dict) and "code" in detail:
            return build_error_response(
                code=str(detail.get("code", "http_error")),
                message=str(detail.get("message", "Ошибка запроса")),
                details=detail.get("details"),
                status_code=exc.status_code,
            )
        if isinstance(detail, dict):
            return build_error_response(
                code="http_error",
                message=str(detail.get("message", detail)),
                details=detail,
                status_code=exc.status_code,
            )
        return build_error_response(
            code="http_error",
            message=str(detail),
            status_code=exc.status_code,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
        return build_error_response(
            code="validation_error",
            message="Некорректные данные запроса",
            details=exc.errors(),
            status_code=422,
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
        return build_error_response(
            code="internal_error",
            message="Внутренняя ошибка сервера",
            details={"type": type(exc).__name__},
            status_code=500,
        )
