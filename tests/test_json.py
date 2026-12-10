import json

import httpx

from tests.helpers import api, refuse, time_out

GET_ANSWER = {
    "args": {"foo": ["bar", "baz"]},
    "headers": {"Host": ["httpbin.test"]},
    "origin": "10.0.0.1",
    "url": "http://httpbin.test/get?foo=bar&foo=baz",
}


async def test_get_passes_the_query_and_patches_the_answer() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=GET_ANSWER)

    async with api(handler) as client:
        response = await client.get("/get", params=[("foo", "bar"), ("foo", "baz")])

    assert response.status_code == 200
    assert response.headers["Content-Type"] == "application/json"
    assert response.json() == {**GET_ANSWER, "patched": True}
    assert seen[0].url.path == "/get"
    assert seen[0].url.params.multi_items() == [("foo", "bar"), ("foo", "baz")]


async def test_get_without_a_query() -> None:
    async with api(lambda _: httpx.Response(200, json={"args": {}})) as client:
        response = await client.get("/get")

    assert response.json() == {"args": {}, "patched": True}


async def test_get_upstream_unavailable() -> None:
    async with api(refuse) as client:
        response = await client.get("/get")

    assert response.status_code == 502
    assert response.json() == {"error_type": "upstream_unavailable"}


async def test_get_upstream_timeout() -> None:
    async with api(time_out) as client:
        response = await client.get("/get")

    assert response.status_code == 504
    assert response.json() == {"error_type": "upstream_timeout"}


async def test_get_upstream_error_status() -> None:
    async with api(lambda _: httpx.Response(503, text="busy")) as client:
        response = await client.get("/get")

    assert response.status_code == 502
    assert response.json() == {"error_type": "upstream_failed", "upstream_status": 503}


async def test_get_upstream_not_json() -> None:
    async with api(lambda _: httpx.Response(200, text="<html>")) as client:
        response = await client.get("/get")

    assert response.status_code == 502
    assert response.json() == {"error_type": "upstream_bad_response"}


async def test_get_upstream_json_not_an_object() -> None:
    async with api(lambda _: httpx.Response(200, json=[1, 2])) as client:
        response = await client.get("/get")

    assert response.status_code == 502
    assert response.json() == {"error_type": "upstream_bad_response"}


async def test_post_forwards_the_json_and_picks_form_and_origin() -> None:
    body = {"a": [1, {"b": None}], "c": "d"}
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        sent = json.loads(request.content)
        return httpx.Response(200, json={"form": {}, "json": sent, "data": "…", "origin": "10.0.0.1"})

    async with api(handler) as client:
        response = await client.post("/post", json=body)

    assert response.status_code == 200
    assert response.json() == {"form": body, "origin": "10.0.0.1"}
    assert seen[0].url.path == "/post"
    assert seen[0].headers["Content-Type"] == "application/json"
    assert json.loads(seen[0].content) == body


async def test_post_any_json_value() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"json": json.loads(request.content), "origin": "10.0.0.1"})

    async with api(handler) as client:
        response = await client.post("/post", json=[1, "two", None])

    assert response.json() == {"form": [1, "two", None], "origin": "10.0.0.1"}


async def test_post_not_json() -> None:
    async with api(lambda _: httpx.Response(200)) as client:
        response = await client.post("/post", content=b"{not json", headers={"Content-Type": "application/json"})

    assert response.status_code == 422
    assert response.json()["error_type"] == "bad_request"


async def test_post_without_a_body() -> None:
    async with api(lambda _: httpx.Response(200)) as client:
        response = await client.post("/post")

    assert response.status_code == 422
    assert response.json()["error_type"] == "bad_request"


async def test_post_upstream_answer_without_origin() -> None:
    async with api(lambda _: httpx.Response(200, json={"json": {}})) as client:
        response = await client.post("/post", json={})

    assert response.status_code == 502
    assert response.json() == {"error_type": "upstream_bad_response"}


async def test_post_upstream_unavailable() -> None:
    async with api(refuse) as client:
        response = await client.post("/post", json={"a": 1})

    assert response.status_code == 502
    assert response.json() == {"error_type": "upstream_unavailable"}
