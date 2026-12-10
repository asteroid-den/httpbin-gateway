"""Response schemas. The shapes of /get and /post are the task's: httpbin's own answer, patched or picked from."""

from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
