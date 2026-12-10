# Decisions

## Key decisions

- **Layers.** `api/` over `httpbin.py`: one pooled `httpx.AsyncClient` from the lifespan, given to routes by `Depends`.
- **Errors.** One hierarchy in `errors.py`: an error subclasses its status (`UpstreamTimeout` is a `GatewayTimeout`),
  one handler serves all. httpbin's failures become 502/504, never 500. Body is `{"error_type": …}`; success: 2xx.
- **Timeouts.** Connect 3 s, read 10 s (between chunks, so long streams are fine), write 5 s, pool 3 s; configurable.
- **`/post`.** httpbin puts a JSON body into `json` (its `form` is for form data), so our `form` is httpbin's `json`.
- **`/html`.** `\bso\b`, case-sensitive: `So` and `also` stay as they are.
- **`/stream/{n}`.** httpbin's status is checked before the first byte; its response is closed however the relay ends,
  the client hanging up included. `n` stops at 1 MiB, go-httpbin's cap.
- **Request id and structlog** (the optional item): `X-Request-ID` goes back, on to httpbin and onto the request's logs.
- **go-httpbin** locally: maintained, multi-arch, the same endpoints (its `args` and `headers` hold lists).

## Simplified

- No retry; `/get` passes httpbin's JSON through with no model of its fields; an error mid-stream can only cut the
  connection, as the status is gone already.

## In production I would

- Retry `GET`s on connect errors with backoff (nothing reached httpbin); turn the docs off; ship `LOG_FORMAT=json`.
- Add a readiness probe on httpbin, metrics per upstream status and latency, rate limits.

Time spent: ~4 h.
