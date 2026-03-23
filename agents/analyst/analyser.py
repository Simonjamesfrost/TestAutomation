"""
Analyses parsed test results to identify:
  - Failures and errors with their messages
  - Flaky tests (appear in multiple runs with inconsistent results)
  - Slowest tests (candidates for parallelisation or optimisation)
  - Coverage gaps (routes in the crawl map with no corresponding test class)
"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field, asdict
from pathlib import Path

from .surefire_parser import SuiteResult, TestStatus


@dataclass
class FailureSummary:
    class_name: str
    test_name: str
    status: str
    message: str | None


@dataclass
class FlakyTest:
    class_name: str
    test_name: str
    pass_count: int
    fail_count: int
    flakiness_score: float   # fail_count / total_runs


@dataclass
class CoverageGap:
    route: str
    page_title: str
    has_pom: bool
    has_test: bool


@dataclass
class AnalysisReport:
    total_tests: int
    passed: int
    failed: int
    errors: int
    skipped: int
    failures: list[FailureSummary] = field(default_factory=list)
    flaky_tests: list[FlakyTest] = field(default_factory=list)
    slowest_tests: list[dict] = field(default_factory=list)
    coverage_gaps: list[CoverageGap] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def analyse(
    suite_results: list[SuiteResult],
    crawl_map_path: str | None = None,
    pom_dir: str | None = None,
    test_dir: str | None = None,
    history_path: str | None = None,
) -> AnalysisReport:
    """
    Produce a full analysis report.

    Args:
        suite_results:   Parsed Surefire results for this run.
        crawl_map_path:  Path to crawl_map JSON (for coverage gap analysis).
        pom_dir:         Directory of generated POMs (for coverage gap analysis).
        test_dir:        Directory of generated test classes (for coverage gap analysis).
        history_path:    Path to a prior report JSON (for flakiness detection).
    """
    all_tests = [t for s in suite_results for t in s.tests]

    report = AnalysisReport(
        total_tests=sum(s.total for s in suite_results),
        passed=sum(s.passed for s in suite_results),
        failed=sum(s.failures for s in suite_results),
        errors=sum(s.errors for s in suite_results),
        skipped=sum(s.skipped for s in suite_results),
    )

    # Failures and errors
    report.failures = [
        FailureSummary(
            class_name=t.class_name,
            test_name=t.test_name,
            status=t.status.value,
            message=t.failure_message,
        )
        for t in all_tests
        if t.status in (TestStatus.FAILED, TestStatus.ERROR)
    ]

    # Slowest 10 tests
    sorted_by_duration = sorted(all_tests, key=lambda t: t.duration_s, reverse=True)
    report.slowest_tests = [
        {
            "class": t.class_name,
            "test": t.test_name,
            "duration_s": round(t.duration_s, 2),
        }
        for t in sorted_by_duration[:10]
    ]

    # Flakiness — compare against previous run if available
    if history_path and Path(history_path).exists():
        report.flaky_tests = _detect_flakiness(all_tests, history_path)

    # Coverage gaps
    if crawl_map_path and Path(crawl_map_path).exists():
        report.coverage_gaps = _coverage_gaps(
            crawl_map_path,
            pom_dir or "output/page_objects",
            test_dir or "output/test_cases",
        )

    return report


def _detect_flakiness(
    current_tests: list,
    history_path: str,
) -> list[FlakyTest]:
    with open(history_path) as f:
        history = json.load(f)

    # Build lookup: (class, test) → previous status
    prev_statuses: dict[tuple, str] = {
        (f["class_name"], f["test_name"]): f["status"]
        for f in history.get("failures", [])
    }

    flaky = []
    for t in current_tests:
        key = (t.class_name, t.test_name)
        prev = prev_statuses.get(key)
        if prev and prev != t.status.value:
            # Status changed between runs → flaky
            flaky.append(FlakyTest(
                class_name=t.class_name,
                test_name=t.test_name,
                pass_count=1 if t.status == TestStatus.PASSED else 0,
                fail_count=1 if t.status != TestStatus.PASSED else 0,
                flakiness_score=0.5,
            ))
    return flaky


def _coverage_gaps(
    crawl_map_path: str,
    pom_dir: str,
    test_dir: str,
) -> list[CoverageGap]:
    with open(crawl_map_path) as f:
        crawl_data = json.load(f)

    existing_poms = {p.stem for p in Path(pom_dir).rglob("*.java")}
    existing_tests = {p.stem for p in Path(test_dir).rglob("*.java")}

    gaps = []
    for page in crawl_data.get("pages", []):
        route = page.get("route", "/")
        title = page.get("title", "")

        # Derive expected class name (same logic as naming.py)
        from agents.pom_generator.naming import route_to_class_name
        pom_name = route_to_class_name(route, title)
        test_name = pom_name.replace("Page", "Test")

        has_pom = pom_name in existing_poms
        has_test = test_name in existing_tests

        if not has_pom or not has_test:
            gaps.append(CoverageGap(
                route=route,
                page_title=title,
                has_pom=has_pom,
                has_test=has_test,
            ))

    return gaps
