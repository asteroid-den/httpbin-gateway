from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI

from gateway.api.app import create_api
from gateway.config import Settings, get_settings
from gateway.httpbin import Httpbin, create_client
from gateway.logs import setup_logging
from gateway.runtime import Runtime


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        http = create_client(settings)
        app.state.runtime = Runtime(settings=settings, httpbin=Httpbin(http))

        try:
            yield

        finally:
            await http.aclose()

    return create_api(settings, lifespan)


def run() -> None:
    settings = get_settings()
    setup_logging(settings.log_level, settings.log_format)
    # log_config=None keeps the logging set up above; the request middleware logs instead of the access log
    uvicorn.run(
        create_app(settings),
        host=settings.host,
        port=settings.port,
        log_config=None,
        access_log=False,
    )


if __name__ == "__main__":
    run()
