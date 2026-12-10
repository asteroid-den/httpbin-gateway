"""Response schemas. The shapes of /get and /post are the task's: httpbin's own answer, patched or picked from."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


class GetResponse(BaseModel):
    """httpbin's /get answer as it came (args, headers, origin, url), with `patched` added."""

    model_config = ConfigDict(extra="allow")

    patched: Literal[True] = True


class PostResponse(BaseModel):
    form: Any
    """The JSON body as httpbin got it (its `json` field: a JSON body never lands in httpbin's own `form`)."""
    origin: str
    """The address httpbin saw the request come from."""
