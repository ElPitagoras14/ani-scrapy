# Proposal

## Why

AnimeAV1 now offers a `TransferIt` link (`https://transfer.it/t/<transfer_id>`) in the downloads of recent episodes, and the library does not support it. MP4Upload is the only server that resolves today, so a second one keeps episodes downloadable when MP4Upload fails. Checked live on 2026-12-28 with `seitokai-ni-mo-ana-wa-aru` episode 12, the link resolves to the video file with two plain HTTP requests and no browser.

## What Changes

- `get_file_download_link` resolves AnimeAV1 links whose server is `TransferIt` to a direct HTTPS URL to the video file, over HTTP only, without opening the page or clicking "Descargar todo".
- `TransferIt` is added to `SUPPORTED_SERVERS["animeav1"]`.
- A transfer that does not exist, or that does not contain exactly one file, returns `None` with a warning. HTTP failures and unreadable answers raise the usual `ScraperError` subclasses.
- The returned URL needs no special headers. It carries no file name, so consumers choose the name when saving; this is documented.
- Release 0.11.0 (new supported server).

Non-goals: password-protected transfers, transfers with several files (zip), `mega.nz` links (server `Mega`), returning the original file name, and `DUB` links, which `get_table_download_links` does not return today.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `animeav1-file-download`: adds requirements for resolving `TransferIt` links; the MP4Upload requirements do not change.

## Impact

- Code: `src/ani_scrapy/providers/animeav1/{constants,parser,scraper}.py`, `src/ani_scrapy/core/constants/servers.py`, and `src/ani_scrapy/core/http.py` (`post` accepts a JSON body and query parameters).
- Tests: unit tests for the adapter, parser, scraper and supported servers; `tests/integration/test_animeav1_live.py`.
- Docs: `docs/01-scrapers.md`, `.claude/skills/ani-scrapy/SKILL.md`, `CHANGELOG.md`.
- Release: `pyproject.toml` and `uv.lock` to 0.11.0. No new dependencies.
- Consumers that filter by `SUPPORTED_SERVERS["animeav1"]` start receiving `TransferIt` links.
