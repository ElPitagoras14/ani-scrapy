# Design

## Context

See proposal.md for motivation and `specs/animeav1-file-download/spec.md` for requirements.

`AnimeAV1Scraper.get_file_download_link` dispatches by `server` to private resolvers. MP4Upload set the pattern: its own `AsyncHttpAdapter`, id parsing in the parser, HTTP errors propagated. `AsyncHttpAdapter.post` only sends form data and takes no query parameters.

transfer.it is run by MEGA and its page is a JavaScript client of MEGA's API. Observed live on 2026-12-28:

- `POST https://g.api.mega.co.nz/cs?x=<transfer_id>` with `[{"a":"f","c":1,"r":1}]` lists the nodes: `[{"f":[{"h":"fa5lBL6J","t":1,...},{"h":"iGwzmZbT","t":0,"s":150515092,...}]}]`. `t` is 0 for files and 1 for folders; `h` is the handle.
- The same URL with `[{"a":"g","n":"<handle>","pt":1,"g":1,"ssl":1}]` returns `[{"s":150515092,"g":"https://gfs….userstorage.mega.co.nz/dl/<token>",...}]`. These are the parameters the site's own code sends.
- The `g` URL answered 206 to a range request without `Referer` or browser User-Agent. The first bytes are a valid MP4 (`ftypisom`): unlike `mega.nz` links, the content arrives already decrypted. The headers are `Content-Type: application/octet-stream` and `Content-Disposition: attachment` with no file name.
- A nonexistent transfer answers HTTP 200 with a bare `-9`; a nonexistent handle answers `[-9]`.
- 10 transfers from 8 different anime all had one folder and one file.

## Goals / Non-Goals

**Goals:**
- Resolve with two small HTTP requests, never downloading the file body.
- Keep answer parsing in the parser and network flow in the scraper.

**Non-Goals:**
- A general MEGA client, or decrypting names or content.

## Decisions

### D1 - MEGA API instead of the browser

"Descargar todo" only opens a URL built from the transfer id and the file handle, so clicking it with Playwright would add Chromium and download handling for nothing.

### D2 - `a:g` command instead of the button's `cs/g` URL

The button opens `https://g.api.mega.co.nz/cs/g?x=<id>&n=<handle>&fn=<name>`, which redirects to the file. It only does so with `Referer: https://transfer.it/`; without it, it redirects back to the transfer page, so a consumer would silently save HTML. It also needs the handle, so it saves no work beyond one request. The `a:g` command, also used by the site, returns the final URL, which needs no headers.

### D3 - `AsyncHttpAdapter.post` accepts `json` and `params`

`post(endpoint, data=None, json=None, params=None) -> str` passes both to `_request`, which keeps the status and timeout mapping. Existing callers are unaffected. It still returns text; the parser decodes the JSON, so malformed bodies become `ScraperParseError` in one place. A dedicated method was rejected because this is the same request with another body.

### D4 - Third adapter instance

`self.transferit_http = AsyncHttpAdapter(base_url=TRANSFERIT_API_URL)`, with `TRANSFERIT_API_URL = "https://g.api.mega.co.nz"` in `constants.py`, closed in `aclose`, like MP4Upload's.

### D5 - Three parser helpers

- `parse_transferit_id(url) -> str | None`: matches `https://transfer.it/t/<id>`, id `[A-Za-z0-9_-]+`, optional trailing slash.
- `parse_transferit_file_handles(text, transfer_id) -> list[str]`: handles of the nodes with `t == 0`; empty when the answer is `-9`.
- `parse_transferit_file_url(text, transfer_id) -> str | None`: the `g` value; `None` when the answer is `-9`.

Both answer parsers accept the bare and the list form of an error code, through one shared private helper.

### D6 - Error behavior

`-9` and a file count other than one → `None` plus a warning, as MP4Upload does for deleted files. Picking the first of several files was rejected because it could return the wrong episode. Any other error code or format → `ScraperParseError` with the transfer id and the code: the rest (quota, password, temporary failure) were not observed, and a visible error is better than a `None` that looks like a deleted file.

### D7 - Version 0.11.0

A new supported server is a minor release.

## Risks / Trade-offs

- [The API is undocumented for transfer.it and may change] → The live test detects it; D2's `cs/g` URL is the first fallback.
- [The file URL carries a token whose lifetime and IP binding were not tested] → Docs say to resolve right before downloading, from the machine that downloads.
- [transfer.it transfers may expire, and older episodes such as `naruto` 1 have no TransferIt link] → Resolution returns `None`; consumers fall back to MP4Upload. The live test may need another episode over time.
- [MEGA limits transfer volume per IP] → Affects the consumer's download, not resolution; not handled.

## Migration Plan

Additive. Rollback is reverting the release.
