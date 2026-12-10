from typing import Annotated

from fastapi import APIRouter, Path

from gateway import errors
from gateway.api.dependencies import Httpbin
from gateway.api.streaming import UpstreamStreamResponse

router = APIRouter(tags=["stream"])

# go-httpbin's cap (its MAX_BODY_SIZE): past it, it answers 400, so the request is refused here first
MAX_STREAM_BYTES = 1024 * 1024
MEDIA_TYPE = "application/octet-stream"


@router.get(
    "/stream/{n}",
    response_class=UpstreamStreamResponse,
    # FastAPI reads the default status from a response class's __init__, which this one doesn't take
    status_code=200,
    responses={
        200: {"content": {MEDIA_TYPE: {"schema": {"type": "string", "format": "binary"}}}},
        **errors.error_responses(*errors.UPSTREAM_ERRORS),
    },
)
async def get_stream(n: Annotated[int, Path(ge=0, le=MAX_STREAM_BYTES)], httpbin: Httpbin) -> UpstreamStreamResponse:
    """n random bytes from httpbin's /stream-bytes/{n}, relayed as they come, never buffered whole."""
    stream = await httpbin.stream_bytes(n)

    return UpstreamStreamResponse(stream, media_type=MEDIA_TYPE)
