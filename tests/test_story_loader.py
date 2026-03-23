"""Tests for agents/test_generator/story_loader.py"""

import pytest
from pathlib import Path
from agents.test_generator.story_loader import load_stories, _parse_frontmatter


def test_parse_frontmatter_with_metadata():
    text = "---\ntitle: My Story\npages: [LoginPage]\n---\n\nBody content here."
    meta, body = _parse_frontmatter(text)
    assert meta["title"] == "My Story"
    assert meta["pages"] == ["LoginPage"]
    assert body.strip() == "Body content here."


def test_parse_frontmatter_without_frontmatter():
    text = "Just plain content\nno frontmatter"
    meta, body = _parse_frontmatter(text)
    assert meta == {}
    assert "plain content" in body


def test_load_stories_from_directory(tmp_path):
    story_file = tmp_path / "login.md"
    story_file.write_text(
        "---\ntitle: User Login\npages: [LoginPage, DashboardPage]\n---\n\n"
        "As a user I want to log in."
    )
    stories = load_stories(str(tmp_path))
    assert len(stories) == 1
    assert stories[0].title == "User Login"
    assert stories[0].pages == ["LoginPage", "DashboardPage"]
    assert "log in" in stories[0].content


def test_load_stories_uses_filename_as_title_fallback(tmp_path):
    (tmp_path / "forgot_password.md").write_text("No frontmatter here.")
    stories = load_stories(str(tmp_path))
    assert stories[0].title == "Forgot Password"


def test_load_stories_empty_directory(tmp_path):
    assert load_stories(str(tmp_path)) == []


def test_load_stories_missing_directory():
    assert load_stories("/nonexistent/path") == []
