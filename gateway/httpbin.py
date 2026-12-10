"""httpbin over HTTP: what the routes ask of it, with httpx's failures turned into the gateway's upstream errors."""

from collections.abc import AsyncGenerator, Generator, Sequence
from contextlib import contextmanager
from typing import Any

import httpx
import structlog
from pydantic import BaseModel, Field, ValidationError

from gateway.config import Settings
from gateway.errors import UpstreamBadResponse, UpstreamFailed, UpstreamTimeout, UpstreamUnavailable

logger = structlog.stdlib.get_logger(__name__)

REQUEST_ID_HEADER = "X-Request-ID"


@contextmanager
def translate_errors() -> Generator[None]:
    try:
        yield

    # Before TransportError: a timeout is one too
    except httpx.TimeoutException as exc:
        logger.warning("upstream timed out", error=repr(exc))
        raise UpstreamTimeout from None

    except httpx.TransportError as exc:
        logger.warning("upstream unavailable", error=repr(exc))
        raise UpstreamUnavailable from None


async def add_request_id(request: httpx.Request) -> None:
    # The request_id the middleware bound: httpbin's side of a request can be found by it
    request_id = structlog.contextvars.get_contextvars().get("request_id")

    if request_id is not None:
        request.headers[REQUEST_ID_HEADER] = request_id


def create_client(settings: Settings, transport: httpx.AsyncBaseTransport | None = None) -> httpx.AsyncClient:
    """The one client of the process: its pool is shared by every request. Tests pass a mock transport."""
    timeout = httpx.Timeout(
        connect=settings.upstream_connect_timeout,
        read=settings.upstream_read_timeout,
        write=settings.upstream_write_timeout,
        pool=settings.upstream_pool_timeout,
    )
    return httpx.AsyncClient(
        base_url=settings.upstream_base_url,
        timeout=timeout,
        limits=httpx.Limits(max_connections=settings.upstream_max_connections),
        event_hooks={"request": [add_request_id]},
        transport=transport,
    )


def ensure_success(response: httpx.Response) -> None:
    if response.is_error:
        logger.warning("upstream failed", upstream_status=response.status_code)
        raise UpstreamFailed(upstream_status=response.status_code)


def json_object(response: httpx.Response) -> dict[str, Any]:
    try:
        data = response.json()

    except ValueError:
        logger.warning("upstream answered with no JSON", content_type=response.headers.get("Content-Type"))
        raise UpstreamBadResponse from None

    if not isinstance(data, dict):
        logger.warning("upstream answered with no JSON object", json_type=type(data).__name__)
        raise UpstreamBadResponse

    return data


class PostEcho(BaseModel):
    """What httpbin's /post says back: the JSON body it got, and where the request came from."""

    # `json` would shadow BaseModel.json()
    body: Any = Field(alias="json")
    origin: str


class Stream:
    """An upstream response whose body is read as it comes. Whoever opened it closes it, whatever happens."""

    def __init__(self, response: httpx.Response) -> None:
        self.response = response
        self.finished = False

    async def chunks(self) -> AsyncGenerator[bytes]:
        with translate_errors():
            async for chunk in self.response.aiter_raw():
                yield chunk

        self.finished = True

    async def aclose(self) -> None:
        await self.response.aclose()


class Httpbin:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self.http = http

    async def get(self, *, params: Sequence[tuple[str, str]]) -> dict[str, Any]:
        with translate_errors():
            response = await self.http.get("/get", params=tuple(params))

        ensure_success(response)
        return json_object(response)

    async def post(self, *, body: Any) -> PostEcho:  # noqa: ANN401 - any JSON the client sent
        with translate_errors():
            response = await self.http.post("/post", json=body)

        ensure_success(response)

        try:
            return PostEcho.model_validate(json_object(response))

        except ValidationError as exc:
            logger.warning("upstream answered with an unexpected shape", errors=exc.errors(include_url=False))
            raise UpstreamBadResponse from None

    async def html(self) -> str:
        with translate_errors():
            response = await self.http.get("/html")

        ensure_success(response)
        return response.text

    async def stream_bytes(self, n: int) -> Stream:
        """The status is checked before the body: up to here an error still becomes a proper answer."""
        request = self.http.build_request("GET", f"/stream-bytes/{n}")

        with translate_errors():
            response = await self.http.send(request, stream=True)

        if response.is_error:
            await response.aclose()

        ensure_success(response)
        return Stream(response)
