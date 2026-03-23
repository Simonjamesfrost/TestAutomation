"""
SPA-aware page navigator.

Discovers routes via three strategies (tried in order):

  1. Real <a href> links  — fast, works on traditional multi-page apps
  2. SPA click-discovery  — clicks each href="#" link and watches for a URL
                            change; handles React/Angular/Vue router navigation
  3. known_routes         — explicit list in the SUT YAML profile; always
                            added regardless of what auto-discovery finds

Strategies 1 and 2 are combined automatically. known_routes is a safety net
for deep or auth-gated routes the crawler can't reach by clicking alone.
"""

from __future__ import annotations

from urllib.parse import urljoin, urlparse

from playwright.async_api import Page, TimeoutError as PlaywrightTimeout

from utils.logger import get_logger

logger = get_logger(__name__)

_NAV_TIMEOUT = 20_000
_IDLE_TIMEOUT = 8_000
_CLICK_NAV_TIMEOUT = 1_500   # short — we just want to know if a click causes navigation
_MAX_SPA_PROBES = 15         # cap per page — avoids probing every button on large SPAs


class Navigator:
    def __init__(
        self,
        base_url: str,
        max_depth: int = 3,
        exclude_paths: list[str] | None = None,
        known_routes: list[str] | None = None,
    ) -> None:
        self._base = base_url.rstrip("/")
        self._base_host = urlparse(base_url).netloc
        self._max_depth = max_depth
        self._exclude = exclude_paths or []
        self._known_routes = known_routes or []
        self._visited: set[str] = set()

    def _is_internal(self, url: str) -> bool:
        parsed = urlparse(url)
        return parsed.netloc == "" or parsed.netloc == self._base_host

    def _is_excluded(self, path: str) -> bool:
        return any(path.startswith(exc) for exc in self._exclude)

    def _normalise(self, href: str, current_url: str) -> str | None:
        full = urljoin(current_url, href)
        parsed = urlparse(full)
        # Drop fragment — treat /page#section as /page
        normalised = parsed._replace(fragment="").geturl()
        # Reject bare base URL with no path (would just re-crawl root endlessly)
        if normalised.rstrip("/") == self._base:
            return None
        return normalised

    # ------------------------------------------------------------------
    # Strategy 1: real href links
    # ------------------------------------------------------------------

    async def _collect_real_links(self, page: Page) -> list[str]:
        """Collect <a href> links that have a real path (not # or javascript:)."""
        hrefs = await page.eval_on_selector_all(
            "a[href]", "els => els.map(e => e.getAttribute('href'))"
        )
        links = []
        for href in hrefs:
            if not href:
                continue
            if href.startswith(("mailto:", "javascript:", "#", "tel:")):
                continue
            normalised = self._normalise(href, page.url)
            if normalised and self._is_internal(normalised):
                path = urlparse(normalised).path
                if not self._is_excluded(path):
                    links.append(normalised)
        return links

    # ------------------------------------------------------------------
    # Strategy 2: SPA click-discovery
    # ------------------------------------------------------------------

    async def _collect_spa_routes(self, page: Page) -> list[str]:
        """
        Click each href="#" anchor and watch for a URL change.
        Restores the original URL after each probe so the page state is clean.

        This handles React Router, Vue Router, Angular Router etc. where
        navigation is driven by JavaScript and links have href="#".
        """
        discovered: list[str] = []
        origin_url = page.url

        # Find all JavaScript-navigated anchors on this page
        js_links = await page.query_selector_all('a[href="#"], a:not([href])')
        logger.debug(f"SPA probe: {len(js_links)} JS-nav links found on {origin_url}")

        for handle in js_links[:_MAX_SPA_PROBES]:
            try:
                # Listen for any navigation that happens within the timeout
                async with page.expect_navigation(timeout=_CLICK_NAV_TIMEOUT):
                    await handle.click()

                new_url = page.url
                if new_url != origin_url:
                    normalised = self._normalise(new_url, new_url)
                    if normalised and self._is_internal(normalised):
                        path = urlparse(normalised).path
                        if not self._is_excluded(path) and normalised not in discovered:
                            discovered.append(normalised)
                            logger.debug(f"SPA route found: {normalised}")
                    # Navigate back so the next click starts from the same base
                    await self.navigate_to(page, origin_url)

            except PlaywrightTimeout:
                # Click didn't cause navigation — not a route link
                pass
            except Exception as e:
                logger.debug(f"SPA probe error: {e}")
                # Recover to origin if something went wrong
                try:
                    await self.navigate_to(page, origin_url)
                except Exception:
                    pass

        return discovered

    # ------------------------------------------------------------------
    # Strategy 3: known_routes from SUT profile
    # ------------------------------------------------------------------

    def _known_route_urls(self) -> list[str]:
        urls = []
        for route in self._known_routes:
            if route.startswith("http"):
                urls.append(route)
            else:
                urls.append(self._base + "/" + route.lstrip("/"))
        return urls

    # ------------------------------------------------------------------
    # Navigation
    # ------------------------------------------------------------------

    async def navigate_to(self, page: Page, url: str) -> bool:
        try:
            await page.goto(url, timeout=_NAV_TIMEOUT, wait_until="domcontentloaded")
            try:
                await page.wait_for_load_state("networkidle", timeout=_IDLE_TIMEOUT)
            except PlaywrightTimeout:
                pass  # domcontentloaded is enough — networkidle is best-effort
            return True
        except PlaywrightTimeout:
            logger.warning(f"Timeout navigating to {url}")
            return False
        except Exception as e:
            logger.warning(f"Failed to navigate to {url}: {e}")
            return False

    # ------------------------------------------------------------------
    # Main entry point
    # ------------------------------------------------------------------

    async def discover_routes(self, page: Page) -> list[str]:
        """
        BFS crawl combining real-href, SPA-click, and known_routes discovery.
        Returns an ordered list of unique URLs to extract elements from.
        """
        # Seed the queue with the current page + any known routes
        seed_urls = [page.url] + self._known_route_urls()
        queue: list[tuple[str, int]] = [(u, 0) for u in seed_urls]
        ordered: list[str] = []

        while queue:
            url, depth = queue.pop(0)
            if url in self._visited:
                continue
            if depth > self._max_depth:
                continue

            self._visited.add(url)
            ordered.append(url)

            if depth >= self._max_depth:
                continue

            if not await self.navigate_to(page, url):
                continue

            # Strategy 1: real hrefs
            real_links = await self._collect_real_links(page)

            # Strategy 2: SPA click-discovery
            # Skip if known_routes already provide unvisited destinations —
            # those are seeded into the queue directly and don't need probing.
            spa_routes: list[str] = []
            unvisited_known = [u for u in self._known_route_urls() if u not in self._visited]
            if len(real_links) < 3 and not unvisited_known:
                logger.info(f"Few real links on {url} — running SPA click-discovery (max {_MAX_SPA_PROBES} probes)")
                spa_routes = await self._collect_spa_routes(page)
                # Restore page after SPA probing
                await self.navigate_to(page, url)

            for link in real_links + spa_routes:
                if link not in self._visited:
                    queue.append((link, depth + 1))

        logger.info(f"Route discovery complete: {len(ordered)} routes found")
        return ordered
