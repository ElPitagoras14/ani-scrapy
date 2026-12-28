from __future__ import annotations

import asyncio

import aiohttp
import pytest
from aioresponses import aioresponses

from ani_scrapy.core.exceptions import (
    ScraperBlockedError,
    ScraperHTTPError,
    ScraperNotFoundError,
    ScraperTimeoutError,
)
from ani_scrapy.core.http import AsyncHttpAdapter

BASE_URL = "https://example.test"
URL = f"{BASE_URL}/media/slug"


def _get(adapter: AsyncHttpAdapter) -> str:
    async def run() -> str:
        try:
            return await adapter.get("media/slug")
        finally:
            await adapter.close()

    return asyncio.run(run())


@pytest.fixture
def adapter() -> AsyncHttpAdapter:
    return AsyncHttpAdapter(base_url=BASE_URL)


def test_success_returns_text(adapter: AsyncHttpAdapter) -> None:
    with aioresponses() as mocked:
        mocked.get(URL, status=200, body="ok")
        assert _get(adapter) == "ok"


@pytest.mark.parametrize("status", [404, 410])
def test_not_found(adapter: AsyncHttpAdapter, status: int) -> None:
    with aioresponses() as mocked:
        mocked.get(URL, status=status)
        with pytest.raises(ScraperNotFoundError) as info:
            _get(adapter)
    assert info.value.status_code == status


@pytest.mark.parametrize("status", [403, 429])
def test_blocked(adapter: AsyncHttpAdapter, status: int) -> None:
    with aioresponses() as mocked:
        mocked.get(URL, status=status)
        with pytest.raises(ScraperBlockedError) as info:
            _get(adapter)
    assert info.value.status_code == status


@pytest.mark.parametrize("status", [400, 500, 503])
def test_other_error_status_is_http_error(
    adapter: AsyncHttpAdapter, status: int
) -> None:
    with aioresponses() as mocked:
        mocked.get(URL, status=status)
        with pytest.raises(ScraperHTTPError) as info:
            _get(adapter)
    assert info.value.status_code == status
    assert not isinstance(info.value, ScraperTimeoutError)


def test_connection_error_is_http_error_without_status(
    adapter: AsyncHttpAdapter,
) -> None:
    with aioresponses() as mocked:
        mocked.get(URL, exception=aiohttp.ClientConnectionError("down"))
        with pytest.raises(ScraperHTTPError) as info:
            _get(adapter)
    assert info.value.status_code is None
    assert isinstance(info.value.__cause__, aiohttp.ClientConnectionError)


def test_timeout_is_timeout_error(adapter: AsyncHttpAdapter) -> None:
    with aioresponses() as mocked:
        mocked.get(URL, exception=asyncio.TimeoutError())
        with pytest.raises(ScraperTimeoutError):
            _get(adapter)


def _post_location(adapter: AsyncHttpAdapter) -> str | None:
    async def run() -> str | None:
        try:
            return await adapter.post_redirect_location("media/slug", {"op": "x"})
        finally:
            await adapter.close()

    return asyncio.run(run())


def test_post_redirect_location_returns_location_without_following(
    adapter: AsyncHttpAdapter,
) -> None:
    target = "https://files.test/video.mp4"
    with aioresponses() as mocked:
        mocked.post(URL, status=302, headers={"Location": target})
        assert _post_location(adapter) == target
        assert ("GET", target) not in [(m, str(u)) for (m, u) in mocked.requests]


def test_post_redirect_location_without_redirect_returns_none(
    adapter: AsyncHttpAdapter,
) -> None:
    with aioresponses() as mocked:
        mocked.post(URL, status=200, body="No such file")
        assert _post_location(adapter) is None


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (403, ScraperBlockedError),
        (404, ScraperNotFoundError),
        (503, ScraperHTTPError),
    ],
)
def test_post_redirect_location_maps_status(
    adapter: AsyncHttpAdapter, status: int, error: type[Exception]
) -> None:
    with aioresponses() as mocked:
        mocked.post(URL, status=status)
        with pytest.raises(error) as info:
            _post_location(adapter)
    assert info.value.status_code == status


def test_post_redirect_location_connection_error(adapter: AsyncHttpAdapter) -> None:
    with aioresponses() as mocked:
        mocked.post(URL, exception=aiohttp.ClientConnectionError("down"))
        with pytest.raises(ScraperHTTPError) as info:
            _post_location(adapter)
    assert info.value.status_code is None


def test_post_redirect_location_timeout(adapter: AsyncHttpAdapter) -> None:
    with aioresponses() as mocked:
        mocked.post(URL, exception=asyncio.TimeoutError())
        with pytest.raises(ScraperTimeoutError):
            _post_location(adapter)


def _post_json(adapter: AsyncHttpAdapter) -> str:
    async def run() -> str:
        try:
            return await adapter.post(
                "media/slug", json=[{"a": "f"}], params={"x": "abc"}
            )
        finally:
            await adapter.close()

    return asyncio.run(run())


def test_post_sends_json_and_params(adapter: AsyncHttpAdapter) -> None:
    with aioresponses() as mocked:
        mocked.post(f"{URL}?x=abc", status=200, body="[-9]")
        assert _post_json(adapter) == "[-9]"
        (((method, url), calls),) = mocked.requests.items()

    assert method == "POST"
    assert url.query == {"x": "abc"}
    assert calls[0].kwargs["json"] == [{"a": "f"}]


def test_post_maps_blocked_status(adapter: AsyncHttpAdapter) -> None:
    with aioresponses() as mocked:
        mocked.post(f"{URL}?x=abc", status=403)
        with pytest.raises(ScraperBlockedError):
            _post_json(adapter)
