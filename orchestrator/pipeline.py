"""
LangGraph pipeline — wires all agents into a supervised automation workflow.

Flow:
  crawl → generate_poms → await_pom_review ──[approved]──→ generate_tests
                                            └─[rejected]──→ done

  generate_tests → await_test_review ──[approved]──→ done
                                     └─[rejected]──→ done

Usage:
    python -m orchestrator.pipeline --sut config/suts/veeva_crm.yaml
    python -m orchestrator.pipeline --sut config/suts/snowflake.yaml --skip-crawl
"""

from __future__ import annotations

import argparse

from langgraph.graph import StateGraph, END

from utils.logger import configure_logging, get_logger
from .state import PipelineState
from .nodes import (
    crawl_node,
    generate_poms_node,
    await_pom_review_node,
    generate_tests_node,
    await_test_review_node,
    done_node,
)

logger = get_logger(__name__)

_DEFAULT_PACKAGE_PAGES = "com.yourcompany.pages"
_DEFAULT_PACKAGE_TESTS = "com.yourcompany.tests"


# ---------------------------------------------------------------------------
# Edge conditions
# ---------------------------------------------------------------------------

def _after_pom_review(state: PipelineState) -> str:
    return "generate_tests" if state.get("poms_approved") else "done"


def _after_test_review(state: PipelineState) -> str:
    return "done"


def _after_crawl(state: PipelineState) -> str:
    return "done" if state["current_step"] == "crawl_failed" else "generate_poms"


def _after_pom_gen(state: PipelineState) -> str:
    return "done" if state["current_step"] == "pom_gen_failed" else "await_pom_review"


def _after_test_gen(state: PipelineState) -> str:
    return "done" if state["current_step"] == "test_gen_failed" else "await_test_review"


# ---------------------------------------------------------------------------
# Graph construction
# ---------------------------------------------------------------------------

def build_graph(skip_crawl: bool = False) -> StateGraph:
    graph = StateGraph(PipelineState)

    if not skip_crawl:
        graph.add_node("crawl", crawl_node)
    graph.add_node("generate_poms", generate_poms_node)
    graph.add_node("await_pom_review", await_pom_review_node)
    graph.add_node("generate_tests", generate_tests_node)
    graph.add_node("await_test_review", await_test_review_node)
    graph.add_node("done", done_node)

    if not skip_crawl:
        graph.set_entry_point("crawl")
        graph.add_conditional_edges("crawl", _after_crawl)
    else:
        graph.set_entry_point("generate_poms")

    graph.add_conditional_edges("generate_poms", _after_pom_gen)
    graph.add_conditional_edges("await_pom_review", _after_pom_review)
    graph.add_conditional_edges("generate_tests", _after_test_gen)
    graph.add_conditional_edges("await_test_review", _after_test_review)
    graph.add_edge("done", END)

    return graph


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def run(
    sut_profile: str,
    specs_dir: str = "specs",
    package_pages: str = _DEFAULT_PACKAGE_PAGES,
    package_tests: str = _DEFAULT_PACKAGE_TESTS,
    skip_crawl: bool = False,
    crawl_map_path: str | None = None,
) -> PipelineState:
    configure_logging()

    initial_state: PipelineState = {
        "sut_profile": sut_profile,
        "specs_dir": specs_dir,
        "package_pages": package_pages,
        "package_tests": package_tests,
        "pom_dirs": [
            "output/page_objects",
            "selenium_project/src/test/java",
        ],
        "crawl_map_path": crawl_map_path,
        "pom_output_dir": "output/page_objects",
        "test_output_dir": "output/test_cases",
        "poms_approved": False,
        "tests_approved": False,
        "current_step": "start",
        "errors": [],
        "completed_steps": [],
    }

    graph = build_graph(skip_crawl=skip_crawl)
    app = graph.compile()

    logger.info(f"Starting pipeline for: {sut_profile}")
    final_state = app.invoke(initial_state)
    return final_state


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the agentic test automation pipeline")
    parser.add_argument("--sut", required=True, help="Path to SUT YAML profile")
    parser.add_argument("--specs", default="specs", help="Path to user stories directory")
    parser.add_argument("--package-pages", default=_DEFAULT_PACKAGE_PAGES)
    parser.add_argument("--package-tests", default=_DEFAULT_PACKAGE_TESTS)
    parser.add_argument(
        "--skip-crawl", action="store_true",
        help="Skip crawling — use an existing crawl map (requires --crawl-map)"
    )
    parser.add_argument(
        "--crawl-map", default=None,
        help="Path to existing crawl map JSON (used with --skip-crawl)"
    )
    args = parser.parse_args()
    run(
        sut_profile=args.sut,
        specs_dir=args.specs,
        package_pages=args.package_pages,
        package_tests=args.package_tests,
        skip_crawl=args.skip_crawl,
        crawl_map_path=args.crawl_map,
    )


if __name__ == "__main__":
    main()
