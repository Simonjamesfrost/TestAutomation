"""
POM Generator — calls Claude API to generate Java Page Object Model classes.

Each call is one page → one Java class. Reads the prompt template from
prompts/pom_generation.txt so prompt changes don't require code changes.
"""

from __future__ import annotations

import json
from pathlib import Path

import anthropic

from utils.logger import get_logger
from agents.crawler.schema import CrawledPage
from .naming import route_to_class_name, label_to_field_name, java_filename

logger = get_logger(__name__)

_PROMPT_TEMPLATE_PATH = Path("prompts/pom_generation.txt")
_MODEL = "claude-sonnet-4-6"
_MAX_TOKENS = 4096


def _load_prompt_template() -> str:
    return _PROMPT_TEMPLATE_PATH.read_text()


def _build_elements_json(page: CrawledPage) -> str:
    """Serialise elements to a compact JSON list for the prompt."""
    elements = []
    for el in page.elements:
        name = label_to_field_name(el.label or el.locator)
        elements.append({
            "suggestedFieldName": name,
            "type": el.element_type.value,
            "locator": el.locator,
            "locatorStrategy": el.locator_strategy.value,
            "label": el.label,
            "inputType": el.input_type,
            "required": el.is_required,
        })
    return json.dumps(elements, indent=2)


def generate_pom(
    page: CrawledPage,
    package: str,
    client: anthropic.Anthropic,
) -> tuple[str, str]:
    """
    Generate a Java POM class for a single page.

    Returns:
        (class_name, java_source_code)
    """
    class_name = route_to_class_name(page.route, page.title)
    elements_json = _build_elements_json(page)

    template = _load_prompt_template()
    prompt = template.format(
        route=page.route,
        page_title=page.title,
        class_name=class_name,
        package=package,
        elements_json=elements_json,
    )

    logger.info(f"Generating POM for {class_name} ({len(page.elements)} elements)")

    message = client.messages.create(
        model=_MODEL,
        max_tokens=_MAX_TOKENS,
        messages=[{"role": "user", "content": prompt}],
    )

    java_code = message.content[0].text.strip()

    # Safety: strip any markdown fences the model might add despite instructions
    if java_code.startswith("```"):
        lines = java_code.splitlines()
        java_code = "\n".join(
            line for line in lines if not line.startswith("```")
        ).strip()

    logger.info(f"Generated {class_name}.java ({len(java_code.splitlines())} lines)")
    return class_name, java_code
