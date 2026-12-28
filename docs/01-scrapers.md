# Scrapers

All scrapers inherit from `BaseScraper` and share the same public API. The implementation may vary per provider, but the method signatures are identical.

## Imports

```python
from ani_scrapy import JKAnimeScraper, AnimeAV1Scraper
```

## Public Methods

All scrapers provide the following methods:

### search_anime

```python
async def search_anime(query: str, page: int = 1) -> PagedSearchAnimeInfo
```

Searches for anime on the provider site.

**Parameters:**

- `query`: Search term (min 3 characters)
- `page`: Page number (default: 1)

**Raises:**

- `ValueError` for invalid parameters
- `ScraperBlockedError` if request is blocked
- `ScraperTimeoutError` on timeout
- `ScraperParseError` on parsing errors

### get_anime_info

```python
async def get_anime_info(anime_id: str, include_episodes: bool = True) -> AnimeInfo
```

Gets detailed anime information.

**Parameters:**

- `anime_id`: Anime identifier
- `include_episodes`: Include episodes in the returned `AnimeInfo` object (default: True)

**Raises:**

- `TypeError` for invalid anime_id
- `ScraperBlockedError` if request is blocked
- `ScraperTimeoutError` on timeout
- `ScraperParseError` on parsing errors

### get_new_episodes

```python
async def get_new_episodes(anime_id: str, last_episode_number: int) -> list[EpisodeInfo]
```

Fetches newly released episodes for an anime starting from the last known episode.

**Parameters:**

- `anime_id`: Anime identifier.
- `last_episode_number`: Last known episode number (>=0).

**Returns:**

- A list of `EpisodeInfo` objects representing the new episodes found.

**Raises:**

- `ValueError` if `last_episode_number` is invalid.
- `TypeError` if `anime_id` is invalid.
- `ScraperBlockedError` if the request is blocked.
- `ScraperTimeoutError` on timeout.
- `ScraperParseError` if parsing the response fails.

### get_table_download_links

```python
async def get_table_download_links(anime_id: str, episode_number: int) -> EpisodeDownloadInfo
```

Gets direct download links from table servers.

**Parameters:**

- `anime_id`: Anime identifier
- `episode_number`: Episode number (>=0)

**Raises:**

- `ValueError` for invalid episode_number
- `ScraperBlockedError` if request is blocked
- `ScraperTimeoutError` on timeout
- `ScraperParseError` on parsing errors

### get_iframe_download_links

```python
async def get_iframe_download_links(anime_id: str, episode_number: int) -> EpisodeDownloadInfo
```

Gets download links from iframe-embedded content.

**Parameters:**

- `anime_id`: Anime identifier
- `episode_number`: Episode number (>=0)

**Raises:**

- `ValueError` for invalid episode_number
- `ScraperBlockedError` if request is blocked
- `ScraperTimeoutError` on timeout
- `ScraperParseError` on parsing errors

### get_file_download_link

```python
async def get_file_download_link(download_info: DownloadLinkInfo) -> str | None
```

Resolves final download URLs from intermediate links.

**Parameters:**

- `download_info`: Download information object

**Raises:**

- `TypeError` for invalid download_info
- `ScraperTimeoutError` on timeout

## Supported Servers

| Service         | AnimeFLV | JKAnime | AnimeAV1 |
| --------------- | -------- | ------- | -------- |
| Streamwish (SW) | ✅       | ✅      | ❌       |
| YourUpload      | ✅       | ❌      | ❌       |
| Mediafire       | ❌       | ✅      | ❌       |
| Pixeldrain      | ❌       | ❌      | ✅       |
| UPNShare        | ❌       | ❌      | ✅       |
| MP4Upload       | ❌       | ❌      | ✅       |
| TransferIt      | ❌       | ❌      | ✅       |

The same information is available in code as `SUPPORTED_SERVERS`, a dict from platform to supported servers:

```python
from ani_scrapy import SUPPORTED_SERVERS

valid = [l for l in links.download_links if l.server in SUPPORTED_SERVERS["jkanime"]]
```

---

## Provider-specific Notes

### AnimeFLV (deprecated)

- The site moved and the provider no longer works; it will be removed in a future version.
- All methods work with HTTP-only except `get_iframe_download_links` and `get_file_download_link` which require a browser.

### JKAnime

- `get_anime_info` with `include_episodes=True` requires a browser.
- `get_new_episodes` requires a browser.
- `get_table_download_links` requires a browser.
- `get_iframe_download_links` requires a browser.

### AnimeAV1

- All methods work with HTTP-only.
- `get_file_download_link` requires a browser only for UPNShare server.
- MP4Upload resolves from the table links (`get_table_download_links`) over HTTP only. Iframe links (`embed-<id>.html`) are not resolved and return `None`.
- Downloading an MP4Upload file URL needs the header `Referer: https://www.mp4upload.com/` (without it the host answers 403). Resolve the link right before downloading, from the machine that downloads.
- Known limitation: MP4Upload currently returns `None`. The site now requires a 30 s wait and then a Cloudflare Turnstile captcha before serving the file.
- TransferIt resolves over HTTP only (no browser). Downloading the file URL needs no special headers. The URL carries no file name, so choose one when saving. Resolve the link right before downloading, from the machine that downloads.

---

## Resource Management

All scrapers implement the async context manager protocol:

```python
async with AnimeAV1Scraper() as scraper:
    # ... use scraper
# Resources are automatically closed here
```

You can also manually close resources using `aclose()`:

```python
scraper = AnimeAV1Scraper()
try:
    info = await scraper.get_anime_info("anime-id")
finally:
    await scraper.aclose()  # Always close to release resources
```

The `aclose()` method ensures:

- HTTP session is closed
- Browser (if created) is closed
- Playwright context is properly cleaned up
