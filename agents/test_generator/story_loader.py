"""
Loads user stories from the specs/ directory.

Supported file format (.md or .txt):

    ---
    title: User Login
    pages: [LoginPage, DashboardPage]
    ---

    ## User Story
    As a café staff member I want to log in...

    ## Acceptance Criteria
    - Given I am on the login page
    - When I enter valid credentials
    - Then I should see the dashboard

Frontmatter (YAML between --- delimiters) is optional.
If no title is in frontmatter, the filename stem is used.
"""

from __future__ import annotations

import re
from pathlib import Path

from .schema import UserStory


_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


def _parse_frontmatter(text: str) -> tuple[dict, str]:
    """Returns (metadata_dict, body_without_frontmatter)."""
    match = _FRONTMATTER_RE.match(text)
    if not match:
        return {}, text

    try:
        import yaml
        meta = yaml.safe_load(match.group(1)) or {}
    except Exception:
        meta = {}

    body = text[match.end():]
    return meta, body


def load_stories(specs_dir: str = "specs") -> list[UserStory]:
    """Load all .md and .txt files from specs_dir as UserStory objects."""
    stories = []
    spec_path = Path(specs_dir)

    if not spec_path.exists():
        return stories

    for file in sorted(spec_path.glob("**/*.md")) + sorted(spec_path.glob("**/*.txt")):
        raw = file.read_text(encoding="utf-8")
        meta, body = _parse_frontmatter(raw)

        title = meta.get("title") or file.stem.replace("_", " ").replace("-", " ").title()
        pages = meta.get("pages") or []

        stories.append(
            UserStory(
                title=title,
                file_path=str(file),
                content=body.strip(),
                pages=pages if isinstance(pages, list) else [pages],
            )
        )

    return stories
