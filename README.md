# httpbin gateway

A small async gateway (FastAPI + httpx) in front of httpbin, with four endpoints:

| Endpoint          | Upstream                   | Answer                                                     |
|-------------------|----------------------------|------------------------------------------------------------|
| `GET /get?…`      | `GET /get` with the query  | httpbin's JSON plus `"patched": true`                      |
| `POST /post`      | `POST /post` with the JSON | `{"form": <the JSON as httpbin got it>, "origin": "…"}`    |
| `GET /html`       | `GET /html`                | the page as `text/html`, every word `so` turned to `#so#`  |
| `GET /stream/{n}` | `GET /stream-bytes/{n}`    | `n` bytes (0…1048576), relayed as they come                |

Interactive docs: http://localhost:8000/docs. Design notes: [DECISIONS.md](DECISIONS.md).

## Run

```bash
docker compose up --build
```

The gateway listens on http://localhost:8000, in front of a local httpbin
([go-httpbin](https://github.com/mccutchen/go-httpbin)) that only the gateway can reach. If port 8000 is taken:
`GATEWAY_PORT=8001 docker compose up --build`.

## Tests

Python 3.12 and [uv](https://docs.astral.sh/uv/):

```bash
uv sync
uv run pytest
uv run ruff check . && uv run ruff format --check . && uv run pyright
```

httpbin is mocked (an httpx `MockTransport`); the streaming tests start a real uvicorn on a free port.

## Examples

```bash
curl -i 'http://localhost:8000/get?foo=bar&foo=baz'
```
```bash
curl -i -X POST http://localhost:8000/post -H 'Content-Type: application/json' -d '{"a": [1, {"b": null}]}'
```
```bash
curl -i http://localhost:8000/html
```
```bash
curl -sN http://localhost:8000/stream/1024 | xxd | head
```

An error answers with its status and `{"error_type": "…", …fields}`; success is any 2xx:

| Status | `error_type`                                   | When                                               |
|--------|------------------------------------------------|----------------------------------------------------|
| 422    | `bad_request` (+ `details`)                    | the request did not validate (`n` out of range…)   |
| 502    | `upstream_unavailable`                         | no connection to httpbin                           |
| 502    | `upstream_failed` (+ `upstream_status`)        | httpbin answered with an error status              |
| 502    | `upstream_bad_response`                        | httpbin's answer is not the JSON expected          |
| 504    | `upstream_timeout`                             | httpbin did not answer in time                     |
| 500    | `internal_error` (+ `request_id`)              | a bug; the id finds it in the logs                 |

Every response carries `X-Request-ID` (the caller's, if it sent a safe one); the gateway passes it on to httpbin and
puts it on every log line.

## Settings

Environment variables (or a `.env` file when run outside Docker):

| Variable                        | Default               |                                             |
|---------------------------------|-----------------------|---------------------------------------------|
| `UPSTREAM_URL`                  | `http://httpbin:8080` | httpbin's base address                      |
| `UPSTREAM_CONNECT_TIMEOUT`      | `3`                   | seconds                                     |
| `UPSTREAM_READ_TIMEOUT`         | `10`                  | seconds, between two chunks of a body       |
| `UPSTREAM_WRITE_TIMEOUT`        | `5`                   | seconds                                     |
| `UPSTREAM_POOL_TIMEOUT`         | `3`                   | seconds to wait for a free connection       |
| `UPSTREAM_MAX_CONNECTIONS`      | `100`                 | the connection pool's size                  |
| `DOCS_ENABLED`                  | `true`                | `/docs`, `/redoc`, `/openapi.json`          |
| `LOG_FORMAT`                    | `console`             | `json`: one object per line                 |
| `LOG_LEVEL`                     | `INFO`                |                                             |

Outside Docker, with httpbin on port 8080:

```bash
docker run --rm -p 8080:8080 mccutchen/go-httpbin:2.26.0
```
```bash
UPSTREAM_URL=http://localhost:8080 uv run python -m gateway.main
```
