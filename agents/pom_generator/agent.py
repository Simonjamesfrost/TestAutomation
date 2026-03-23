"""
POM Generator agent entry point.

Usage:
    python -m agents.pom_generator --crawl output/crawl_map_veeva_crm.json
    python -m agents.pom_generator --crawl output/crawl_map_snowflake.json --package com.acme.pages

Output:
    output/page_objects/{ClassName}.java   — one file per page
    output/pom_diff_manifest.json          — NEW / MODIFIED / UNCHANGED per class

Engineers review output/page_objects/ and copy approved files into
selenium_project/src/test/java/{package path}/ before committing.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import anthropic

from utils.logger import configure_logging, get_logger
from agents.crawler.schema import CrawlMap
from .generator import generate_pom
from .diff import diff_against_existing, write_manifest
from .naming import java_filename

logger = get_logger(__name__)

_DEFAULT_PACKAGE = "com.yourcompany.pages"
_DEFAULT_SELENIUM_SRC = "selenium_project/src/test/java"
_OUTPUT_DIR = "output/page_objects"
_MANIFEST_PATH = "output/pom_diff_manifest.json"

# Pages that are rarely worth generating POMs for — skip unless forced
_SKIP_TITLES = {"404", "403", "500", "error", "not found", "access denied"}


def _should_skip(title: str) -> bool:
    return title.lower().strip() in _SKIP_TITLES


def run(
    crawl_map_path: str,
    package: str = _DEFAULT_PACKAGE,
    selenium_src_root: str = _DEFAULT_SELENIUM_SRC,
    skip_unchanged: bool = True,
) -> None:
    configure_logging()

    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise EnvironmentError("ANTHROPIC_API_KEY environment variable is not set.")

    # Load crawl map
    with open(crawl_map_path) as f:
        crawl_data = json.load(f)
    crawl_map = CrawlMap.model_validate(crawl_data)

    logger.info(
        f"Loaded crawl map: {crawl_map.sut_name} — "
        f"{crawl_map.page_count()} pages"
    )

    Path(_OUTPUT_DIR).mkdir(parents=True, exist_ok=True)
    client = anthropic.Anthropic()
    diff_results = []

    for page in crawl_map.pages:
        if _should_skip(page.title):
            logger.info(f"Skipping error page: {page.route} ({page.title})")
            continue

        if not page.elements:
            logger.info(f"Skipping page with no elements: {page.route}")
            continue

        try:
            class_name, java_code = generate_pom(page, package, client)
        except Exception as e:
            logger.error(f"Failed to generate POM for {page.route}: {e}")
            continue

        output_path = f"{_OUTPUT_DIR}/{java_filename(class_name)}"
        result = diff_against_existing(
            class_name=class_name,
            generated_code=java_code,
            output_path=output_path,
            selenium_src_root=selenium_src_root,
        )
        diff_results.append(result)

        # Always write to output/ — engineers decide what to copy across
        if not (skip_unchanged and result.status.value == "UNCHANGED"):
            Path(output_path).write_text(java_code)
            logger.info(f"Written: {output_path}")

    write_manifest(diff_results, _MANIFEST_PATH)

    new_count = sum(1 for r in diff_results if r.status.value == "NEW")
    modified_count = sum(1 for r in diff_results if r.status.value == "MODIFIED")
    logger.info(
        f"Done — {new_count} new, {modified_count} modified. "
        f"Review output/page_objects/ then copy to {selenium_src_root}."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Java POM classes from a crawl map")
    parser.add_argument(
        "--crawl", required=True, help="Path to crawl_map JSON (e.g. output/crawl_map_veeva_crm.json)"
    )
    parser.add_argument(
        "--package", default=_DEFAULT_PACKAGE, help="Java package for generated classes"
    )
    parser.add_argument(
        "--selenium-src", default=_DEFAULT_SELENIUM_SRC,
        help="Root of selenium_project Java source (for diff comparison)"
    )
    args = parser.parse_args()
    run(args.crawl, args.package, args.selenium_src)


if __name__ == "__main__":
    main()
