"""
Crawler agent entry point.

Usage:
    python -m agents.crawler --sut config/suts/veeva_crm.yaml
    python -m agents.crawler --sut config/suts/snowflake.yaml --depth 2

Output:
    output/evidence/{sut_name}/{timestamp}/  — masked screenshots
    output/crawl_map_{sut_name}.json         — page + element map
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from datetime import datetime
from pathlib import Path

import yaml
from playwright.async_api import async_playwright

from utils.logger import configure_logging, get_logger
from utils.masker import SensitiveMasker
from .auth.base import AuthenticationError
from .auth.okta import OktaAuthHandler
from .auth.basic import BasicAuthHandler
from .extractor import extract_elements
from .navigator import Navigator
from .schema import CrawlMap, CrawledPage

logger = get_logger(__name__)


def _load_profile(path: str) -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


def _build_auth_handler(auth_config: dict, evidence_dir: str, masker: SensitiveMasker):
    auth_type = auth_config.get("type", "none")

    if auth_type == "okta":
        return OktaAuthHandler(
            username_env=auth_config["username_env"],
            password_env=auth_config["password_env"],
            okta_domain=auth_config["okta_domain"],
            evidence_dir=evidence_dir,
            masker=masker,
        )
    if auth_type == "basic":
        return BasicAuthHandler(
            username_env=auth_config["username_env"],
            password_env=auth_config["password_env"],
            username_selector=auth_config["username_selector"],
            password_selector=auth_config["password_selector"],
            submit_selector=auth_config["submit_selector"],
            success_url_fragment=auth_config["success_url_fragment"],
            evidence_dir=evidence_dir,
            masker=masker,
        )
    if auth_type == "none":
        return None

    raise ValueError(f"Unknown auth type: {auth_type}")


async def crawl(profile_path: str, depth_override: int | None = None) -> CrawlMap:
    profile = _load_profile(profile_path)
    sut_name = profile["name"]
    base_url = profile["base_url"]
    crawl_cfg = profile.get("crawl", {})
    auth_cfg = profile.get("auth", {"type": "none"})

    max_depth = depth_override or crawl_cfg.get("max_depth", 3)
    exclude_paths = crawl_cfg.get("exclude_paths", [])
    known_routes = crawl_cfg.get("known_routes", [])

    # Evidence directory — timestamped so runs don't overwrite each other
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    evidence_dir = f"output/evidence/{sut_name}/{timestamp}"
    Path(evidence_dir).mkdir(parents=True, exist_ok=True)

    # Masker — credentials registered once auth handler is built
    masker = SensitiveMasker.from_env(
        [auth_cfg.get("username_env", ""), auth_cfg.get("password_env", "")]
    )
    configure_logging(masker=masker)

    logger.info(f"Starting crawl: {sut_name} ({base_url}) depth={max_depth}")

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=os.environ.get("CRAWLER_HEADLESS", "true").lower() == "true"
        )
        context = await browser.new_context(
            ignore_https_errors=True,
            viewport={"width": 1440, "height": 900},
        )
        page = await context.new_page()

        # Navigate to base URL — this triggers SSO redirect if OKTA is configured
        await page.goto(base_url, wait_until="domcontentloaded")

        # Authenticate
        auth_handler = _build_auth_handler(auth_cfg, evidence_dir, masker)
        if auth_handler:
            try:
                await auth_handler.authenticate(page)
            except AuthenticationError as e:
                logger.error(f"Authentication failed: {e}")
                await browser.close()
                raise

        # Crawl
        navigator = Navigator(
            base_url=base_url,
            max_depth=max_depth,
            exclude_paths=exclude_paths,
            known_routes=known_routes,
        )

        crawl_map = CrawlMap(sut_name=sut_name, base_url=base_url)
        routes = await navigator.discover_routes(page)

        for url in routes:
            logger.info(f"Extracting elements: {url}")
            if page.url != url:
                if not await navigator.navigate_to(page, url):
                    continue

            elements = await extract_elements(page)

            # Evidence screenshot — password fields masked
            masks = await masker.playwright_masks(page)
            route_slug = url.replace(base_url, "").strip("/").replace("/", "_") or "home"
            screenshot_path = f"{evidence_dir}/{route_slug}.png"
            await page.screenshot(path=screenshot_path, mask=masks, full_page=True)

            from urllib.parse import urlparse
            crawl_map.pages.append(
                CrawledPage(
                    route=urlparse(url).path or "/",
                    url=url,
                    title=await page.title(),
                    elements=elements,
                    screenshot_path=screenshot_path,
                )
            )

        await browser.close()

    logger.info(
        f"Crawl complete: {crawl_map.page_count()} pages, "
        f"{crawl_map.element_count()} elements"
    )

    # Write crawl map
    output_path = f"output/crawl_map_{sut_name}.json"
    Path("output").mkdir(exist_ok=True)
    with open(output_path, "w") as f:
        f.write(crawl_map.model_dump_json(indent=2))
    logger.info(f"Crawl map written to {output_path}")

    return crawl_map


def main() -> None:
    parser = argparse.ArgumentParser(description="Crawl a SUT and produce a crawl map")
    parser.add_argument("--sut", required=True, help="Path to SUT YAML profile")
    parser.add_argument("--depth", type=int, help="Override max crawl depth")
    args = parser.parse_args()
    asyncio.run(crawl(args.sut, args.depth))


if __name__ == "__main__":
    main()
