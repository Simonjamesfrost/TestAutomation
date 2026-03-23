"""
Basic form-based authentication handler (fallback for non-OKTA systems).
Password fields are masked in all evidence screenshots.
"""

from __future__ import annotations

import os

from playwright.async_api import Page, TimeoutError as PlaywrightTimeout

from utils.logger import get_logger
from utils.masker import SensitiveMasker
from .base import AuthHandler, AuthenticationError

logger = get_logger(__name__)

_ELEMENT_TIMEOUT = 10_000
_AUTH_TIMEOUT = 20_000


class BasicAuthHandler(AuthHandler):
    def __init__(
        self,
        username_env: str,
        password_env: str,
        username_selector: str,
        password_selector: str,
        submit_selector: str,
        success_url_fragment: str,
        evidence_dir: str,
        masker: SensitiveMasker,
    ) -> None:
        super().__init__(masker)
        self._username = os.environ.get(username_env, "")
        self._password = os.environ.get(password_env, "")
        self._username_sel = username_selector
        self._password_sel = password_selector
        self._submit_sel = submit_selector
        self._success_fragment = success_url_fragment
        self._evidence_dir = evidence_dir

        if not self._username or not self._password:
            raise AuthenticationError(
                f"Missing credentials: set {username_env} and {password_env}."
            )
        masker.add_secret(self._username)
        masker.add_secret(self._password)

    async def authenticate(self, page: Page) -> None:
        logger.info("Starting basic form authentication")
        await self.take_masked_screenshot(
            page, f"{self._evidence_dir}/basic_01_landing.png"
        )

        try:
            await page.locator(self._username_sel).fill(self._username)
            await self.take_masked_screenshot(
                page, f"{self._evidence_dir}/basic_02_credentials.png"
            )
            await page.locator(self._password_sel).fill(self._password)
            await page.locator(self._submit_sel).click()
        except PlaywrightTimeout as e:
            raise AuthenticationError(f"Basic auth form interaction failed: {e}")

        try:
            await page.wait_for_url(
                f"**{self._success_fragment}**", timeout=_AUTH_TIMEOUT
            )
        except PlaywrightTimeout:
            await self.take_masked_screenshot(
                page, f"{self._evidence_dir}/basic_03_failed.png"
            )
            raise AuthenticationError("Basic auth failed — success URL not reached.")

        logger.info("Basic authentication successful")
        await self.take_masked_screenshot(
            page, f"{self._evidence_dir}/basic_04_authenticated.png"
        )
