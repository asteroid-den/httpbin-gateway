import structlog
from starlette.responses import StreamingResponse
from starlette.types import Receive, Scope, Send

from gateway import errors, httpbin

logger = structlog.stdlib.get_logger(__name__)


class UpstreamStreamResponse(StreamingResponse):
    """Relays an upstream body chunk by chunk, and closes the upstream response however the relay ends.

    Starlette leaves the body iterator suspended when the client goes away (it cancels the sending task), so the
    upstream connection would wait for the garbage collector; this closes it at once."""

    def __init__(self, stream: httpbin.Stream, media_type: str) -> None:
        self.chunks = stream.chunks()
        self.stream = stream
        super().__init__(self.chunks, media_type=media_type)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        try:
            await super().__call__(scope, receive, send)

        # The status went out already: the connection closes without the last chunk, which the client sees as a
        # broken response, never as a complete one
        except errors.ApiError as exc:
            logger.warning("upstream broke midway", error_type=exc.TYPE)

        finally:
            await self.chunks.aclose()
            await self.stream.aclose()

            if not self.stream.finished:
                logger.info("stream relay ended early")
