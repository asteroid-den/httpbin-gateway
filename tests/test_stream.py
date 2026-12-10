import asyncio
from collections.abc import AsyncIterator

import httpx
import pytest

from tests.helpers import Handler, api, refuse, served

FIRST = b"\x00\x01\x02\x03"
REST = b"\x04\x05\x06\x07"


class HeldBody(httpx.AsyncByteStream):
    """httpbin's body: the first chunk at once, the rest only when `release` is set (or `fail` raises instead)."""

    def __init__(self, *, fail: bool = False) -> None:
        self.release = asyncio.Event()
        self.closed = asyncio.Event()
        self.fail = fail

    async def __aiter__(self) -> AsyncIterator[bytes]:
        yield FIRST
        await self.release.wait()

        if self.fail:
            msg = "connection reset"
            raise httpx.ReadError(msg)

        yield REST

    async def aclose(self) -> None:
        self.closed.set()


def upstream(body: HeldBody, seen: list[httpx.Request] | None = None) -> Handler:
    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)

        return httpx.Response(200, headers={"Content-Type": "application/octet-stream"}, stream=body)

    return handler


async def test_bytes_reach_the_client_before_httpbin_is_done() -> None:
    body = HeldBody()
    seen: list[httpx.Request] = []

    async with served(upstream(body, seen)) as client, client.stream("GET", "/stream/8") as response:
        chunks = response.aiter_raw()
        # httpbin still holds the rest: had the gateway buffered the body, this would wait forever
        first = await asyncio.wait_for(anext(chunks), timeout=2)
        body.release.set()
        rest = b"".join([chunk async for chunk in chunks])

    assert response.status_code == 200
    assert response.headers["Content-Type"] == "application/octet-stream"
    assert first + rest == FIRST + REST
    assert seen[0].url.path == "/stream-bytes/8"
    await asyncio.wait_for(body.closed.wait(), timeout=2)


async def test_client_gone_closes_the_upstream_response() -> None:
    body = HeldBody()

    async with served(upstream(body)) as client:
        async with client.stream("GET", "/stream/8") as response:
            await asyncio.wait_for(anext(response.aiter_raw()), timeout=2)

        # The client hung up while httpbin still had more to send
        await asyncio.wait_for(body.closed.wait(), timeout=2)

    assert not body.release.is_set()


async def test_upstream_breaking_midway_breaks_the_response() -> None:
    body = HeldBody(fail=True)

    async with served(upstream(body)) as client, client.stream("GET", "/stream/8") as response:
        chunks = response.aiter_raw()
        await asyncio.wait_for(anext(chunks), timeout=2)
        body.release.set()

        # Never a complete response: the client sees the connection end before the last chunk
        with pytest.raises(httpx.RemoteProtocolError):
            async for _ in chunks:
                pass

    await asyncio.wait_for(body.closed.wait(), timeout=2)


async def test_stream_upstream_unavailable() -> None:
    async with api(refuse) as client:
        response = await client.get("/stream/8")

    assert response.status_code == 502
    assert response.json() == {"error_type": "upstream_unavailable"}


async def test_stream_upstream_error_status_before_the_body() -> None:
    async with api(lambda _: httpx.Response(500, text="oops")) as client:
        response = await client.get("/stream/8")

    assert response.status_code == 502
    assert response.json() == {"error_type": "upstream_failed", "upstream_status": 500}


async def test_stream_size_out_of_range() -> None:
    async with api(lambda _: httpx.Response(200)) as client:
        too_big = await client.get(f"/stream/{1024 * 1024 + 1}")
        negative = await client.get("/stream/-1")
        not_a_number = await client.get("/stream/ten")

    assert [too_big.status_code, negative.status_code, not_a_number.status_code] == [422, 422, 422]
    assert too_big.json()["error_type"] == "bad_request"
