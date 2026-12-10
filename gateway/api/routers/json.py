from typing import Annotated, Any

from fastapi import APIRouter, Body, Request

from gateway import errors
from gateway.api.dependencies import Httpbin
from gateway.api.models import GetResponse, PostResponse

router = APIRouter(tags=["json"])


@router.get("/get", responses=errors.error_responses(*errors.UPSTREAM_JSON_ERRORS))
async def get_get(request: Request, httpbin: Httpbin) -> GetResponse:
    """httpbin's /get with the same query parameters (repeated ones included), and `"patched": true`."""
    params = request.query_params.multi_items()

    data = await httpbin.get(params=params)

    return GetResponse(**data)


@router.post("/post", responses=errors.error_responses(*errors.UPSTREAM_JSON_ERRORS))
async def post_post(
    body: Annotated[Any, Body()],  # noqa: ANN401 - any JSON is the contract
    httpbin: Httpbin,
) -> PostResponse:
    """Any JSON body, sent on to httpbin's /post; answers with what httpbin got and the origin it saw."""
    echo = await httpbin.post(body=body)

    return PostResponse(form=echo.body, origin=echo.origin)
