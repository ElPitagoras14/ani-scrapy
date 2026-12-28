"""AnimeAV1 scraper."""

import time
from datetime import datetime
from urllib.parse import urljoin

from ani_scrapy.core.log import logger

from ani_scrapy.core.base import BaseScraper
from ani_scrapy.core.browser import AsyncBrowser
from ani_scrapy.core.http import AsyncHttpAdapter
from ani_scrapy.providers.animeav1.parser import AnimeAV1Parser
from ani_scrapy.providers.animeav1.constants import (
    BASE_URL,
    MP4UPLOAD_URL,
    SEARCH_ENDPOINT,
    TRANSFERIT_API_URL,
)
from ani_scrapy.core.schemas import (
    PagedSearchAnimeInfo,
    AnimeInfo,
    EpisodeInfo,
    EpisodeDownloadInfo,
    DownloadLinkInfo,
)


class AnimeAV1Scraper(BaseScraper):
    """AnimeAV1 scraper."""

    def __init__(
        self,
        headless: bool = True,
        executable_path: str | None = None,
        external_browser: AsyncBrowser | None = None,
        schedule_cache_ttl: float | None = None,
    ):
        """AnimeAV1 scraper.

        Args:
            headless: Run the browser without a visible window.
            executable_path: Path to a custom browser executable.
            external_browser: Browser instance to reuse.
            schedule_cache_ttl: Seconds the schedule is cached; None never expires.
        """
        super().__init__(
            headless=headless,
            executable_path=executable_path,
            external_browser=external_browser,
        )
        self.http = AsyncHttpAdapter(base_url=BASE_URL)
        self.mp4upload_http = AsyncHttpAdapter(base_url=MP4UPLOAD_URL)
        self.transferit_http = AsyncHttpAdapter(base_url=TRANSFERIT_API_URL)
        self.parser = AnimeAV1Parser()
        self._schedule_cache: dict[str, datetime] = {}
        self._schedule_cache_ttl = schedule_cache_ttl
        self._schedule_cached_at = 0.0

    async def search_anime(
        self,
        query: str,
        page: int = 1,
    ) -> PagedSearchAnimeInfo:
        """Search anime."""

        logger.info("Searching anime | query={query}", query=query)

        self._validate_page(page)

        html = await self.http.get(
            SEARCH_ENDPOINT, params={"search": query, "page": page}
        )
        animes = self.parser.parse_search_results(html)
        total_pages = self.parser.parse_total_pages(html)

        logger.info("Search completed | count={count}", count=len(animes))

        return PagedSearchAnimeInfo(
            page=page,
            total_pages=total_pages,
            animes=animes,
        )

    async def get_anime_info(
        self,
        anime_id: str,
        include_episodes: bool = True,
    ) -> AnimeInfo:
        """Get anime info."""

        logger.info("Getting anime info | anime_id={anime_id}", anime_id=anime_id)

        html = await self.http.get(f"media/{anime_id}")
        anime_info = self.parser.parse_anime_info(html, anime_id, include_episodes)

        # If not finished, fetch schedule for next episode date
        if not anime_info.is_finished and not anime_info.next_episode_date:
            schedule = await self._get_schedule()
            if anime_id in schedule:
                anime_info.next_episode_date = schedule[anime_id]

        logger.info("Anime info fetched")
        return anime_info

    def _is_schedule_cache_expired(self) -> bool:
        if self._schedule_cache_ttl is None:
            return False
        age = time.monotonic() - self._schedule_cached_at
        return age >= self._schedule_cache_ttl

    async def _get_schedule(self) -> dict[str, datetime]:
        """Get schedule from /horario page."""

        if self._schedule_cache and not self._is_schedule_cache_expired():
            return self._schedule_cache

        try:
            html = await self.http.get("horario")
            schedule = self.parser.parse_schedule(html)
            self._schedule_cache = schedule
            self._schedule_cached_at = time.monotonic()
            return schedule
        except Exception as e:
            logger.warning("Failed to get schedule | error={error}", error=str(e))
            return {}

    async def get_new_episodes(
        self,
        anime_id: str,
        last_episode_number: int,
    ) -> list[EpisodeInfo]:
        """Get new episodes since last_episode_number."""

        logger.info(
            "Getting new episodes | anime_id={anime_id} last_episode_number={last_episode_number}",
            anime_id=anime_id,
            last_episode_number=last_episode_number,
        )

        html = await self.http.get(f"media/{anime_id}")
        anime_info = self.parser.parse_anime_info(html, anime_id, include_episodes=True)

        new_episodes = [
            ep for ep in anime_info.episodes if ep.episode_number > last_episode_number
        ]

        logger.info("New episodes fetched | count={count}", count=len(new_episodes))
        return new_episodes

    async def get_table_download_links(
        self,
        anime_id: str,
        episode_number: int,
    ) -> EpisodeDownloadInfo:
        """Get table download links for an episode."""

        logger.info(
            "Getting table download links | anime_id={anime_id} episode_number={episode_number}",
            anime_id=anime_id,
            episode_number=episode_number,
        )

        self._validate_episode_number(episode_number)

        html = await self.http.get(f"media/{anime_id}/{episode_number}")
        download_links = self.parser.parse_episode_page(html, anime_id)

        logger.info(
            "Table download links fetched | count={count}",
            count=len(download_links),
        )
        return EpisodeDownloadInfo(
            episode_number=episode_number,
            download_links=download_links,
        )

    async def get_iframe_download_links(
        self,
        anime_id: str,
        episode_number: int,
    ) -> EpisodeDownloadInfo:
        """Get iframe download links for an episode."""

        logger.info(
            "Getting iframe download links | anime_id={anime_id} episode_number={episode_number}",
            anime_id=anime_id,
            episode_number=episode_number,
        )

        self._validate_episode_number(episode_number)

        html = await self.http.get(f"media/{anime_id}/{episode_number}")
        iframe_links = self.parser.parse_episode_embeds(html)

        logger.info(
            "Iframe download links fetched | count={count}",
            count=len(iframe_links),
        )
        return EpisodeDownloadInfo(
            episode_number=episode_number,
            download_links=iframe_links,
        )

    async def get_file_download_link(
        self,
        download_info: DownloadLinkInfo,
    ) -> str | None:
        """Get file download link from download info."""

        if not isinstance(download_info, DownloadLinkInfo):
            raise TypeError("download_info must be a DownloadLinkInfo object")

        server = download_info.server
        url = download_info.url

        if url is None:
            return None

        logger.info("Getting file download link | server={server}", server=server)

        if server == "PDrain":
            return await self._get_pdrawin_download_link(url)
        elif server == "UPNShare":
            return await self._get_upnshare_download_link(url)
        elif server == "MP4Upload":
            return await self._get_mp4upload_download_link(url)
        elif server == "TransferIt":
            return await self._get_transferit_download_link(url)
        else:
            logger.warning("Server not supported | server={server}", server=server)
            return None

    async def _get_pdrawin_download_link(self, url: str) -> str | None:
        """Get PDrain download link."""
        file_id = url.split("/")[-1].split("?")[0]
        return f"https://pixeldrain.com/api/file/{file_id}?download"

    async def _get_mp4upload_download_link(self, url: str) -> str | None:
        """Get MP4Upload download link from a table link."""

        file_id = self.parser.parse_mp4upload_file_id(url)
        if file_id is None:
            logger.warning("MP4Upload link is not a table link | url={url}", url=url)
            return None

        location = await self.mp4upload_http.post_redirect_location(
            file_id,
            {
                "op": "download2",
                "id": file_id,
                "rand": "",
                "referer": "",
                "method_free": "Free Download",
                "method_premium": "",
            },
        )

        if location is None:
            logger.warning(
                "MP4Upload file not available | file_id={file_id}", file_id=file_id
            )
            return None

        return urljoin(MP4UPLOAD_URL, location)

    async def _get_transferit_download_link(self, url: str) -> str | None:
        """Get TransferIt download link from the MEGA API."""

        transfer_id = self.parser.parse_transferit_id(url)
        if transfer_id is None:
            logger.warning("Not a TransferIt transfer link | url={url}", url=url)
            return None

        params = {"x": transfer_id}
        listing = await self.transferit_http.post(
            "cs", params=params, json=[{"a": "f", "c": 1, "r": 1}]
        )
        handles = self.parser.parse_transferit_file_handles(listing, transfer_id)
        if len(handles) != 1:
            logger.warning(
                "TransferIt transfer without a single file | transfer_id={transfer_id} files={files}",
                transfer_id=transfer_id,
                files=len(handles),
            )
            return None

        answer = await self.transferit_http.post(
            "cs",
            params=params,
            json=[{"a": "g", "n": handles[0], "pt": 1, "g": 1, "ssl": 1}],
        )
        file_url = self.parser.parse_transferit_file_url(answer, transfer_id)
        if file_url is None:
            logger.warning(
                "TransferIt file not available | transfer_id={transfer_id}",
                transfer_id=transfer_id,
            )
        return file_url

    async def _get_upnshare_download_link(self, url: str) -> str | None:
        """Get UPNShare download link."""

        separator = "&" if "?" in url else "?"
        dl_url = f"{url}{separator}dl=1"

        try:
            browser = await self._get_browser()
            async with await browser.new_page() as page:
                await page.goto(dl_url)

                await page.wait_for_load_state("networkidle")
                await page.wait_for_timeout(2000)

                await page.evaluate(
                    """() => {
                        const overlay = document.querySelector('div[style*="z-index: 2147483647"]');
                        if (overlay) {
                            overlay.remove();
                        }
                    }"""
                )

                button = await page.wait_for_selector(
                    "button.downloader-button", timeout=10000
                )

                if button:
                    await button.dispatch_event("click")

                    anchor = await page.wait_for_selector(
                        "a.downloader-button[href][download]", timeout=15000
                    )

                    if anchor is not None:
                        download_url = await anchor.get_attribute("href")
                        return download_url

        except Exception as e:
            logger.warning(
                "Failed to get UPNShare download link | error={error}",
                error=str(e),
            )

        return None

    async def aclose(self) -> None:
        """Cleanup resources."""
        await self.http.close()
        await self.mp4upload_http.close()
        await self.transferit_http.close()
        await super().aclose()
