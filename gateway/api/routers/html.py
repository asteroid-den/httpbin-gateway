import re

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

from gateway import errors
from gateway.api.dependencies import Httpbin

router = APIRouter(tags=["html"])

# The word alone, as the task says it: "so", not "So" or "also"
SO_WORD = re.compile(r"\bso\b")


@router.get("/html", response_class=HTMLResponse, responses=errors.error_responses(*errors.UPSTREAM_ERRORS))
async def get_html(httpbin: Httpbin) -> HTMLResponse:
    """httpbin's /html with every word "so" marked as "#so#"."""
    html = await httpbin.html()

    return HTMLResponse(SO_WORD.sub("#so#", html))
