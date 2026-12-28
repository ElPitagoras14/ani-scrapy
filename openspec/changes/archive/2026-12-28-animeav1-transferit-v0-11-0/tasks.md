# Tasks

## 1. HTTP adapter

- [x] 1.1 Write failing tests in `tests/unit/test_core/test_http.py` for `AsyncHttpAdapter.post` with `json` and `params`: the JSON body and query string are sent, the text is returned, and a 403 raises `ScraperBlockedError`. Verify they fail.
- [x] 1.2 Add `json` and `params` to `post` in `src/ani_scrapy/core/http.py` (design D3). Verify the 1.1 tests and the existing adapter tests pass.

## 2. Parser

- [x] 2.1 Write failing tests in `tests/unit/test_animeav1/test_parser.py` for the three helpers in design D5, with trimmed copies of the answers in the design's Context: valid and rejected URLs (other host, no id, extra path); one file, several files and no files; a file URL; `-9` and `[-9]`; another error code, invalid JSON and missing keys raise `ScraperParseError` containing the transfer id. Verify they fail.
- [x] 2.2 Implement the helpers in `src/ani_scrapy/providers/animeav1/parser.py`. Verify the 2.1 tests pass.

## 3. Scraper and supported servers

- [x] 3.1 Write failing tests in `tests/unit/test_animeav1/test_scraper.py`, mocking `scraper.transferit_http.post` with `AsyncMock`: a link returns the file URL and both requests carry the transfer id and the expected command; a missing transfer, a missing file and several files return `None`; an unrecognized URL returns `None` without calling the adapter; `ScraperBlockedError` propagates; `_get_browser` is not called. Assert `TransferIt` is in `SUPPORTED_SERVERS["animeav1"]` in `tests/unit/test_core/test_servers.py`. Verify they fail.
- [x] 3.2 Add `TRANSFERIT_API_URL` to the provider's `constants.py`, `"TransferIt"` to `src/ani_scrapy/core/constants/servers.py`, and the adapter (closed in `aclose`), dispatch branch and `_get_transferit_download_link` resolver to `scraper.py`. Verify the 3.1 tests pass.
- [ ] 3.3 Add a live test in `tests/integration/test_animeav1_live.py` that resolves the `TransferIt` link of `seitokai-ni-mo-ana-wa-aru` episode 12 and requests its first bytes without `Referer`, expecting HTTP 200 or 206 and `ftyp` at bytes 4-8. Verify with `uv run pytest -m live tests/integration/test_animeav1_live.py`.
  - Not marked: the new TransferIt live test passes, but the command fails because of two other tests in the file: `test_get_file_download_link_mp4upload` (MP4Upload now requires a 30 s wait and a Cloudflare Turnstile captcha) and `test_get_file_download_link` (`naruto` 1 only offers MP4Upload and UPNShare; UPNShare times out waiting for its download button).
- [x] 3.4 Update `docs/01-scrapers.md`: TransferIt row in "Supported Servers" and AnimeAV1 notes (HTTP only, no special headers, no file name in the URL, resolve right before downloading). Verify by reading both sections.
- [x] 3.5 Update `.claude/skills/ani-scrapy/SKILL.md`: frontmatter `description`, the `SUPPORTED_SERVERS["animeav1"]` comment, the HTTP/browser table, the servers table and the same notes. Verify with `rg -n "TransferIt" docs/01-scrapers.md .claude/skills/ani-scrapy/SKILL.md`.

## 4. Release prep

- [x] 4.1 Add `## 0.11.0` on top of `CHANGELOG.md` with an `Added` entry for TransferIt, written from the user's side. Verify it is the first version listed.
- [x] 4.2 Set `version` to 0.11.0 in `pyproject.toml` and run `uv lock`. Verify `git diff uv.lock` changes only the `ani-scrapy` version line and `uv build --out-dir <scratch dir>` succeeds.
- [ ] 4.3 Verify that `uv run pytest`, `uv run pytest -m live`, `uv run ruff check src tests`, `uv run ruff format --check src tests` and `openspec validate animeav1-transferit-v0-11-0 --strict` all pass.
  - Not marked: `uv run pytest`, both ruff commands and `openspec validate --strict` pass; `uv run pytest -m live` ends with 9 passed, 1 xfailed and the 2 AnimeAV1 failures described in 3.3.
