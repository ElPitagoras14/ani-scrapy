from __future__ import annotations

import asyncio
from collections.abc import Iterator
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from loguru import logger

from ani_scrapy.core.exceptions import (
    ScraperBlockedError,
    ScraperHTTPError,
    ScraperParseError,
)
from ani_scrapy.core.schemas import DownloadLinkInfo
from ani_scrapy.providers.animeav1 import scraper as scraper_module
from ani_scrapy.providers.animeav1.scraper import AnimeAV1Scraper

NO_MEDIA_HTML = "<html><body><h1>Error</h1></body></html>"
SCHEDULE = {"some-anime": datetime(2026, 10, 20)}


def _patch_clock(monkeypatch: pytest.MonkeyPatch, clock) -> None:
    monkeypatch.setattr(
        scraper_module, "time", SimpleNamespace(monotonic=lambda: next(clock))
    )


def _make_scraper(ttl: float | None = None) -> AnimeAV1Scraper:
    scraper = AnimeAV1Scraper(schedule_cache_ttl=ttl)
    scraper.http.get = AsyncMock(return_value="<html></html>")
    scraper.parser.parse_schedule = lambda html: SCHEDULE
    return scraper


def test_get_anime_info_propagates_parse_error() -> None:
    scraper = _make_scraper()
    scraper.http.get = AsyncMock(return_value=NO_MEDIA_HTML)

    with pytest.raises(ScraperParseError) as info:
        asyncio.run(scraper.get_anime_info("missing-anime"))

    assert "missing-anime" in str(info.value)


def test_get_new_episodes_propagates_parse_error() -> None:
    scraper = _make_scraper()
    scraper.http.get = AsyncMock(return_value=NO_MEDIA_HTML)

    with pytest.raises(ScraperParseError):
        asyncio.run(scraper.get_new_episodes("missing-anime", 0))


def test_schedule_cache_never_expires_by_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scraper = _make_scraper()
    clock = iter([0.0, 10_000_000.0, 20_000_000.0])
    _patch_clock(monkeypatch, clock)

    async def run() -> None:
        await scraper._get_schedule()
        await scraper._get_schedule()

    asyncio.run(run())

    assert scraper.http.get.await_count == 1


def test_schedule_cache_is_reused_before_ttl(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scraper = _make_scraper(ttl=60)
    clock = iter([100.0, 130.0])
    _patch_clock(monkeypatch, clock)

    async def run() -> None:
        await scraper._get_schedule()
        await scraper._get_schedule()

    asyncio.run(run())

    assert scraper.http.get.await_count == 1


def test_schedule_cache_is_refetched_after_ttl(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scraper = _make_scraper(ttl=60)
    clock = iter([100.0, 161.0, 161.0])
    _patch_clock(monkeypatch, clock)

    async def run() -> None:
        await scraper._get_schedule()
        await scraper._get_schedule()

    asyncio.run(run())

    assert scraper.http.get.await_count == 2


def test_failed_refresh_returns_empty_schedule(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scraper = _make_scraper(ttl=60)
    clock = iter([100.0, 200.0])
    _patch_clock(monkeypatch, clock)

    async def run() -> dict:
        await scraper._get_schedule()
        scraper.http.get = AsyncMock(side_effect=ScraperHTTPError("down"))
        return await scraper._get_schedule()

    assert asyncio.run(run()) == {}


MP4UPLOAD_LINK = DownloadLinkInfo(
    server="MP4Upload", url="https://www.mp4upload.com/fevqfos5cs7q"
)
FILE_URL = "https://a4.mp4upload.com:183/d/token/video.mp4"


def _make_mp4upload_scraper(
    location: str | None = FILE_URL,
    error: Exception | None = None,
) -> AnimeAV1Scraper:
    scraper = AnimeAV1Scraper()
    scraper.mp4upload_http.post_redirect_location = AsyncMock(
        return_value=location, side_effect=error
    )
    scraper._get_browser = AsyncMock()
    return scraper


def test_mp4upload_table_link_resolves_to_file_url() -> None:
    scraper = _make_mp4upload_scraper()

    result = asyncio.run(scraper.get_file_download_link(MP4UPLOAD_LINK))

    assert result == FILE_URL
    endpoint, data = scraper.mp4upload_http.post_redirect_location.call_args.args
    assert endpoint == "fevqfos5cs7q"
    assert data["op"] == "download2"
    assert data["id"] == "fevqfos5cs7q"
    assert data["method_free"] == "Free Download"
    scraper._get_browser.assert_not_called()


def test_mp4upload_without_location_returns_none() -> None:
    scraper = _make_mp4upload_scraper(location=None)

    assert asyncio.run(scraper.get_file_download_link(MP4UPLOAD_LINK)) is None


def test_mp4upload_relative_location_is_joined() -> None:
    scraper = _make_mp4upload_scraper(location="/d/token/video.mp4")

    result = asyncio.run(scraper.get_file_download_link(MP4UPLOAD_LINK))

    assert result == "https://www.mp4upload.com/d/token/video.mp4"


def test_mp4upload_embed_link_returns_none_without_request() -> None:
    scraper = _make_mp4upload_scraper()
    embed = DownloadLinkInfo(
        server="MP4Upload",
        url="https://www.mp4upload.com/embed-fevqfos5cs7q.html",
    )

    assert asyncio.run(scraper.get_file_download_link(embed)) is None
    scraper.mp4upload_http.post_redirect_location.assert_not_called()


def test_mp4upload_blocked_error_propagates() -> None:
    scraper = _make_mp4upload_scraper(error=ScraperBlockedError("blocked"))

    with pytest.raises(ScraperBlockedError):
        asyncio.run(scraper.get_file_download_link(MP4UPLOAD_LINK))


TRANSFER_ID = "AbC123_-xyz"
TRANSFERIT_LINK = DownloadLinkInfo(
    server="TransferIt", url=f"https://transfer.it/t/{TRANSFER_ID}"
)
TRANSFERIT_FILE_URL = "https://gfs1.userstorage.mega.co.nz/dl/token"
ONE_FILE = '[{"f":[{"h":"fa5lBL6J","t":1},{"h":"iGwzmZbT","t":0}]}]'
NO_FILES = '[{"f":[{"h":"fa5lBL6J","t":1}]}]'
TWO_FILES = '[{"f":[{"h":"iGwzmZbT","t":0},{"h":"second","t":0}]}]'
FILE_ANSWER = f'[{{"s":150515092,"g":"{TRANSFERIT_FILE_URL}"}}]'


@pytest.fixture
def warnings() -> Iterator[list[str]]:
    messages: list[str] = []
    logger.enable("ani_scrapy")
    sink = logger.add(messages.append, level="WARNING", format="{message}")
    yield messages
    logger.remove(sink)
    logger.disable("ani_scrapy")


def _make_transferit_scraper(
    *answers: str, error: Exception | None = None
) -> AnimeAV1Scraper:
    scraper = AnimeAV1Scraper()
    scraper.transferit_http.post = AsyncMock(side_effect=error or list(answers))
    scraper._get_browser = AsyncMock()
    return scraper


def test_transferit_link_resolves_to_file_url() -> None:
    scraper = _make_transferit_scraper(ONE_FILE, FILE_ANSWER)

    result = asyncio.run(scraper.get_file_download_link(TRANSFERIT_LINK))

    assert result == TRANSFERIT_FILE_URL
    listing, file = scraper.transferit_http.post.call_args_list
    assert listing.args == ("cs",)
    assert listing.kwargs == {
        "params": {"x": TRANSFER_ID},
        "json": [{"a": "f", "c": 1, "r": 1}],
    }
    assert file.args == ("cs",)
    assert file.kwargs == {
        "params": {"x": TRANSFER_ID},
        "json": [{"a": "g", "n": "iGwzmZbT", "pt": 1, "g": 1, "ssl": 1}],
    }
    scraper._get_browser.assert_not_called()


@pytest.mark.parametrize(
    "answers",
    [("-9",), (NO_FILES,), (TWO_FILES,), (ONE_FILE, "[-9]")],
    ids=["missing-transfer", "no-files", "several-files", "missing-file"],
)
def test_transferit_unavailable_returns_none(
    answers: tuple[str, ...], warnings: list[str]
) -> None:
    scraper = _make_transferit_scraper(*answers)

    assert asyncio.run(scraper.get_file_download_link(TRANSFERIT_LINK)) is None
    assert scraper.transferit_http.post.await_count == len(answers)
    assert len(warnings) == 1


def test_transferit_unrecognized_url_returns_none_without_request(
    warnings: list[str],
) -> None:
    scraper = _make_transferit_scraper()
    link = DownloadLinkInfo(server="TransferIt", url="https://transfer.it/")

    assert asyncio.run(scraper.get_file_download_link(link)) is None
    scraper.transferit_http.post.assert_not_called()
    assert len(warnings) == 1


def test_transferit_blocked_error_propagates() -> None:
    scraper = _make_transferit_scraper(error=ScraperBlockedError("blocked"))

    with pytest.raises(ScraperBlockedError):
        asyncio.run(scraper.get_file_download_link(TRANSFERIT_LINK))
