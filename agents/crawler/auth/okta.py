"""
OKTA SSO authentication handler.

Handles the redirect-based OKTA login flow:
  App URL → redirected to OKTA → fill credentials → MFA (if any) → redirect back

Designed for Option B service accounts: MFA disabled in OKTA policy.
Password fields are masked in all screenshots captured as evidence.
"""

from __future__ import annotations

import os

from playwright.async_api import Page, TimeoutError as PlaywrightTimeout

from utils.logger import get_logger
from utils.masker import SensitiveMasker
from .base import AuthHandler, AuthenticationError

logger = get_logger(__name__)

# How long to wait for OKTA elements and post-auth redirects (ms)
_ELEMENT_TIMEOUT = 15_000
_AUTH_TIMEOUT = 30_000


class OktaAuthHandler(AuthHandler):
    """
    Authenticates via OKTA SSO.

    Config (all from SUT profile, values read from environment variables):
        username_env: name of the env var holding the service account username
        password_env: name of the env var holding the service account password
        okta_domain:  e.g. "your-org.okta.com" (used to detect the redirect)
    """

    def __init__(
        self,
        username_env: str,
        password_env: str,
        okta_domain: str,
        evidence_dir: str,
        masker: SensitiveMasker,
    ) -> None:
        super().__init__(masker)
        self._username = os.environ.get(username_env, "")
        self._password = os.environ.get(password_env, "")
        self._okta_domain = okta_domain
        self._evidence_dir = evidence_dir

        if not self._username or not self._password:
            raise AuthenticationError(
                f"Missing credentials: set {username_env} and {password_env} "
                "environment variables."
            )

        # Register credentials with the masker so they're scrubbed from logs
        masker.add_secret(self._username)
        masker.add_secret(self._password)

    async def authenticate(self, page: Page) -> None:
        logger.info("Starting OKTA authentication flow")

        try:
            # Wait for the OKTA redirect to complete
            await page.wait_for_url(f"**{self._okta_domain}**", timeout=_AUTH_TIMEOUT)
        except PlaywrightTimeout:
            raise AuthenticationError(
                f"Timed out waiting for OKTA redirect to {self._okta_domain}. "
                "Check that the app is configured for OKTA SSO."
            )

        logger.info("Reached OKTA login page")
        await self.take_masked_screenshot(
            page, f"{self._evidence_dir}/okta_01_landing.png"
        )

        # Fill username
        try:
            username_field = page.locator("#okta-signin-username, input[name='identifier'], input[type='email']").first
            await username_field.wait_for(timeout=_ELEMENT_TIMEOUT)
            await username_field.fill(self._username)
            logger.info("Filled username field")
        except PlaywrightTimeout:
            raise AuthenticationError("Could not find OKTA username field.")

        # Click Next if present (some OKTA configs show username then password on separate screens)
        next_btn = page.locator("input[value='Next'], button:has-text('Next')").first
        if await next_btn.count() > 0:
            await next_btn.click()
            await page.wait_for_load_state("networkidle", timeout=_AUTH_TIMEOUT)

        # Fill password — screenshot taken BEFORE fill so field is visible but empty
        try:
            password_field = page.locator("#okta-signin-password, input[type='password']").first
            await password_field.wait_for(timeout=_ELEMENT_TIMEOUT)
            await self.take_masked_screenshot(
                page, f"{self._evidence_dir}/okta_02_credentials.png"
            )
            await password_field.fill(self._password)
        except PlaywrightTimeout:
            raise AuthenticationError("Could not find OKTA password field.")

        # Submit
        submit_btn = page.locator(
            "input[type='submit'], input[value='Sign In'], button[type='submit']"
        ).first
        await submit_btn.click()
        logger.info("Submitted OKTA credentials")

        # Wait for redirect back to the app
        try:
            await page.wait_for_url(
                lambda url: self._okta_domain not in url, timeout=_AUTH_TIMEOUT
            )
        except PlaywrightTimeout:
            # Take evidence screenshot before raising — password will be masked
            await self.take_masked_screenshot(
                page, f"{self._evidence_dir}/okta_03_failed.png"
            )
            raise AuthenticationError(
                "Authentication failed — did not redirect back to app. "
                f"Evidence screenshot saved to {self._evidence_dir}/okta_03_failed.png"
            )

        await page.wait_for_load_state("networkidle", timeout=_AUTH_TIMEOUT)
        logger.info("OKTA authentication successful — returned to app")
        await self.take_masked_screenshot(
            page, f"{self._evidence_dir}/okta_04_authenticated.png"
        )
