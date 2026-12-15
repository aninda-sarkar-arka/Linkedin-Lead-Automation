"""
Phase 1 — Profile scraper tests.
Unit tests use mock Page objects to test extraction logic in isolation.
Integration tests run against a live LinkedIn profile.
Run only unit tests: pytest tests/phase1/test_scraper.py -m "not integration"
Run all:            pytest tests/phase1/test_scraper.py
"""
import pytest
import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timezone

from src.models.profile import RawProfile, ExperienceEntry, EducationEntry, RecentPost
from src.scraper.profile_scraper import ProfileScraper


class TestRawProfileModel:

    def test_profile_defaults(self):
        p = RawProfile(url="https://www.linkedin.com/in/test/")
        assert p.full_name == ""
        assert p.experience == []
        assert p.education == []
        assert p.recent_posts == []
        assert p.extraction_errors == []
        assert p.mutual_connections == 0

    def test_linkedin_id_from_url_standard(self):
        p = RawProfile(url="https://www.linkedin.com/in/john-doe-123/")
        assert p.linkedin_id_from_url() == "john-doe-123"

    def test_linkedin_id_from_url_no_trailing_slash(self):
        p = RawProfile(url="https://www.linkedin.com/in/janedoe")
        assert p.linkedin_id_from_url() == "janedoe"

    def test_linkedin_id_from_url_malformed(self):
        p = RawProfile(url="https://www.linkedin.com/company/acme/")
        assert p.linkedin_id_from_url() == "unknown"

    def test_profile_serializes_to_json(self):
        p = RawProfile(
            url="https://www.linkedin.com/in/test/",
            full_name="John Doe",
            headline="Senior Engineer",
            experience=[ExperienceEntry(title="Engineer", company="Acme", duration="2 yrs")],
        )
        data = json.loads(p.model_dump_json())
        assert data["full_name"] == "John Doe"
        assert len(data["experience"]) == 1
        assert data["experience"][0]["company"] == "Acme"

    def test_extraction_errors_accumulate(self):
        p = RawProfile(url="https://www.linkedin.com/in/test/")
        p.extraction_errors.append("identity — TimeoutError")
        p.extraction_errors.append("about — AttributeError")
        assert len(p.extraction_errors) == 2

    def test_scraped_at_is_set_automatically(self):
        before = datetime.now(timezone.utc)
        p = RawProfile(url="https://www.linkedin.com/in/test/")
        after = datetime.now(timezone.utc)
        assert before <= p.scraped_at <= after


class TestProfileScraperUnit:

    def _make_mock_page(self, main_text: str = "") -> MagicMock:
        page = MagicMock()
        page.goto = AsyncMock()
        page.wait_for_selector = AsyncMock(return_value=None)
        page.wait_for_url = AsyncMock()
        page.evaluate = AsyncMock(return_value=None)
        page.url = "https://www.linkedin.com/in/test-user/"

        if main_text:
            main_el = MagicMock()
            main_el.inner_text = AsyncMock(return_value=main_text)
            page.query_selector = AsyncMock(return_value=main_el)
        else:
            page.query_selector = AsyncMock(return_value=None)
        page.query_selector_all = AsyncMock(return_value=[])
        return page

    @pytest.mark.asyncio
    async def test_scrape_returns_raw_profile(self):
        page = self._make_mock_page()
        scraper = ProfileScraper(page)
        profile = await scraper.scrape("https://www.linkedin.com/in/test-user/")
        assert isinstance(profile, RawProfile)
        assert profile.url == "https://www.linkedin.com/in/test-user/"

    @pytest.mark.asyncio
    async def test_navigation_error_is_recorded(self):
        page = self._make_mock_page()
        from playwright.async_api import TimeoutError as PlaywrightTimeout
        page.goto = AsyncMock(side_effect=PlaywrightTimeout("timeout"))
        scraper = ProfileScraper(page)
        profile = await scraper.scrape("https://www.linkedin.com/in/test-user/")
        assert any("navigation" in e for e in profile.extraction_errors)

    @pytest.mark.asyncio
    async def test_missing_sections_do_not_crash(self):
        """When all selectors return None/empty, profile should still be returned."""
        page = self._make_mock_page()
        scraper = ProfileScraper(page)
        profile = await scraper.scrape("https://www.linkedin.com/in/test-user/")
        # Should complete without raising
        assert profile is not None

    @pytest.mark.asyncio
    async def test_profile_id_is_extracted(self):
        page = self._make_mock_page()
        scraper = ProfileScraper(page)
        profile = await scraper.scrape("https://www.linkedin.com/in/test-user/")
        assert profile.profile_id == "test-user"

    def test_log_error_appends_to_profile(self):
        p = RawProfile(url="https://www.linkedin.com/in/test/")
        ProfileScraper._log_error(p, "test_section", ValueError("bad value"))
        assert len(p.extraction_errors) == 1
        assert "test_section" in p.extraction_errors[0]

    def test_experience_parser_typical_profile(self):
        """
        Verify _parse_experience_lines against realistic /details/experience/ page text.
        This is the exact structure returned by LinkedIn's dedicated experience page.
        """
        scraper = ProfileScraper(MagicMock())
        lines = [
            "Experience",
            "Senior Software Engineer",
            "Acme Corp · Full-time",
            "Jan 2020 - Present · 4 yrs",
            "Sydney, Australia",           # location line — should be skipped
            "Software Engineer",
            "Beta Ltd · Full-time",
            "Mar 2015 - Dec 2019 · 4 yrs 9 mos",
            "About",                       # footer — should stop here
            "Accessibility",
        ]
        entries = scraper._parse_experience_lines(lines)
        assert len(entries) == 2
        assert entries[0].title == "Senior Software Engineer"
        assert entries[0].company == "Acme Corp"
        assert "2020" in entries[0].duration
        assert entries[1].title == "Software Engineer"
        assert entries[1].company == "Beta Ltd"

    def test_experience_parser_nadella_data(self):
        """Verify against real Satya Nadella experience page text captured in debug."""
        scraper = ProfileScraper(MagicMock())
        lines = [
            "Experience",
            "Chairman and CEO",
            "Microsoft",
            "Feb 2014 - Present · 12 yrs 5 mos",
            "Greater Seattle Area",
            "Member Board Of Trustees",
            "University of Chicago",
            "2018 - Present · 8 yrs 6 mos",
            "Board Member",
            "Starbucks",
            "2017 - 2024 · 7 yrs",
            "About",
        ]
        entries = scraper._parse_experience_lines(lines)
        assert len(entries) == 3
        assert entries[0].title == "Chairman and CEO"
        assert entries[0].company == "Microsoft"
        assert entries[1].title == "Member Board Of Trustees"
        assert entries[1].company == "University of Chicago"
        assert entries[2].title == "Board Member"
        assert entries[2].company == "Starbucks"

    def test_education_parser_nadella_data(self):
        """Verify against real Satya Nadella education page text captured in debug."""
        scraper = ProfileScraper(MagicMock())
        lines = [
            "Education",
            "The University of Chicago Booth School of Business",
            "1994 – 1996",
            "Manipal Institute of Technology",
            "Bachelor's Degree, Electrical Engineering",
            "University of Wisconsin-Milwaukee",
            "Master's Degree, Computer Science",
            "About",
        ]
        entries = scraper._parse_education_lines(lines)
        assert len(entries) == 3
        assert entries[0].institution == "The University of Chicago Booth School of Business"
        assert entries[0].years == "1994 – 1996"
        assert entries[1].institution == "Manipal Institute of Technology"
        assert entries[1].degree == "Bachelor's Degree, Electrical Engineering"
        assert entries[2].institution == "University of Wisconsin-Milwaukee"
        assert entries[2].degree == "Master's Degree, Computer Science"

    def test_posts_parser_extracts_original_posts(self):
        """Verify post parser picks up original posts, tags reposts, stops at noise."""
        scraper = ProfileScraper(MagicMock())
        lines = [
            "All activity",
            "Posts",
            "Feed post number 1",
            "Satya Nadella",
            "• Following",
            "Chairman and CEO at Microsoft",
            "2d •",
            "Today we're bringing skills to Copilot for Excel, giving teams a new way to scale.",
            "Read more: https://lnkd.in/gVZFdCiN",
            "…more",
            "Article Title That Should Not Be Included",
            "techsite.com",
            "3,972",
            "201 comments",
            "Like",
            "Send",
            "Feed post number 2",
            "Satya Nadella reposted this",
            "Peter Lee",
            "• 3rd+",
            "President, Microsoft Science",
            "2d •",
            "Follow",
            "Medical diagnostic yields can be improved by reanalyzing genomic data in rare disease cases.",
            "…more",
            "248",
            "Like",
        ]
        posts = scraper._parse_posts_lines(lines, "Satya Nadella")
        assert len(posts) == 2
        assert "Copilot for Excel" in posts[0].text
        assert posts[0].is_repost is False
        assert "Article Title That Should Not Be Included" not in posts[0].text
        assert "genomic data" in posts[1].text
        assert posts[1].is_repost is True

    def test_posts_parser_collects_multiline_post_text(self):
        """Full post context: all lines before '…more' should be joined."""
        scraper = ProfileScraper(MagicMock())
        lines = [
            "Feed post number 1",
            "Satya Nadella",
            "• Following",
            "Chairman and CEO at Microsoft",
            "1w •",
            "New Azure milestone achieved today.",
            "A great example of full-stack innovation across silicon, systems and software.",
            "Partnership with NVIDIA enabled breakthrough results. https://lnkd.in/xyz",
            "…more",
            "Azure Record Article Title",
            "techcommunity.microsoft.com",
            "2,074",
            "157 comments",
            "Like",
        ]
        posts = scraper._parse_posts_lines(lines, "Satya Nadella")
        assert len(posts) == 1
        assert "Azure milestone" in posts[0].text
        assert "full-stack innovation" in posts[0].text  # second line included
        assert "NVIDIA" in posts[0].text                 # third line included
        assert "Azure Record Article Title" not in posts[0].text  # after …more — excluded


@pytest.mark.integration
class TestProfileScraperIntegration:
    """Live tests — require a valid LinkedIn session."""

    @pytest.mark.asyncio
    async def test_scrape_public_profile(self):
        from src.browser.session import BrowserSession
        async with BrowserSession() as session:
            logged_in = await session.login()
            assert logged_in, "Must be logged in to scrape profiles"

            scraper = ProfileScraper(session.page)
            profile = await scraper.scrape("https://www.linkedin.com/in/williamhgates/")

            assert profile.full_name != "", "Should extract name"
            assert profile.headline != "", "Should extract headline"
            assert profile.about != "", "Should extract about section"
            assert profile.profile_id == "williamhgates"
            assert profile.location != "", "Should extract location"
            # Note: Bill Gates' profile uses a public-figure layout that does NOT render
            # Experience or Education sections in the page text. This is expected behaviour.
            # Experience/Education parsing is verified via unit test with typical profile text.

    @pytest.mark.asyncio
    async def test_scraped_profile_saves_to_json(self, tmp_path):
        from src.browser.session import BrowserSession
        async with BrowserSession() as session:
            logged_in = await session.login()
            assert logged_in

            scraper = ProfileScraper(session.page)
            profile = await scraper.scrape("https://www.linkedin.com/in/williamhgates/")

            out = tmp_path / f"{profile.profile_id}.json"
            out.write_text(profile.model_dump_json(indent=2), encoding="utf-8")
            assert out.exists()
            data = json.loads(out.read_text())
            assert data["full_name"] != ""
