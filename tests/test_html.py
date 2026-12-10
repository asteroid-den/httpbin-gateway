import httpx

from tests.helpers import api, refuse


async def test_html_marks_the_word_so() -> None:
    page = "<p>so it was, and So it is; also soon. so</p><a title='so'>so-so</a>"

    async with api(lambda _: httpx.Response(200, text=page, headers={"Content-Type": "text/html"})) as client:
        response = await client.get("/html")

    assert response.status_code == 200
    assert response.headers["Content-Type"] == "text/html; charset=utf-8"
    assert response.text == ("<p>#so# it was, and So it is; also soon. #so#</p><a title='#so#'>#so#-#so#</a>")


async def test_html_upstream_unavailable() -> None:
    async with api(refuse) as client:
        response = await client.get("/html")

    assert response.status_code == 502
    assert response.json() == {"error_type": "upstream_unavailable"}
