import httpx

from gateway import errors
from gateway.httpbin import REQUEST_ID_HEADER
from tests.helpers import api, settings


async def test_request_id_goes_to_httpbin_and_back() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={})

    async with api(handler) as client:
        response = await client.get("/get", headers={REQUEST_ID_HEADER: "abc-123"})

    assert response.headers[REQUEST_ID_HEADER] == "abc-123"
    assert seen[0].headers[REQUEST_ID_HEADER] == "abc-123"


async def test_request_id_made_when_missing_or_unsafe() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={})

    async with api(handler) as client:
        response = await client.get("/get", headers={REQUEST_ID_HEADER: "a b\tc"})

    request_id = response.headers[REQUEST_ID_HEADER]
    assert request_id != "a b\tc"
    assert len(request_id) == 32
    assert seen[0].headers[REQUEST_ID_HEADER] == request_id


async def test_health() -> None:
    async with api(lambda _: httpx.Response(500)) as client:
        response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_unknown_route_and_method() -> None:
    async with api(lambda _: httpx.Response(500)) as client:
        missing = await client.get("/nope")
        wrong = await client.delete("/get")

    assert missing.status_code == 404
    assert missing.json() == {"error_type": "route_not_found"}
    assert wrong.status_code == 405
    assert wrong.json() == {"error_type": "method_not_allowed"}


async def test_docs_on_by_default() -> None:
    async with api(lambda _: httpx.Response(500)) as client:
        docs = await client.get("/docs")
        schema = await client.get("/openapi.json")

    assert docs.status_code == 200
    assert schema.status_code == 200
    assert set(schema.json()["paths"]) == {"/health", "/get", "/post", "/html", "/stream/{n}"}


async def test_docs_disabled() -> None:
    async with api(lambda _: httpx.Response(500), settings(docs_enabled=False)) as client:
        paths = ["/docs", "/redoc", "/openapi.json"]
        responses = [await client.get(path) for path in paths]

    assert [response.status_code for response in responses] == [404, 404, 404]


def concrete(error: type[errors.ApiError]) -> set[type[errors.ApiError]]:
    found = {error} if "TYPE" in error.__dict__ else set()

    for subclass in error.__subclasses__():
        found |= concrete(subclass)

    return found


def test_every_error_has_a_status_and_a_unique_type() -> None:
    every = concrete(errors.ApiError)

    assert every
    assert all(isinstance(getattr(error, "CODE", None), int) for error in every)
    assert len({error.TYPE for error in every}) == len(every)
