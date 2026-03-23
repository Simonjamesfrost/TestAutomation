"""
Analyst agent entry point.

Usage:
    python -m agents.analyst --surefire selenium_project/target/surefire-reports
    python -m agents.analyst \\
        --surefire selenium_project/target/surefire-reports \\
        --screenshots selenium_project/target/screenshots \\
        --crawl-map output/crawl_map_veeva_crm.json \\
        --history output/analysis_report_previous.json

Output:
    output/analysis_report.json              — full structured report
    output/test_report_{sut}_{ts}.zip        — self-contained HTML evidence report
    Prints a human-readable summary to stdout
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from utils.logger import configure_logging, get_logger
from .surefire_parser import parse_surefire_dir
from .analyser import analyse
from .report_generator import generate_report

logger = get_logger(__name__)

_REPORT_PATH = "output/analysis_report.json"


def run(
    surefire_dir: str,
    screenshot_dir: str = "selenium_project/target/screenshots",
    crawl_map_path: str | None = None,
    pom_dir: str = "output/page_objects",
    test_dir: str = "output/test_cases",
    history_path: str | None = None,
    sut_name: str = "sut",
) -> dict:
    configure_logging()

    logger.info(f"Parsing Surefire reports from: {surefire_dir}")
    suites = parse_surefire_dir(surefire_dir)

    if not suites:
        logger.warning("No Surefire XML files found. Run 'mvn test' first.")
        return {}

    report = analyse(
        suite_results=suites,
        crawl_map_path=crawl_map_path,
        pom_dir=pom_dir,
        test_dir=test_dir,
        history_path=history_path,
    )

    # Write JSON report
    Path(_REPORT_PATH).parent.mkdir(parents=True, exist_ok=True)
    with open(_REPORT_PATH, "w") as f:
        json.dump(report.to_dict(), f, indent=2)

    # Generate HTML evidence report + zip
    zip_path = generate_report(
        suites=suites,
        screenshot_dir=screenshot_dir,
        output_dir="output/_report_staging",
        sut_name=sut_name,
    )

    # Print summary
    _print_summary(report)
    logger.info(f"JSON report: {_REPORT_PATH}")
    logger.info(f"Evidence zip: {zip_path}  ← open index.html inside")

    return report.to_dict()


def _print_summary(report) -> None:
    print("\n" + "━" * 50)
    print("  TEST RUN SUMMARY")
    print("━" * 50)
    print(f"  Total:    {report.total_tests}")
    print(f"  Passed:   {report.passed}")
    print(f"  Failed:   {report.failed}")
    print(f"  Errors:   {report.errors}")
    print(f"  Skipped:  {report.skipped}")

    if report.failures:
        print(f"\n  FAILURES ({len(report.failures)})")
        for f in report.failures[:5]:
            print(f"    ✗ {f.class_name}.{f.test_name}")
            if f.message:
                print(f"      {f.message[:120]}")
        if len(report.failures) > 5:
            print(f"    ... and {len(report.failures) - 5} more (see report)")

    if report.flaky_tests:
        print(f"\n  FLAKY TESTS ({len(report.flaky_tests)})")
        for t in report.flaky_tests:
            print(f"    ⚠ {t.class_name}.{t.test_name} (score: {t.flakiness_score:.0%})")

    if report.coverage_gaps:
        no_test = [g for g in report.coverage_gaps if not g.has_test]
        no_pom = [g for g in report.coverage_gaps if not g.has_pom]
        print(f"\n  COVERAGE GAPS")
        print(f"    Pages with no test:  {len(no_test)}")
        print(f"    Pages with no POM:   {len(no_pom)}")
        for g in no_pom[:3]:
            print(f"    → {g.route} ({g.page_title})")

    print("━" * 50 + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyse test results and report coverage gaps")
    parser.add_argument("--surefire", required=True, help="Path to surefire-reports directory")
    parser.add_argument("--screenshots", default="selenium_project/target/screenshots",
                        help="Directory containing ScreenshotListener output")
    parser.add_argument("--sut", default="sut", help="SUT name for report filename")
    parser.add_argument("--crawl-map", default=None, help="Crawl map JSON for coverage analysis")
    parser.add_argument("--pom-dir", default="output/page_objects")
    parser.add_argument("--test-dir", default="output/test_cases")
    parser.add_argument("--history", default=None, help="Previous report JSON for flakiness tracking")
    args = parser.parse_args()
    run(args.surefire, args.screenshots, args.crawl_map, args.pom_dir, args.test_dir, args.history, args.sut)


if __name__ == "__main__":
    main()
