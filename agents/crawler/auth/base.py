"""Abstract base for all authentication handlers."""

from __future__ import annotations

from abc import ABC, abstractmethod

from playwright.async_api import Page

from utils.masker import SensitiveMasker


class AuthHandler(ABC):
    def __init__(self, masker: SensitiveMasker) -> None:
        self.masker = masker

    @abstractmethod
    async def authenticate(self, page: Page) -> None:
        """
        Perform authentication starting from whatever page Playwright has
        landed on after navigating to the base URL.
        Raises AuthenticationError on failure.
        """
        ...

    async def take_masked_screenshot(
        self, page: Page, path: str, label: str = ""
    ) -> None:
        """Screenshot with all password fields blacked out."""
        masks = await self.masker.playwright_masks(page)
        await page.screenshot(path=path, mask=masks, full_page=False)


class AuthenticationError(Exception):
    pass
