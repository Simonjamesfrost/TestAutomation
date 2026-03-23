"""
Element extractor — finds interactive elements on a page and assigns the
most stable locator available.

Locator priority (highest → lowest stability):
  1. data-testid
  2. data-qa / data-cy / data-automation-id
  3. aria-label
  4. role + accessible name
  5. Non-UUID id attribute
  6. CSS fallback (tag + class)

Works with standard DOM and Playwright's built-in shadow DOM piercing.
"""

from __future__ import annotations

import re

from playwright.async_api import Page, Locator

from utils.logger import get_logger
from .schema import ElementType, LocatorStrategy, PageElement

logger = get_logger(__name__)

# IDs that look auto-generated (UUIDs, numeric, Angular-style) — skip these
_UNSTABLE_ID_RE = re.compile(
    r"^[0-9]+$|"                          # pure numeric
    r"[0-9a-f]{8}-[0-9a-f]{4}-"          # UUID
    r"|ng-|ember|react-|__",              # framework-generated prefixes
    re.IGNORECASE,
)

_INTERACTIVE_SELECTOR = (
    "input:not([type='hidden']), "
    "button, "
    "a[href], "
    "select, "
    "textarea, "
    "[role='button'], "
    "[role='link'], "
    "[role='menuitem'], "
    "[role='tab'], "
    "[role='checkbox'], "
    "[role='radio']"
)


def _element_type(tag: str, input_type: str | None) -> ElementType:
    tag = tag.lower()
    if tag == "a":
        return ElementType.LINK
    if tag == "button" or input_type in ("button", "submit", "reset"):
        return ElementType.BUTTON
    if tag == "select":
        return ElementType.SELECT
    if tag == "textarea":
        return ElementType.TEXTAREA
    if input_type == "checkbox":
        return ElementType.CHECKBOX
    if input_type == "radio":
        return ElementType.RADIO
    if tag == "input":
        return ElementType.INPUT
    return ElementType.OTHER


async def _best_locator(
    handle,
) -> tuple[str, LocatorStrategy]:
    """
    Interrogate a JS element handle and return (locator_string, strategy).
    """
    attrs = await handle.evaluate(
        """el => ({
            tag: el.tagName.toLowerCase(),
            id: el.id || '',
            testid: el.getAttribute('data-testid') || '',
            qa: el.getAttribute('data-qa') || el.getAttribute('data-cy') || el.getAttribute('data-automation-id') || '',
            ariaLabel: el.getAttribute('aria-label') || el.getAttribute('aria-labelledby') || '',
            role: el.getAttribute('role') || '',
            name: el.name || '',
            className: el.className || '',
            type: el.type || '',
            text: (el.textContent || '').trim().slice(0, 60),
        })"""
    )

    tag = attrs["tag"]

    if attrs["testid"]:
        return f"[data-testid='{attrs['testid']}']", LocatorStrategy.DATA_TESTID

    if attrs["qa"]:
        return f"[data-qa='{attrs['qa']}']", LocatorStrategy.DATA_QA

    if attrs["ariaLabel"]:
        return f"[aria-label='{attrs['ariaLabel']}']", LocatorStrategy.ARIA_LABEL

    if attrs["role"] and attrs["text"]:
        return f"[role='{attrs['role']}']:has-text('{attrs['text']}')", LocatorStrategy.ROLE_TEXT

    if attrs["id"] and not _UNSTABLE_ID_RE.search(attrs["id"]):
        return f"#{attrs['id']}", LocatorStrategy.STABLE_ID

    # CSS fallback — tag + first non-empty class
    classes = [c for c in attrs["className"].split() if c]
    css = tag + (f".{classes[0]}" if classes else "")
    return css, LocatorStrategy.CSS


async def extract_elements(page: Page) -> list[PageElement]:
    """
    Extract all interactive elements from the current page (including shadow DOM).
    """
    elements: list[PageElement] = []
    seen_locators: set[str] = set()

    handles = await page.query_selector_all(_INTERACTIVE_SELECTOR)
    logger.info(f"Found {len(handles)} interactive elements")

    for handle in handles:
        try:
            attrs = await handle.evaluate(
                """el => ({
                    tag: el.tagName.toLowerCase(),
                    type: el.type || '',
                    required: el.required || false,
                    label: el.getAttribute('aria-label') || el.getAttribute('placeholder') || el.title || '',
                })"""
            )
            locator, strategy = await _best_locator(handle)

            if locator in seen_locators:
                continue
            seen_locators.add(locator)

            elements.append(
                PageElement(
                    element_type=_element_type(attrs["tag"], attrs["type"] or None),
                    locator=locator,
                    locator_strategy=strategy,
                    label=attrs["label"] or None,
                    tag=attrs["tag"],
                    input_type=attrs["type"] or None,
                    is_required=attrs["required"],
                )
            )
        except Exception as e:
            logger.debug(f"Skipping element — extraction error: {e}")
            continue

    return elements
