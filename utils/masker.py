"""
Sensitive data masking — applied to all logs, reports, and screenshot annotations.

Usage:
    masker = SensitiveMasker.from_env(["APP_PASSWORD", "APP_USERNAME"])
    masker.mask("Logging in as admin@example.com with secret123")
    # → "Logging in as ***REDACTED*** with ***REDACTED***"

    # Attach to Python logging:
    logging.getLogger().addFilter(MaskingFilter(masker))

    # Playwright screenshot with password field blacked out:
    await page.screenshot(path="evidence/login.png",
                          mask=masker.playwright_masks(page))
"""

from __future__ import annotations

import logging
import os
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playwright.async_api import Page

_REDACTED = "***REDACTED***"


class SensitiveMasker:
    def __init__(self, secrets: list[str]) -> None:
        # Filter blanks so empty env vars don't wipe output
        self._secrets = [s for s in secrets if s]

    @classmethod
    def from_env(cls, env_keys: list[str]) -> "SensitiveMasker":
        """Build a masker from a list of environment variable names."""
        return cls([os.environ.get(k, "") for k in env_keys])

    def mask(self, text: str) -> str:
        for secret in self._secrets:
            text = text.replace(secret, _REDACTED)
        return text

    def add_secret(self, secret: str) -> None:
        if secret and secret not in self._secrets:
            self._secrets.append(secret)

    async def playwright_masks(self, page: "Page") -> list:
        """
        Returns a list of Playwright locators for all password fields on the
        current page. Pass directly to page.screenshot(mask=...).
        """
        return [page.locator("input[type='password']")]


class MaskingFilter(logging.Filter):
    """Python logging filter — redacts secrets from every log record."""

    def __init__(self, masker: SensitiveMasker) -> None:
        super().__init__()
        self._masker = masker

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = self._masker.mask(str(record.msg))
        if record.args:
            record.args = tuple(
                self._masker.mask(str(a)) for a in record.args
            )
        return True
