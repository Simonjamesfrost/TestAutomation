"""Tests for agents/analyst/surefire_parser.py"""

import pytest
from pathlib import Path
from agents.analyst.surefire_parser import parse_surefire_dir, TestStatus as ResultStatus

_PASSING_XML = """\
<?xml version="1.0" encoding="UTF-8"?>
<testsuite name="com.yourcompany.tests.LoginTest" tests="2" failures="0" errors="0" skipped="0" time="3.5">
  <testcase name="testLoginSuccess" classname="com.yourcompany.tests.LoginTest" time="2.1"/>
  <testcase name="testLoginPageLoads" classname="com.yourcompany.tests.LoginTest" time="1.4"/>
</testsuite>
"""

_FAILING_XML = """\
<?xml version="1.0" encoding="UTF-8"?>
<testsuite name="com.yourcompany.tests.DashboardTest" tests="2" failures="1" errors="0" skipped="0" time="5.0">
  <testcase name="testDashboardLoads" classname="com.yourcompany.tests.DashboardTest" time="2.0"/>
  <testcase name="testDashboardTitle" classname="com.yourcompany.tests.DashboardTest" time="3.0">
    <failure message="Expected title to contain Dashboard">AssertionError: ...</failure>
  </testcase>
</testsuite>
"""


def test_parse_passing_suite(tmp_path):
    (tmp_path / "TEST-LoginTest.xml").write_text(_PASSING_XML)
    suites = parse_surefire_dir(str(tmp_path))
    assert len(suites) == 1
    assert suites[0].total == 2
    assert suites[0].failures == 0
    assert suites[0].passed == 2
    assert all(t.status == ResultStatus.PASSED for t in suites[0].tests)


def test_parse_failing_suite(tmp_path):
    (tmp_path / "TEST-DashboardTest.xml").write_text(_FAILING_XML)
    suites = parse_surefire_dir(str(tmp_path))
    assert suites[0].failures == 1
    failed = [t for t in suites[0].tests if t.status == ResultStatus.FAILED]
    assert len(failed) == 1
    assert failed[0].test_name == "testDashboardTitle"
    assert "Dashboard" in failed[0].failure_message


def test_parse_multiple_suites(tmp_path):
    (tmp_path / "TEST-LoginTest.xml").write_text(_PASSING_XML)
    (tmp_path / "TEST-DashboardTest.xml").write_text(_FAILING_XML)
    suites = parse_surefire_dir(str(tmp_path))
    assert len(suites) == 2


def test_empty_directory(tmp_path):
    assert parse_surefire_dir(str(tmp_path)) == []


def test_ignores_non_xml_files(tmp_path):
    (tmp_path / "notes.txt").write_text("not xml")
    assert parse_surefire_dir(str(tmp_path)) == []
