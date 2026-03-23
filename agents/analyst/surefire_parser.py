"""
Parses Maven Surefire XML reports (target/surefire-reports/*.xml).

Surefire format:
  <testsuite name="..." tests="N" failures="N" errors="N" skipped="N" time="N">
    <testcase name="..." classname="..." time="N">
      <failure message="...">stack trace</failure>   <!-- optional -->
      <skipped/>                                      <!-- optional -->
    </testcase>
  </testsuite>
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class TestStatus(str, Enum):
    PASSED = "PASSED"
    FAILED = "FAILED"
    ERROR = "ERROR"
    SKIPPED = "SKIPPED"


@dataclass
class TestResult:
    class_name: str
    test_name: str
    status: TestStatus
    duration_s: float
    failure_message: str | None = None
    failure_detail: str | None = None


@dataclass
class SuiteResult:
    name: str
    total: int
    failures: int
    errors: int
    skipped: int
    duration_s: float
    tests: list[TestResult] = field(default_factory=list)

    @property
    def passed(self) -> int:
        return self.total - self.failures - self.errors - self.skipped


def parse_surefire_dir(surefire_dir: str) -> list[SuiteResult]:
    """Parse all XML files in a Surefire reports directory."""
    suites = []
    for xml_file in Path(surefire_dir).glob("TEST-*.xml"):
        suite = _parse_file(xml_file)
        if suite:
            suites.append(suite)
    return suites


def _parse_file(path: Path) -> SuiteResult | None:
    try:
        tree = ET.parse(path)
    except ET.ParseError:
        return None

    root = tree.getroot()
    suite = SuiteResult(
        name=root.get("name", path.stem),
        total=int(root.get("tests", 0)),
        failures=int(root.get("failures", 0)),
        errors=int(root.get("errors", 0)),
        skipped=int(root.get("skipped", 0)),
        duration_s=float(root.get("time", 0)),
    )

    for tc in root.findall("testcase"):
        failure = tc.find("failure")
        error = tc.find("error")
        skipped = tc.find("skipped")

        if failure is not None:
            status = TestStatus.FAILED
            msg = failure.get("message", "")
            detail = failure.text or ""
        elif error is not None:
            status = TestStatus.ERROR
            msg = error.get("message", "")
            detail = error.text or ""
        elif skipped is not None:
            status = TestStatus.SKIPPED
            msg = None
            detail = None
        else:
            status = TestStatus.PASSED
            msg = None
            detail = None

        suite.tests.append(TestResult(
            class_name=tc.get("classname", suite.name),
            test_name=tc.get("name", "unknown"),
            status=status,
            duration_s=float(tc.get("time", 0)),
            failure_message=msg,
            failure_detail=detail,
        ))

    return suite
