"""
Test Generator agent entry point.

Usage:
    # Generate tests for all stories in specs/
    python -m agents.test_generator --pom-dirs output/page_objects

    # Also search existing selenium_project POMs
    python -m agents.test_generator \\
        --pom-dirs output/page_objects selenium_project/src/test/java \\
        --package com.acme.tests

    # Single story file
    python -m agents.test_generator --story specs/user_login.md --pom-dirs output/page_objects

Output:
    output/test_cases/{ClassName}Test.java  — one per story
    output/test_generation_report.json      — summary with TODO counts

Engineers review output/test_cases/, resolve any TODO comments, then copy
approved files into selenium_project/src/test/java/{package path}/.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import anthropic

from utils.logger import configure_logging, get_logger
from .story_loader import load_stories, UserStory
from .pom_reader import load_pom_summaries
from .generator import generate_test
from .schema import GeneratedTest

logger = get_logger(__name__)

_DEFAULT_PACKAGE = "com.yourcompany.tests"
_OUTPUT_DIR = "output/test_cases"
_REPORT_PATH = "output/test_generation_report.json"


def run(
    pom_dirs: list[str],
    specs_dir: str = "specs",
    story_file: str | None = None,
    package: str = _DEFAULT_PACKAGE,
) -> list[GeneratedTest]:
    configure_logging()

    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise EnvironmentError("ANTHROPIC_API_KEY environment variable is not set.")

    # Load stories
    if story_file:
        from .story_loader import _parse_frontmatter
        raw = Path(story_file).read_text(encoding="utf-8")
        meta, body = _parse_frontmatter(raw)
        stories = [UserStory(
            title=meta.get("title") or Path(story_file).stem.replace("_", " ").title(),
            file_path=story_file,
            content=body.strip(),
            pages=meta.get("pages") or [],
        )]
    else:
        stories = load_stories(specs_dir)

    if not stories:
        logger.warning(f"No story files found in {specs_dir}. Add .md or .txt files.")
        return []

    logger.info(f"Loaded {len(stories)} user story/stories")

    # Load POM summaries
    all_poms = load_pom_summaries(pom_dirs)
    logger.info(f"Loaded {len(all_poms)} POM classes from {pom_dirs}")

    Path(_OUTPUT_DIR).mkdir(parents=True, exist_ok=True)
    client = anthropic.Anthropic()
    results: list[GeneratedTest] = []

    for story in stories:
        # Filter to relevant POMs if the story specifies pages
        relevant_poms = (
            [p for p in all_poms if p.class_name in story.pages]
            if story.pages
            else all_poms
        )
        # Always fall back to all POMs if the filter yields nothing
        if not relevant_poms:
            relevant_poms = all_poms

        try:
            result = generate_test(story, relevant_poms, package, client)
        except Exception as e:
            logger.error(f"Failed to generate test for '{story.title}': {e}")
            continue

        Path(result.output_path).write_text(result.java_code)
        logger.info(f"Written: {result.output_path}")
        results.append(result)

    # Write report
    report = {
        "summary": {
            "stories_processed": len(results),
            "total_todos": sum(r.todo_count for r in results),
            "ready_to_run": sum(1 for r in results if r.todo_count == 0),
        },
        "tests": [
            {
                "story": r.story_title,
                "class": r.class_name,
                "output": r.output_path,
                "todo_count": r.todo_count,
                "status": "READY" if r.todo_count == 0 else "NEEDS_POMS",
            }
            for r in results
        ],
    }
    Path(_REPORT_PATH).parent.mkdir(parents=True, exist_ok=True)
    with open(_REPORT_PATH, "w") as f:
        json.dump(report, f, indent=2)

    ready = report["summary"]["ready_to_run"]
    total = report["summary"]["stories_processed"]
    logger.info(
        f"Done — {total} test classes generated, {ready} ready to run. "
        f"Review output/test_cases/ then copy to selenium_project."
    )
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate TestNG test classes from user stories")
    parser.add_argument(
        "--pom-dirs", nargs="+", required=True,
        help="One or more directories containing generated POM .java files"
    )
    parser.add_argument(
        "--specs", default="specs",
        help="Directory containing user story .md/.txt files (default: specs/)"
    )
    parser.add_argument(
        "--story", default=None,
        help="Path to a single story file (overrides --specs)"
    )
    parser.add_argument(
        "--package", default=_DEFAULT_PACKAGE,
        help="Java package for generated test classes"
    )
    args = parser.parse_args()
    run(args.pom_dirs, args.specs, args.story, args.package)


if __name__ == "__main__":
    main()
