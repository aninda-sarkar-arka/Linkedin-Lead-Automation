import asyncio
from pathlib import Path
from loguru import logger
from playwright.async_api import async_playwright, Browser, BrowserContext, Page, Playwright
from playwright_stealth import stealth_async

from src.config.settings import settings

LOGIN_URL = "https://www.linkedin.com/login"
FEED_URL  = "https://www.linkedin.com/feed/"

# Persisted session storage — avoids re-login every run
SESSION_FILE = Path("data/session.json")


class BrowserSession:
    """Manages a single Playwright browser session for LinkedIn."""

    def __init__(self) -> None:
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None
        self.page: Page | None = None

    async def launch(self) -> None:
        """Start the browser, restoring saved session state if available."""
        logger.info("Launching browser (headless={})", settings.browser_headless)
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(
            headless=settings.browser_headless,
            slow_mo=settings.browser_slow_mo_ms,
            args=["--start-maximized"],
        )

        context_kwargs = dict(
            viewport={"width": 1280, "height": 900},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            locale="en-US",
        )
        # Restore saved session if available (avoids login + challenge on every run)
        if SESSION_FILE.exists():
            logger.info("Restoring saved session from {}", SESSION_FILE)
            context_kwargs["storage_state"] = str(SESSION_FILE)

        self._context = await self._browser.new_context(**context_kwargs)
        self.page = await self._context.new_page()
        await stealth_async(self.page)
        logger.info("Browser launched successfully")

    async def login(self) -> bool:
        """
        Ensure we have an authenticated LinkedIn session.
        - If saved session is valid, skips login entirely.
        - If not, performs credential login.
        - On security challenge, pauses for human intervention.
        - Saves session state after successful login.
        Returns True on success, False on failure.
        """
        if not self.page:
            raise RuntimeError("Browser not launched — call launch() first")
        if not settings.linkedin_email or not settings.linkedin_password:
            raise ValueError("LinkedIn credentials not set in .env")

        # Check if saved session is still valid
        if SESSION_FILE.exists():
            logger.info("Checking saved session validity...")
            try:
                await self.page.goto(FEED_URL, wait_until="domcontentloaded", timeout=15_000)
                await asyncio.sleep(2)
                if "/feed" in self.page.url:
                    logger.success("Saved session is valid — skipping login")
                    await self._set_language_english()
                    return True
                logger.info("Saved session expired — logging in fresh")
            except Exception:
                logger.info("Session check failed — logging in fresh")

        # Fresh login
        logger.info("Navigating to LinkedIn login page")
        await self.page.goto(LOGIN_URL, wait_until="domcontentloaded", timeout=30_000)
        await asyncio.sleep(3)
        await self._dismiss_cookie_consent()

        if "/feed" in self.page.url:
            logger.success("Already logged in")
            await self._save_session()
            return True

        logger.info("Waiting for login form...")
        try:
            await self.page.wait_for_selector(
                'input[autocomplete="username"]', state="attached", timeout=60_000
            )
        except Exception:
            logger.error("Login form not found — URL: {}", self.page.url)
            return False

        # Coordinate-based clicking — LinkedIn's form lives in a shadow DOM
        # and is unreachable via normal selectors. These coordinates match the
        # 1280x900 viewport with LinkedIn's standard login page layout.
        logger.info("Filling credentials")
        await self.page.mouse.click(634, 497)   # email field
        await asyncio.sleep(0.3)
        await self.page.keyboard.type(settings.linkedin_email, delay=50)
        await asyncio.sleep(0.4)
        await self.page.mouse.click(634, 583)   # password field
        await asyncio.sleep(0.3)
        await self.page.keyboard.type(settings.linkedin_password, delay=50)
        await asyncio.sleep(0.4)
        await self.page.mouse.click(634, 736)   # sign in button
        logger.info("Submitted login form")

        # Wait for feed or security challenge
        try:
            await self.page.wait_for_url("**/feed/**", timeout=20_000)
            logger.success("Login successful")
            await self._save_session()
            return True
        except Exception:
            current_url = self.page.url

        if any(k in current_url for k in ["checkpoint", "challenge", "captcha", "pin", "verification", "flagship"]):
            print("\n" + "=" * 60)
            print("ACTION REQUIRED: LinkedIn security challenge detected.")
            print("Please complete the verification in the browser window.")
            print("Waiting up to 3 minutes for you to complete it...")
            print("=" * 60 + "\n")
            logger.warning("Security challenge — waiting up to 3 minutes")
            try:
                await self.page.wait_for_url("**/feed/**", timeout=180_000)
                logger.success("Login successful after challenge completion")
                await self._save_session()
                return True
            except Exception:
                logger.error("Login failed — feed not reached after challenge wait")
                return False
        elif "/feed" in self.page.url:
            logger.success("Login successful")
            await self._save_session()
            return True
        else:
            logger.error("Login failed — unexpected URL: {}", current_url)
            return False

    async def _set_language_english(self) -> None:
        """Switch LinkedIn UI language to English so section labels are predictable."""
        try:
            logger.info("Setting LinkedIn UI language to English")
            await self.page.goto(
                "https://www.linkedin.com/psettings/language",
                wait_until="domcontentloaded",
                timeout=15_000,
            )
            await asyncio.sleep(2)
            # Look for the English option and click it
            english_option = await self.page.query_selector('input[value="en_US"]')
            if not english_option:
                # Try by label text
                english_option = await self.page.query_selector('label:has-text("English")')
            if english_option:
                await english_option.click(force=True)
                await asyncio.sleep(0.5)
                # Find and click save/submit button
                save_btn = await self.page.query_selector('button[type="submit"], button[data-control-name="save_language"]')
                if save_btn:
                    await save_btn.click(force=True)
                    await asyncio.sleep(2)
                    logger.info("Language set to English")
                else:
                    logger.debug("No save button found for language setting")
            else:
                logger.debug("English language option not found on settings page")
        except Exception as exc:
            logger.debug("Language switch skipped: {}", exc)

    async def _save_session(self) -> None:
        """Persist cookies and local storage so future runs skip login."""
        try:
            SESSION_FILE.parent.mkdir(parents=True, exist_ok=True)
            await self._context.storage_state(path=str(SESSION_FILE))
            logger.info("Session saved to {}", SESSION_FILE)
        except Exception as exc:
            logger.warning("Could not save session: {}", exc)

    async def _dismiss_cookie_consent(self) -> None:
        """Dismiss LinkedIn cookie consent dialog if it appears."""
        for selector in [
            'button[action-type="ACCEPT"]',
            'button[data-tracking-control-name="cookie-banner-accept"]',
            'button:has-text("Accept")',
        ]:
            try:
                btn = await self.page.query_selector(selector)
                if btn and await btn.is_visible():
                    await btn.click()
                    logger.debug("Dismissed cookie consent")
                    await asyncio.sleep(0.5)
                    return
            except Exception:
                continue

    async def is_logged_in(self) -> bool:
        if not self.page:
            return False
        try:
            await self.page.goto(FEED_URL, wait_until="domcontentloaded", timeout=15_000)
            return "/feed" in self.page.url
        except Exception:
            return False

    async def close(self) -> None:
        logger.info("Closing browser session")
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()
        logger.info("Browser session closed")

    async def __aenter__(self) -> "BrowserSession":
        await self.launch()
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.close()
