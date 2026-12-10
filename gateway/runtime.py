from dataclasses import dataclass
from typing import cast

from fastapi import FastAPI

from gateway.config import Settings
from gateway.httpbin import Httpbin


@dataclass(frozen=True)
class Runtime:
    """What the lifespan opened; read only by api/dependencies.py."""

    settings: Settings
    httpbin: Httpbin


def runtime(app: FastAPI) -> Runtime:
    return cast("Runtime", app.state.runtime)
