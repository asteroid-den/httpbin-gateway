"""The app over a mocked httpbin: an httpx MockTransport answers in its place."""

import asyncio
import socket
from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager

import httpx
import uvicorn
from fastapi import FastAPI

from gateway.api.app import create_api
from gateway.config import Settings
from gateway.httpbin import Httpbin, create_client
from gateway.runtime import Runtime

UPSTREAM_URL = "http://httpbin.test"

type Handler = Callable[[httpx.Request], httpx.Response]


def settings(**values: object) -> Settings:
    base: dict[str, object] = {"upstream_url": UPSTREAM_URL}
    return Settings(_env_file=None, **(base | values))  # pyright: ignore[reportCallIssue]


def make_app(handler: Handler, app_settings: Settings | None = None) -> FastAPI:
    app_settings = app_settings or settings()
    app = create_api(app_settings)
    http = create_client(app_settings, transport=httpx.MockTransport(handler))
    app.state.runtime = Runtime(settings=app_settings, httpbin=Httpbin(http))
    return app


@asynccontextmanager
async def api(handler: Handler, app_settings: Settings | None = None) -> AsyncGenerator[httpx.AsyncClient]:
    """In memory: ASGITransport hands the body over whole, so it says nothing about streaming (see `served`)."""
    transport = httpx.ASGITransport(app=make_app(handler, app_settings))

    async with httpx.AsyncClient(transport=transport, base_url="http://gateway.test") as client:
        yield client


@asynccontextmanager
async def served(handler: Handler) -> AsyncGenerator[httpx.AsyncClient]:
    """A real uvicorn on a free port: bytes reach the client as the app sends them."""
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    config = uvicorn.Config(make_app(handler), lifespan="off", log_config=None, ws="none")
    server = uvicorn.Server(config)
    task = asyncio.create_task(server.serve(sockets=[sock]))

    # uvicorn says it is up with a plain flag, there is no event to wait on
    while not server.started:  # noqa: ASYNC110
        await asyncio.sleep(0.01)

    try:
        async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}") as client:
            yield client

    finally:
        server.should_exit = True
        await task
        sock.close()


def refuse(request: httpx.Request) -> httpx.Response:
    """httpbin down: nothing listens there."""
    msg = "connection refused"
    raise httpx.ConnectError(msg, request=request)


def time_out(request: httpx.Request) -> httpx.Response:
    msg = "timed out"
    raise httpx.ReadTimeout(msg, request=request)
