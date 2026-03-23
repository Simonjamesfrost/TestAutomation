"""
LangGraph node functions — one per pipeline step.

Each node receives the full PipelineState, does its work, and returns
a partial state dict with only the keys it modified.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

from utils.logger import get_logger
from .state import PipelineState

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Node: Crawl
# ---------------------------------------------------------------------------

def crawl_node(state: PipelineState) -> dict:
    """Run the crawler agent against the configured SUT."""
    logger.info(f"[crawl] Starting crawl: {state['sut_profile']}")

    try:
        from agents.crawler.agent import crawl
        import yaml

        profile = yaml.safe_load(Path(state["sut_profile"]).read_text())
        sut_name = profile["name"]

        crawl_map = asyncio.run(crawl(state["sut_profile"]))
        crawl_map_path = f"output/crawl_map_{sut_name}.json"

        logger.info(f"[crawl] Complete — {crawl_map.page_count()} pages mapped")
        return {
            "crawl_map_path": crawl_map_path,
            "current_step": "crawl_complete",
            "completed_steps": state["completed_steps"] + ["crawl"],
        }

    except Exception as e:
        logger.error(f"[crawl] Failed: {e}")
        return {
            "current_step": "crawl_failed",
            "errors": state["errors"] + [f"crawl: {e}"],
        }


# ---------------------------------------------------------------------------
# Node: Generate POMs
# ---------------------------------------------------------------------------

def generate_poms_node(state: PipelineState) -> dict:
    """Run the POM generator against the crawl map."""
    logger.info("[pom_gen] Generating POM classes")

    if not state.get("crawl_map_path"):
        return {
            "current_step": "pom_gen_failed",
            "errors": state["errors"] + ["pom_gen: no crawl map available"],
        }

    try:
        from agents.pom_generator.agent import run as run_pom_gen

        run_pom_gen(
            crawl_map_path=state["crawl_map_path"],
            package=state["package_pages"],
            selenium_src_root="selenium_project/src/test/java",
        )
        logger.info(f"[pom_gen] POMs written to {state['pom_output_dir']}")
        return {
            "current_step": "pom_gen_complete",
            "completed_steps": state["completed_steps"] + ["pom_gen"],
        }

    except Exception as e:
        logger.error(f"[pom_gen] Failed: {e}")
        return {
            "current_step": "pom_gen_failed",
            "errors": state["errors"] + [f"pom_gen: {e}"],
        }


# ---------------------------------------------------------------------------
# Node: Human review gate — POMs
# ---------------------------------------------------------------------------

def await_pom_review_node(state: PipelineState) -> dict:
    """
    Pause point for engineer review of generated POMs.

    In CLI mode this prints instructions and waits for keyboard input.
    In the LangGraph interrupt-based flow the orchestrator will pause here
    and resume once poms_approved is set to True externally.
    """
    logger.info(
        "\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "  REVIEW REQUIRED — Page Object Models\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "  Generated files:  output/page_objects/\n"
        "  Diff manifest:    output/pom_diff_manifest.json\n"
        "\n"
        "  Review the generated POMs, resolve any '// TODO: verify'\n"
        "  comments, then copy approved files to:\n"
        "  selenium_project/src/test/java/com/yourcompany/pages/\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
    )

    answer = input("Approve POMs and continue? [y/N]: ").strip().lower()
    approved = answer == "y"

    return {
        "poms_approved": approved,
        "current_step": "pom_review_approved" if approved else "pom_review_rejected",
    }


# ---------------------------------------------------------------------------
# Node: Generate tests
# ---------------------------------------------------------------------------

def generate_tests_node(state: PipelineState) -> dict:
    """Run the test generator using approved POMs and user stories."""
    logger.info("[test_gen] Generating test classes")

    try:
        from agents.test_generator.agent import run as run_test_gen

        run_test_gen(
            pom_dirs=state["pom_dirs"],
            specs_dir=state["specs_dir"],
            package=state["package_tests"],
        )
        logger.info(f"[test_gen] Tests written to {state['test_output_dir']}")
        return {
            "current_step": "test_gen_complete",
            "completed_steps": state["completed_steps"] + ["test_gen"],
        }

    except Exception as e:
        logger.error(f"[test_gen] Failed: {e}")
        return {
            "current_step": "test_gen_failed",
            "errors": state["errors"] + [f"test_gen: {e}"],
        }


# ---------------------------------------------------------------------------
# Node: Human review gate — tests
# ---------------------------------------------------------------------------

def await_test_review_node(state: PipelineState) -> dict:
    """Pause for engineer review of generated test classes."""
    logger.info(
        "\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "  REVIEW REQUIRED — Test Classes\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "  Generated files:  output/test_cases/\n"
        "  Report:           output/test_generation_report.json\n"
        "\n"
        "  Check NEEDS_POMS entries in the report — those test\n"
        "  classes have TODO comments and cannot run yet.\n"
        "  Resolve TODOs, then copy approved files to:\n"
        "  selenium_project/src/test/java/com/yourcompany/tests/\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
    )

    answer = input("Approve tests and continue? [y/N]: ").strip().lower()
    approved = answer == "y"

    return {
        "tests_approved": approved,
        "current_step": "test_review_approved" if approved else "test_review_rejected",
    }


# ---------------------------------------------------------------------------
# Node: Done
# ---------------------------------------------------------------------------

def done_node(state: PipelineState) -> dict:
    steps = ", ".join(state["completed_steps"])
    errors = state["errors"]

    logger.info(
        f"\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"  Pipeline complete\n"
        f"  Steps: {steps}\n"
        f"  Errors: {len(errors)}\n"
        + (f"  {'  '.join(errors)}\n" if errors else "")
        + f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
    )
    return {"current_step": "done"}
