"""
Pydantic models for the crawler output (crawl_map.json).
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class LocatorStrategy(str, Enum):
    DATA_TESTID = "data-testid"
    DATA_QA = "data-qa"
    DATA_AUTOMATION = "data-automation-id"
    ARIA_LABEL = "aria-label"
    ROLE_TEXT = "role+text"
    STABLE_ID = "id"
    CSS = "css"
    XPATH = "xpath"


class ElementType(str, Enum):
    INPUT = "input"
    BUTTON = "button"
    LINK = "link"
    SELECT = "select"
    CHECKBOX = "checkbox"
    RADIO = "radio"
    TEXTAREA = "textarea"
    TABLE = "table"
    FORM = "form"
    OTHER = "other"


class PageElement(BaseModel):
    element_type: ElementType
    locator: str
    locator_strategy: LocatorStrategy
    label: Optional[str] = None
    tag: str
    input_type: Optional[str] = None   # text, email, password, date, etc.
    is_required: bool = False
    in_shadow_dom: bool = False
    notes: Optional[str] = None


class CrawledPage(BaseModel):
    route: str
    url: str
    title: str
    elements: list[PageElement] = Field(default_factory=list)
    screenshot_path: Optional[str] = None
    crawled_at: datetime = Field(default_factory=datetime.utcnow)


class CrawlMap(BaseModel):
    sut_name: str
    base_url: str
    crawled_at: datetime = Field(default_factory=datetime.utcnow)
    pages: list[CrawledPage] = Field(default_factory=list)

    def page_count(self) -> int:
        return len(self.pages)

    def element_count(self) -> int:
        return sum(len(p.elements) for p in self.pages)
