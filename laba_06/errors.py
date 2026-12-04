import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from game_facade import (
    HeroAlreadyExistsError,
    HeroNotFoundError,
    InsufficientGoldError,
    InventoryIndexError,
    UnknownCodeError,
)
from .dto import ApiErrorResponse, ErrorCode, FieldError


def error_response(
    status: int,
    code: ErrorCode,
    message: str,
    fields: list[FieldError] | None = None,
) -> JSONResponse:
    body = ApiErrorResponse(code=code, message=message, fields=fields or list())
    return JSONResponse(status_code=status, content=body.model_dump())


def _make_handler(status: int, code: ErrorCode):
    async def handle(request: Request, exc: Exception) -> JSONResponse:
        return error_response(status, code, str(exc))

    return handle


def register_handlers(app: FastAPI) -> None:
    app.add_exception_handler(
        HeroNotFoundError, _make_handler(404, "HERO_NOT_FOUND")
    )
    app.add_exception_handler(
        HeroAlreadyExistsError, _make_handler(409, "HERO_NAME_TAKEN")
    )
    app.add_exception_handler(
        InsufficientGoldError, _make_handler(409, "INSUFFICIENT_GOLD")
    )
    app.add_exception_handler(
        UnknownCodeError, _make_handler(400, "UNKNOWN_CODE")
    )
    app.add_exception_handler(
        InventoryIndexError, _make_handler(400, "INVALID_INVENTORY_INDEX")
    )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        fields = [
            FieldError(field=str(problem["loc"][-1]), message=problem["msg"])
            for problem in exc.errors()
        ]
        return error_response(
            400, "VALIDATION_ERROR", "Проверьте поля запроса", fields
        )

    @app.exception_handler(Exception)
    async def unexpected_error_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        logging.getLogger(__name__).exception(
            "Ошибка обработки %s %s", request.method, request.url.path
        )
        return error_response(
            500, "INTERNAL_ERROR", "Не удалось выполнить запрос"
        )
