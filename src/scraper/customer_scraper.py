"""
Phase 0 — Customer Account Scraper.

When credentials are provided for a LinkedIn account, that account IS the customer
(e.g. Shabab). This module:

  1. Navigates to /in/me/ to find the customer's actual profile URL.
  2. Scrapes the customer's own profile (identity, experience, education, posts).
  3. Fully expands post content (clicks 'see more' buttons).
  4. Passes the posts to WritingStyleAnalyser to extract their writing voice.
  5. Returns a CustomerProfile saved to data/customer_profile.json.

The CustomerProfile is used in Phase 5 (message writer) to generate outreach
messages that sound authentically like the customer.
"""
import asyncio
import json
from pathlib import Path
from loguru import logger
from playwright.async_api import Page

from src.models.customer_profile import CustomerProfile
from src.models.profile import RawProfile
from src.scraper.profile_scraper import ProfileScraper
from src.analysis.style_analyser import WritingStyleAnalyser

CUSTOMER_PROFILE_PATH = Path("data/customer_profile.json")
NAV_TIMEOUT = 40_000


class CustomerScraper:
    """Scrapes the logged-in customer's own LinkedIn profile."""

    def __init__(self, page: Page, gemini_api_key: str, gemini_model: str = "gemini-2.5-flash-lite") -> None:
        self.page = page
        self._api_key = gemini_api_key
        self._gemini_model = gemini_model

    async def scrape(self) -> CustomerProfile:
        """
        Scrape the currently logged-in account's LinkedIn profile.
        Returns a CustomerProfile and saves it to data/customer_profile.json.
        """
        logger.info("Phase 0: Scraping customer's own LinkedIn profile")

        # Navigate to /in/me/ — LinkedIn redirects to the actual profile URL
        actual_url = await self._resolve_own_url()
        if not actual_url:
            logger.error("Phase 0: Could not resolve own profile URL — are you logged in?")
            return CustomerProfile()

        logger.info("Customer profile URL: {}", actual_url)

        # Reuse the standard profile scraper (with Gemini for image analysis)
        from google import genai
        gemini_client = genai.Client(api_key=self._api_key)

        scraper = ProfileScraper(
            page=self.page,
            gemini_client=gemini_client,
            gemini_model=self._gemini_model,
        )
        raw: RawProfile = await scraper.scrape(actual_url)

        # Analyse writing style from the customer's own posts
        style_analyser = WritingStyleAnalyser(api_key=self._api_key, model=self._gemini_model)
        writing_style = await style_analyser.analyse(
            name=raw.full_name or "Customer",
            posts=raw.recent_posts,
        )

        customer = CustomerProfile(
            linkedin_url=actual_url,
            full_name=raw.full_name,
            headline=raw.headline,
            location=raw.location,
            about=raw.about,
            recent_posts=raw.recent_posts,
            writing_style=writing_style,
        )

        # Persist to disk
        CUSTOMER_PROFILE_PATH.parent.mkdir(parents=True, exist_ok=True)
        CUSTOMER_PROFILE_PATH.write_text(
            customer.model_dump_json(indent=2),
            encoding="utf-8",
        )
        logger.success(
            "Phase 0 complete — {} | {} posts | style: {!r} | saved to {}",
            customer.full_name,
            len(customer.recent_posts),
            customer.writing_style.tone,
            CUSTOMER_PROFILE_PATH,
        )
        return customer

    async def _resolve_own_url(self) -> str | None:
        """Navigate to /in/me/ and capture the redirect URL."""
        try:
            await self.page.goto(
                "https://www.linkedin.com/in/me/",
                wait_until="domcontentloaded",
                timeout=NAV_TIMEOUT,
            )
            await asyncio.sleep(3)
            current = self.page.url
            if "/in/" in current and "/me/" not in current:
                return current.split("?")[0].rstrip("/") + "/"
            # Try to extract from page title or canonical link
            canonical = await self.page.evaluate(
                "() => document.querySelector('link[rel=\"canonical\"]')?.href || ''"
            )
            if canonical and "/in/" in canonical:
                return canonical.rstrip("/") + "/"
            logger.warning("Could not resolve /in/me/ — current URL: {}", current)
            return None
        except Exception as exc:
            logger.error("Phase 0: _resolve_own_url failed: {}", exc)
            return None


def load_customer_profile() -> CustomerProfile | None:
    """Load a previously scraped customer profile from disk."""
    if CUSTOMER_PROFILE_PATH.exists():
        try:
            data = json.loads(CUSTOMER_PROFILE_PATH.read_text(encoding="utf-8"))
            return CustomerProfile(**data)
        except Exception as exc:
            logger.warning("Could not load customer profile: {}", exc)
    return None
