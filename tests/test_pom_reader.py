"""Tests for agents/test_generator/pom_reader.py"""

import pytest
from pathlib import Path
from agents.test_generator.pom_reader import _parse_pom_file, load_pom_summaries, build_pom_prompt_block

_SAMPLE_POM = """\
package com.yourcompany.pages;

import org.openqa.selenium.WebDriver;
import org.openqa.selenium.WebElement;
import org.openqa.selenium.support.FindBy;
import org.openqa.selenium.support.PageFactory;

public class LoginPage {

    private WebDriver driver;

    @FindBy(css = "[data-testid='username']")
    private WebElement usernameInput;

    @FindBy(css = "input[type='password']")
    private WebElement passwordInput;

    @FindBy(css = "[aria-label='Sign in']")
    private WebElement signInButton;

    public LoginPage(WebDriver driver) {
        this.driver = driver;
        PageFactory.initElements(driver, this);
    }

    public void enterUsername(String value) {
        usernameInput.clear();
        usernameInput.sendKeys(value);
    }

    public void enterPassword(String value) {
        passwordInput.clear();
        passwordInput.sendKeys(value);
    }

    public void clickSignIn() {
        signInButton.click();
    }

    public String getPageTitle() {
        return driver.getTitle();
    }
}
"""


def test_parse_pom_extracts_class_name(tmp_path):
    f = tmp_path / "LoginPage.java"
    f.write_text(_SAMPLE_POM)
    summary = _parse_pom_file(f)
    assert summary is not None
    assert summary.class_name == "LoginPage"


def test_parse_pom_extracts_package(tmp_path):
    f = tmp_path / "LoginPage.java"
    f.write_text(_SAMPLE_POM)
    summary = _parse_pom_file(f)
    assert summary.package == "com.yourcompany.pages"


def test_parse_pom_extracts_methods(tmp_path):
    f = tmp_path / "LoginPage.java"
    f.write_text(_SAMPLE_POM)
    summary = _parse_pom_file(f)
    method_names = [m.name for m in summary.methods]
    assert "enterUsername" in method_names
    assert "enterPassword" in method_names
    assert "clickSignIn" in method_names
    assert "getPageTitle" in method_names


def test_parse_pom_excludes_constructor(tmp_path):
    f = tmp_path / "LoginPage.java"
    f.write_text(_SAMPLE_POM)
    summary = _parse_pom_file(f)
    method_names = [m.name for m in summary.methods]
    assert "LoginPage" not in method_names


def test_load_pom_summaries(tmp_path):
    (tmp_path / "LoginPage.java").write_text(_SAMPLE_POM)
    summaries = load_pom_summaries([str(tmp_path)])
    assert len(summaries) == 1
    assert summaries[0].class_name == "LoginPage"


def test_load_pom_summaries_filter(tmp_path):
    (tmp_path / "LoginPage.java").write_text(_SAMPLE_POM)
    summaries = load_pom_summaries([str(tmp_path)], filter_classes=["OtherPage"])
    assert summaries == []


def test_build_pom_prompt_block(tmp_path):
    (tmp_path / "LoginPage.java").write_text(_SAMPLE_POM)
    summaries = load_pom_summaries([str(tmp_path)])
    block = build_pom_prompt_block(summaries)
    assert "LoginPage" in block
    assert "enterUsername" in block


def test_build_pom_prompt_block_empty():
    block = build_pom_prompt_block([])
    assert "No POM classes" in block
