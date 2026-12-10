from collections.abc import Callable
from contextlib import AbstractAsyncContextManager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from gateway import errors
from gateway.api.middlewares import RequestContextMiddleware
from gateway.api.routers import routers
from gateway.config import Settings

type Lifespan = Callable[[FastAPI], AbstractAsyncContextManager[None]]


async def handle_api_error(request: Request, exc: Exception) -> JSONResponse:  # noqa: ARG001
    assert isinstance(exc, errors.ApiError)  # noqa: S101 - registered for ApiError only
    return JSONResponse(status_code=exc.CODE, content=exc.body())


async def handle_http_error(request: Request, exc: Exception) -> JSONResponse:  # noqa: ARG001
    # Starlette's own: an unknown path or method, in the API's format instead of {"detail": ...}
    assert isinstance(exc, StarletteHTTPException)  # noqa: S101 - registered for StarletteHTTPException only
    known: dict[int, errors.ApiError] = {404: errors.RouteNotFound(), 405: errors.UnsupportedMethod()}
    error = known.get(exc.status_code)
    content = error.body() if error is not None else {"error_type": "http_error"}
    return JSONResponse(status_code=exc.status_code, content=content, headers=exc.headers)


async def handle_validation_error(request: Request, exc: Exception) -> JSONResponse:  # noqa: ARG001
    assert isinstance(exc, RequestValidationError)  # noqa: S101 - registered for RequestValidationError only
    details = [errors.ErrorDetail(loc=list(item["loc"]), msg=item["msg"]) for item in exc.errors()]
    error = errors.BadRequest(details=details)
    return JSONResponse(status_code=error.CODE, content=error.body())


def create_api(settings: Settings, lifespan: Lifespan | None = None) -> FastAPI:
    docs = settings.docs_enabled
    app = FastAPI(
        title="httpbin gateway",
        lifespan=lifespan,
        docs_url="/docs" if docs else None,
        redoc_url="/redoc" if docs else None,
        openapi_url="/openapi.json" if docs else None,
    )
    app.add_middleware(RequestContextMiddleware)

    # One handler for every error of ours, the status from its class; anything else becomes a 500 in
    # RequestContextMiddleware, which knows the request_id
    app.add_exception_handler(errors.ApiError, handle_api_error)
    app.add_exception_handler(StarletteHTTPException, handle_http_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)

    for router in routers:
        app.include_router(router)

    return app
