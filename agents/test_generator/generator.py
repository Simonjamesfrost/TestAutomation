"""
Test Generator — calls Claude API to produce a TestNG test class per user story.
"""

from __future__ import annotations

import re
from pathlib import Path

import anthropic

from utils.logger import get_logger
from .schema import UserStory, PomSummary, GeneratedTest
from .pom_reader import build_pom_prompt_block

logger = get_logger(__name__)

_PROMPT_TEMPLATE_PATH = Path("prompts/test_generation.txt")
_MODEL = "claude-sonnet-4-6"
_MAX_TOKENS = 4096

_TODO_RE = re.compile(r"//\s*TODO:\s*needs POM", re.IGNORECASE)


def _story_to_class_name(title: str) -> str:
    """'User Login' → 'UserLoginTest'"""
    parts = re.split(r"[^A-Za-z0-9]+", title)
    pascal = "".join(p.capitalize() for p in parts if p)
    return pascal + "Test"


def generate_test(
    story: UserStory,
    pom_summaries: list[PomSummary],
    package: str,
    client: anthropic.Anthropic,
) -> GeneratedTest:
    class_name = _story_to_class_name(story.title)
    pom_block = build_pom_prompt_block(pom_summaries)

    template = _PROMPT_TEMPLATE_PATH.read_text()
    prompt = template.format(
        story_title=story.title,
        story_file=story.file_path,
        story_content=story.content,
        pom_summary=pom_block,
        class_name=class_name,
        package=package,
    )

    logger.info(f"Generating test class: {class_name}")

    message = client.messages.create(
        model=_MODEL,
        max_tokens=_MAX_TOKENS,
        messages=[{"role": "user", "content": prompt}],
    )

    java_code = message.content[0].text.strip()

    # Strip any markdown fences
    if java_code.startswith("```"):
        lines = java_code.splitlines()
        java_code = "\n".join(
            line for line in lines if not line.startswith("```")
        ).strip()

    todo_count = len(_TODO_RE.findall(java_code))
    if todo_count:
        logger.warning(
            f"{class_name}: {todo_count} TODO(s) — POM methods needed before tests can run"
        )

    output_path = f"output/test_cases/{class_name}.java"
    logger.info(f"Generated {class_name}.java ({len(java_code.splitlines())} lines, {todo_count} TODOs)")

    return GeneratedTest(
        story_title=story.title,
        class_name=class_name,
        output_path=output_path,
        java_code=java_code,
        todo_count=todo_count,
    )
