"""What routes get from the process, through Runtime (read only here).

An alias is named after what it gives; the module refers to the classes through their modules (`httpbin.Httpbin`)."""

from typing import Annotated

from fastapi import Depends, Request

from gateway import httpbin, runtime


def get_runtime(request: Request) -> runtime.Runtime:
    return runtime.runtime(request.app)


Runtime = Annotated[runtime.Runtime, Depends(get_runtime)]


def get_httpbin(rt: Runtime) -> httpbin.Httpbin:
    return rt.httpbin


Httpbin = Annotated[httpbin.Httpbin, Depends(get_httpbin)]
