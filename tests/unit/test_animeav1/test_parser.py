from __future__ import annotations

import pytest

from ani_scrapy.core.exceptions import ScraperParseError
from ani_scrapy.core.schemas import AnimeType
from ani_scrapy.providers.animeav1.parser import AnimeAV1Parser

MEDIA_HTML = """
<html><body>
<script>
  __sveltekit_x.resolve({ media: { id: 42, title: "Test Anime",
    synopsis: "A synopsis", slug: "test-anime",
    category: { name: "TV Anime" },
    genres: [{ name: "Action" }],
    episodes: [{ number: 1 }, { number: 2 }],
    relations: [] } });
</script>
</body></html>
"""

NO_MEDIA_HTML = "<html><body><h1>Error</h1></body></html>"


def test_parse_anime_info_with_media_data() -> None:
    info = AnimeAV1Parser.parse_anime_info(MEDIA_HTML, "test-anime")

    assert info.title == "Test Anime"
    assert info.type == AnimeType.TV
    assert info.genres == ["Action"]
    assert [ep.episode_number for ep in info.episodes] == [1, 2]


def test_parse_anime_info_without_media_data_raises() -> None:
    with pytest.raises(ScraperParseError) as info:
        AnimeAV1Parser.parse_anime_info(NO_MEDIA_HTML, "missing-anime")

    assert "missing-anime" in str(info.value)


@pytest.mark.parametrize(
    "url",
    [
        "https://www.mp4upload.com/fevqfos5cs7q",
        "https://mp4upload.com/fevqfos5cs7q",
    ],
)
def test_parse_mp4upload_file_id(url: str) -> None:
    assert AnimeAV1Parser.parse_mp4upload_file_id(url) == "fevqfos5cs7q"


@pytest.mark.parametrize(
    "url",
    [
        "https://www.mp4upload.com/embed-fevqfos5cs7q.html",
        "https://example.com/fevqfos5cs7q",
        "https://www.mp4upload.com/",
        "",
    ],
)
def test_parse_mp4upload_file_id_rejects_other_urls(url: str) -> None:
    assert AnimeAV1Parser.parse_mp4upload_file_id(url) is None


TRANSFER_ID = "AbC123_-xyz"
FOLDER_NODE = '{"h":"fa5lBL6J","t":1}'
FILE_NODE = '{"h":"iGwzmZbT","t":0,"s":150515092}'


def _listing(*nodes: str) -> str:
    return '[{"f":[' + ",".join(nodes) + "]}]"


@pytest.mark.parametrize(
    "url",
    [
        f"https://transfer.it/t/{TRANSFER_ID}",
        f"https://transfer.it/t/{TRANSFER_ID}/",
    ],
)
def test_parse_transferit_id(url: str) -> None:
    assert AnimeAV1Parser.parse_transferit_id(url) == TRANSFER_ID


@pytest.mark.parametrize(
    "url",
    [
        f"https://example.test/t/{TRANSFER_ID}",
        "https://transfer.it/",
        "https://transfer.it/t/",
        f"https://transfer.it/t/{TRANSFER_ID}/extra",
    ],
)
def test_parse_transferit_id_rejects_other_urls(url: str) -> None:
    assert AnimeAV1Parser.parse_transferit_id(url) is None


@pytest.mark.parametrize(
    ("text", "handles"),
    [
        (_listing(FOLDER_NODE, FILE_NODE), ["iGwzmZbT"]),
        (
            _listing(FOLDER_NODE, FILE_NODE, '{"h":"second","t":0}'),
            ["iGwzmZbT", "second"],
        ),
        (_listing(FOLDER_NODE), []),
        ("-9", []),
        ("[-9]", []),
    ],
)
def test_parse_transferit_file_handles(text: str, handles: list[str]) -> None:
    result = AnimeAV1Parser.parse_transferit_file_handles(text, TRANSFER_ID)

    assert result == handles


def test_parse_transferit_file_url() -> None:
    file_url = "https://gfs1.userstorage.mega.co.nz/dl/token"
    text = f'[{{"s":150515092,"g":"{file_url}"}}]'

    assert AnimeAV1Parser.parse_transferit_file_url(text, TRANSFER_ID) == file_url


@pytest.mark.parametrize("text", ["-9", "[-9]"])
def test_parse_transferit_file_url_of_missing_file(text: str) -> None:
    assert AnimeAV1Parser.parse_transferit_file_url(text, TRANSFER_ID) is None


@pytest.mark.parametrize(
    "parse",
    [
        AnimeAV1Parser.parse_transferit_file_handles,
        AnimeAV1Parser.parse_transferit_file_url,
    ],
)
@pytest.mark.parametrize(
    "text",
    [
        "-3",
        "[-17]",
        "<html></html>",
        "[]",
        "[{}]",
        "{}",
        '[{"f":[{"t":0}]}]',
        '[{"f":[{"h":"abc"}]}]',
    ],
)
def test_parse_transferit_unexpected_answer_raises(parse, text: str) -> None:
    with pytest.raises(ScraperParseError) as info:
        parse(text, TRANSFER_ID)

    assert TRANSFER_ID in str(info.value)
