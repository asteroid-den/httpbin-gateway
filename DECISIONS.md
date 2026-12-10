# Decisions

## Key decisions

- **Two layers.** `api/` (routes, schemas) over `httpbin.py` (the one client of httpbin). The lifespan opens one
  pooled `httpx.AsyncClient` and puts it into a frozen `Runtime`; routes get it through `Depends`.
- **Errors.** One hierarchy in `errors.py`, under both layers: an error subclasses the status it answers with
  (`UpstreamTimeout` is a `GatewayTimeout`), so one handler serves them all. The client turns httpbin's failures
  (unavailable, timeout, error status, unexpected answer) into 502/504: never a 500 for httpbin's fault. Every error is
  `{"error_type": …, …fields}`; success is told by the 2xx status alone.
- **Timeouts.** Connect 3 s, read 10 s, write 5 s, pool 3 s, all configurable. The read timeout counts between
  chunks, so a long stream is fine while its bytes keep coming.
- **`/post`.** The body goes to httpbin as JSON, where it lands in `json` (`form` is httpbin's field for form data and
  stays empty), so `form` in our answer is httpbin's `json`: what we sent, as the task says.
- **`/html`.** `\bso\b`, case-sensitive: the word alone, not `So` or `also`.
- **`/stream/{n}`.** httpbin's status is checked before the first byte, so its errors still become 502/504. The upstream
  response is closed however the relay ends, the client hanging up included. `n` stops at 1 MiB, go-httpbin's cap.
- **Optional item: request id and structured logs.** `X-Request-ID` (the caller's or a new one) goes back in the
  response, on to httpbin and onto every line the gateway logs for the request (structlog, `LOG_FORMAT=json` for a
  collector).
- **go-httpbin** as the local httpbin: maintained, multi-arch, the same endpoints (its `args` and `headers` hold lists).

## Simplified

- No retry. `/get` returns httpbin's JSON as it came, with no model of its fields. An error after the first byte of a
  stream can't change the status: the connection closes without the last chunk, which the client sees as broken.

## In production I would

- Retry `GET`s on connect errors only, with backoff: nothing reached httpbin, so a repeat is safe.
- Turn the docs off (`DOCS_ENABLED=false`) or put them behind the proxy's auth; ship `LOG_FORMAT=json`.
- Add a readiness probe that checks httpbin, metrics per upstream status and latency, and rate limits.

Time spent: ~4 h.
