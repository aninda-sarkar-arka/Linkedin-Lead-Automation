"""
LinkedIn profile scraper — Phase 1.

Strategy:
  - Main profile page  → identity (name, headline, location, about, connections)
  - /details/experience/ → experience entries (clean, focused page)
  - /details/education/  → education entries (clean, focused page)
  - /recent-activity/all/   → recent posts (split on "Feed post" markers)
                               Posts are fully expanded by clicking "see more" buttons.
                               Content images are screenshotted and described via Gemini vision.

Dedicated sub-pages are far more reliable than the main profile page, which mixes
experience/education with featured content, activity feeds, and suggestions.
"""
import asyncio
import re
from loguru import logger
from playwright.async_api import Page, TimeoutError as PlaywrightTimeout

from src.models.profile import RawProfile, ExperienceEntry, EducationEntry, RecentPost

NAV_TIMEOUT = 40_000
MAX_POSTS = 5

ABOUT_LABELS = {"about", "about me"}
FOOTER_SENTINEL = "about"  # First word of the LinkedIn footer on sub-pages

# Prompt used for Gemini image vision
_IMAGE_PROMPT = (
    "This is a screenshot from a LinkedIn post. "
    "Briefly describe what you see (1-3 sentences). "
    "Focus on: the subject matter, any visible text, and whether it relates to "
    "property investment, wealth building, finance, business, or professional topics."
)


class ProfileScraper:
    """Extracts visible information from a LinkedIn profile page."""

    def __init__(self, page: Page, gemini_client=None, gemini_model: str = "gemini-2.5-flash-lite") -> None:
        self.page = page
        self._gemini = gemini_client          # Optional: google.genai.Client for image analysis
        self._gemini_model = gemini_model

    async def search_by_name(self, name: str) -> str | None:
        """
        Search LinkedIn people by name and return the first result's profile URL.
        Returns None if no result found.
        """
        import urllib.parse
        search_url = (
            "https://www.linkedin.com/search/results/people/"
            f"?keywords={urllib.parse.quote(name)}&origin=GLOBAL_SEARCH_HEADER"
        )
        logger.info("Searching LinkedIn for: {}", name)
        try:
            await self.page.goto(search_url, wait_until="domcontentloaded", timeout=NAV_TIMEOUT)
            await asyncio.sleep(3)
        except Exception as exc:
            logger.warning("Search page load issue: {}", exc)

        try:
            hrefs: list[str] = await self.page.evaluate(
                "() => Array.from(document.querySelectorAll('a[href*=\"/in/\"]')).map(a => a.href)"
            )
        except Exception as exc:
            logger.error("Could not extract search result links: {}", exc)
            return None

        seen: set[str] = set()
        for href in hrefs:
            if "/in/" not in href:
                continue
            username = href.split("/in/")[1].split("/")[0].split("?")[0]
            if not username or username in seen:
                continue
            seen.add(username)
            profile_url = f"https://www.linkedin.com/in/{username}/"
            logger.info("First search result: {}", profile_url)
            return profile_url

        logger.error("No profile found in search results for: {}", name)
        return None

    async def scrape(self, profile_url: str) -> RawProfile:
        """Navigate to profile_url and extract all sections."""
        logger.info("Scraping profile: {}", profile_url)
        profile = RawProfile(url=profile_url)
        profile.profile_id = profile.linkedin_id_from_url()

        base_url = profile_url.rstrip("/")

        # --- Main profile page: identity + about + mutual connections ---
        await self._navigate(base_url, profile)
        if profile.extraction_errors and "navigation" in profile.extraction_errors[0]:
            return profile

        await self._scroll_page()
        main_text = await self._get_main_text()
        if main_text:
            lines = self._clean_lines(main_text)
            self._parse_identity(lines, profile)
            self._parse_about(lines, profile)
            self._parse_mutual_connections(lines, profile)
        else:
            profile.extraction_errors.append("main page — empty content")

        # --- Dedicated experience page ---
        await self._scrape_experience_page(base_url, profile)

        # --- Dedicated education page ---
        await self._scrape_education_page(base_url, profile)

        # --- Recent posts (activity page) ---
        await self._scrape_posts_page(base_url, profile)

        logger.success(
            "Scrape complete — {} | {} exp | {} edu | {} posts | {} warnings",
            profile.full_name or "unknown",
            len(profile.experience),
            len(profile.education),
            len(profile.recent_posts),
            len(profile.extraction_errors),
        )
        return profile

    # ------------------------------------------------------------------ #
    # Navigation helpers
    # ------------------------------------------------------------------ #

    async def _navigate(self, url: str, profile: RawProfile) -> None:
        try:
            await self.page.goto(url, wait_until="domcontentloaded", timeout=NAV_TIMEOUT)
            await asyncio.sleep(3)
            if "authwall" in self.page.url or "join" in self.page.url:
                msg = "navigation — LinkedIn authwall (session expired)"
                logger.error(msg)
                profile.extraction_errors.append(msg)
                return
            await self.page.wait_for_selector("main", timeout=NAV_TIMEOUT)
            logger.info("Page loaded: {}", self.page.url)
        except PlaywrightTimeout:
            msg = f"navigation — timeout (url={self.page.url})"
            logger.error(msg)
            profile.extraction_errors.append(msg)
        except Exception as exc:
            msg = f"navigation — {exc}"
            logger.error(msg)
            profile.extraction_errors.append(msg)

    async def _navigate_sub(self, url: str) -> list[str]:
        """Navigate to a sub-page and return cleaned lines from main element. Returns [] on failure."""
        try:
            await self.page.goto(url, wait_until="domcontentloaded", timeout=NAV_TIMEOUT)
            await asyncio.sleep(2)
            await self._scroll_page()
            text = await self._get_main_text()
            return self._clean_lines(text) if text else []
        except Exception as exc:
            logger.warning("Sub-page navigation failed ({}): {}", url, exc)
            return []

    async def _scroll_page(self) -> None:
        for _ in range(5):
            await self.page.evaluate("window.scrollBy(0, 700)")
            await asyncio.sleep(0.7)
        await self.page.evaluate("window.scrollTo(0, 0)")
        await asyncio.sleep(0.5)

    async def _get_main_text(self) -> str:
        try:
            main = await self.page.query_selector("main")
            if main:
                return await main.inner_text()
        except Exception as exc:
            logger.warning("Could not get main text: {}", exc)
        return ""

    @staticmethod
    def _clean_lines(text: str) -> list[str]:
        return [l.strip() for l in text.splitlines() if l.strip()]

    # ------------------------------------------------------------------ #
    # Main profile page — identity, about, mutual connections
    # ------------------------------------------------------------------ #

    def _parse_identity(self, lines: list[str], profile: RawProfile) -> None:
        """
        Top-card text order on LinkedIn profile:
          [0] Full name
          [1] · Nth  (connection degree badge)
          [2] Headline
          [3] Location
        """
        try:
            if len(lines) > 0:
                profile.full_name = lines[0]
            if len(lines) > 1:
                m = re.search(r"(\d+(?:st|nd|rd|th)?)", lines[1])
                if m:
                    profile.connection_degree = m.group(1)
            if len(lines) > 2:
                profile.headline = lines[2]
            if len(lines) > 3:
                loc = lines[3]
                if "," in loc and not any(c in loc for c in ["@", "http", "·"]):
                    profile.location = loc
            logger.debug("Identity: {} | {}", profile.full_name, profile.headline)
        except Exception as exc:
            self._log_error(profile, "identity", exc)

    def _parse_about(self, lines: list[str], profile: RawProfile) -> None:
        try:
            for i, line in enumerate(lines):
                if line.lower() in ABOUT_LABELS:
                    chunk = []
                    for j in range(i + 1, min(i + 20, len(lines))):
                        if lines[j].lower() in {"experience", "featured", "activity", "education", "skills"}:
                            break
                        chunk.append(lines[j])
                    profile.about = " ".join(chunk).strip()
                    logger.debug("About: {} chars", len(profile.about))
                    return
        except Exception as exc:
            self._log_error(profile, "about", exc)

    def _parse_mutual_connections(self, lines: list[str], profile: RawProfile) -> None:
        try:
            for line in lines[:30]:
                m = re.search(r"(\d[\d,]*)\s*(?:mutual|shared|common)", line, re.I)
                if m:
                    profile.mutual_connections = int(m.group(1).replace(",", ""))
                    profile.mutual_connections_label = line
                    break
        except Exception as exc:
            self._log_error(profile, "mutual_connections", exc)

    # ------------------------------------------------------------------ #
    # Experience — dedicated /details/experience/ page
    # ------------------------------------------------------------------ #

    async def _scrape_experience_page(self, base_url: str, profile: RawProfile) -> None:
        url = f"{base_url}/details/experience/"
        lines = await self._navigate_sub(url)
        if not lines:
            logger.debug("Experience page empty or unavailable")
            return
        try:
            profile.experience = self._parse_experience_lines(lines)
            logger.debug("Experience: {} entries", len(profile.experience))
        except Exception as exc:
            self._log_error(profile, "experience", exc)

    def _parse_experience_lines(self, lines: list[str]) -> list[ExperienceEntry]:
        entries = []
        # Skip "Experience" header; stop at footer ("About" from LinkedIn nav)
        start = 1 if lines and lines[0].lower() == "experience" else 0
        end = self._find_footer(lines)
        section = lines[start:end]

        title, company = None, None
        after_duration = False  # Flag to skip optional location line after duration

        for line in section:
            if not line or line in {"·", "—"}:
                continue

            if self._is_duration(line):
                if title:
                    entries.append(ExperienceEntry(
                        title=title,
                        company=company or "",
                        duration=line,
                    ))
                title, company = None, None
                after_duration = True

            elif after_duration:
                # Line after duration is often a location — skip it if it looks like one
                after_duration = False
                if not self._is_location(line):
                    title = line  # Not a location → it's the next entry's title

            elif title is None:
                title = line

            elif company is None:
                company = line.split(" · ")[0]
            # else: description or additional lines — skip for Phase 1

        # Trailing entry without a duration line
        if title:
            entries.append(ExperienceEntry(title=title, company=company or ""))

        return entries

    # ------------------------------------------------------------------ #
    # Education — dedicated /details/education/ page
    # ------------------------------------------------------------------ #

    async def _scrape_education_page(self, base_url: str, profile: RawProfile) -> None:
        url = f"{base_url}/details/education/"
        lines = await self._navigate_sub(url)
        if not lines:
            logger.debug("Education page empty or unavailable")
            return
        try:
            profile.education = self._parse_education_lines(lines)
            logger.debug("Education: {} entries", len(profile.education))
        except Exception as exc:
            self._log_error(profile, "education", exc)

    def _parse_education_lines(self, lines: list[str]) -> list[EducationEntry]:
        entries = []
        start = 1 if lines and lines[0].lower() == "education" else 0
        end = self._find_footer(lines)
        section = lines[start:end]

        current: EducationEntry | None = None

        for line in section:
            if not line:
                continue

            if self._is_year_line(line):
                if current:
                    current.years = line
            elif self._is_degree_line(line):
                if current:
                    current.degree = line
            else:
                # New institution
                if current:
                    entries.append(current)
                current = EducationEntry(institution=line)

        if current:
            entries.append(current)

        return entries

    # ------------------------------------------------------------------ #
    # Recent posts — /recent-activity/all/ page
    # ------------------------------------------------------------------ #

    async def _scrape_posts_page(self, base_url: str, profile: RawProfile) -> None:
        url = f"{base_url}/recent-activity/all/"
        try:
            await self.page.goto(url, wait_until="domcontentloaded", timeout=NAV_TIMEOUT)
            await asyncio.sleep(2)
            await self._scroll_page()

            # Expand truncated posts BEFORE reading text
            await self._expand_posts()
            await asyncio.sleep(1)  # let DOM settle after expansion

            text = await self._get_main_text()
            lines = self._clean_lines(text) if text else []
        except Exception as exc:
            logger.warning("Posts page navigation failed: {}", exc)
            return

        if not lines:
            logger.debug("Posts page empty or unavailable")
            return

        try:
            posts = self._parse_posts_lines(lines, profile.full_name)
            # Optionally enrich posts with image descriptions
            if self._gemini and posts:
                await self._enrich_posts_with_images(posts, profile.profile_id or "unknown")
            profile.recent_posts = posts
            logger.debug("Recent posts: {}", len(profile.recent_posts))
        except Exception as exc:
            self._log_error(profile, "recent_posts", exc)

    async def _expand_posts(self) -> None:
        """Click all 'see more' / '…more' expansion buttons so full post text is visible."""
        expanded = 0
        # Try both the Unicode ellipsis (…more) and three-dot variant (...more)
        for fragment in ["…more", "...more"]:
            try:
                btns = await self.page.get_by_text(fragment, exact=True).all()
                for btn in btns:
                    try:
                        await btn.click(timeout=2000)
                        await asyncio.sleep(0.4)
                        expanded += 1
                    except Exception:
                        pass
            except Exception:
                pass
        # JS fallback: click any button whose text ends with "more"
        try:
            clicked: int = await self.page.evaluate("""
                () => {
                    let n = 0;
                    document.querySelectorAll('button, span').forEach(el => {
                        const t = el.textContent.trim();
                        if (t === '…more' || t === '...more' || t === 'see more') {
                            el.click(); n++;
                        }
                    });
                    return n;
                }
            """)
            expanded += clicked
        except Exception:
            pass
        if expanded:
            logger.debug("Expanded {} post(s)", expanded)

    async def _enrich_posts_with_images(self, posts: list[RecentPost], profile_id: str) -> None:
        """Find content images on the current page, screenshot them, describe via Gemini."""
        if not self._gemini:
            return
        try:
            from google.genai import types as genai_types
            import base64
            from pathlib import Path

            images_dir = Path("data/images")
            images_dir.mkdir(parents=True, exist_ok=True)

            # Find all substantial content images (filter out avatars / icons by size)
            img_elements = await self.page.evaluate("""
                () => Array.from(document.querySelectorAll('img'))
                    .filter(img => img.naturalWidth > 250 && img.naturalHeight > 100)
                    .filter(img => !img.src.includes('profile-displayphoto'))
                    .filter(img => !img.src.includes('ghost-person'))
                    .filter(img => !img.src.includes('default-photo'))
                    .map((img, idx) => ({ idx, src: img.src }))
            """)

            for i, img_info in enumerate(img_elements[:MAX_POSTS]):
                idx = img_info.get("idx", i)
                try:
                    # Screenshot the image element at its DOM index
                    locator = self.page.locator(f"img").nth(idx)
                    img_bytes = await locator.screenshot(timeout=5000)
                    if not img_bytes or len(img_bytes) < 1000:
                        continue

                    # Save screenshot
                    img_path = images_dir / f"{profile_id}_post{i}.png"
                    img_path.write_bytes(img_bytes)

                    # Describe via Gemini vision
                    response = await self._gemini.aio.models.generate_content(
                        model=self._gemini_model,
                        contents=[
                            genai_types.Part.from_bytes(data=img_bytes, mime_type="image/png"),
                            _IMAGE_PROMPT,
                        ],
                    )
                    description = (response.text or "").strip()
                    if description and i < len(posts):
                        posts[i].image_description = description
                        logger.debug("Image {}: {}", i, description[:80])
                except Exception as exc:
                    logger.debug("Image {} analysis failed: {}", i, exc)
        except Exception as exc:
            logger.warning("Image enrichment failed: {}", exc)

    def _parse_posts_lines(self, lines: list[str], profile_name: str) -> list[RecentPost]:
        # Split the page into per-post blocks using "Feed post number X" markers
        blocks: list[list[str]] = []
        current: list[str] = []
        for line in lines:
            if re.match(r"^Feed post( number \d+)?$", line, re.I):
                if current:
                    blocks.append(current)
                current = []
            else:
                current.append(line)
        if current:
            blocks.append(current)

        posts: list[RecentPost] = []
        for block in blocks:
            post = self._extract_post_from_block(block, profile_name)
            if post:
                posts.append(post)
            if len(posts) >= MAX_POSTS:
                break

        return posts

    def _extract_post_from_block(self, block: list[str], profile_name: str) -> RecentPost | None:
        if not block:
            return None

        is_repost = any("reposted this" in l.lower() for l in block[:4])

        # Header noise: skip these lines before reaching the post content
        HEADER_SKIP_RE = re.compile(
            r"^(•\s*(Following|3rd\+?|2nd|1st)|"
            r"All activity|Posts|Comments|Videos|Images|More|"
            r"Loaded \d+)",
            re.I,
        )

        # Stop collecting content when we hit engagement actions or media noise.
        # Note: "…more" is intentionally excluded — posts are fully expanded before parsing.
        STOP_RE = re.compile(
            r"^(Like$|Comment$|Repost$|Send$|"
            r"\d[\d,]* comments?$|\d[\d,]* reposts?$|\d[\d,]*$|"
            r"Media player modal|The media could not be loaded|"
            r"Activate to view|with\s+\w)",
            re.I,
        )

        # "Follow" appears after the timestamp in reposts (button to follow the original author)
        # Skip it rather than stopping — the actual text comes after it
        POST_HEADER_SKIP = {"follow"}

        TIME_RE = re.compile(
            r"^\d+\s*(mo|yr|[dwhmy])\b"
            r"|^\d+\s*(hour|minute|day|week|month|year)s?\s*(ago|[•·])",
            re.I,
        )

        past_header = False
        text_parts: list[str] = []

        for line in block:
            if not line:
                continue
            if line == profile_name or line.startswith(profile_name + " reposted"):
                continue
            if HEADER_SKIP_RE.match(line):
                continue
            if TIME_RE.match(line):
                past_header = True  # Content begins after the timestamp line
                continue
            if not past_header:
                continue
            if line.lower() in POST_HEADER_SKIP:
                continue  # "Follow" button in reposts — appears before the text, not a stop signal
            if STOP_RE.match(line):
                break  # "…more" or engagement counts — everything after is article metadata/noise
            # Bare URLs and bare domains: skip (not meaningful text content)
            if re.match(r"^https?://\S+$", line) or re.match(r"^\w[\w.-]+\.\w{2,6}$", line):
                continue
            # Line that ENDS with a URL: this is the author's last sentence + shared link.
            # Include it, then stop — the link preview card (article title, domain) follows.
            if re.search(r"https?://\S+$", line):
                text_parts.append(line)
                break
            if len(line) < 10:
                continue
            text_parts.append(line)

        if not text_parts:
            return None

        full_text = " ".join(text_parts)  # No cap — full post content preserved
        return RecentPost(text=full_text, is_repost=is_repost)

    # ------------------------------------------------------------------ #
    # Parsing helpers
    # ------------------------------------------------------------------ #

    @staticmethod
    def _is_duration(line: str) -> bool:
        """True if line looks like an experience duration: has · and a year/Present."""
        return "·" in line and bool(re.search(r"\d{4}|\bPresent\b|\bpresent\b", line))

    @staticmethod
    def _is_location(line: str) -> bool:
        """True if line looks like a location rather than a job title."""
        if re.search(r"\bArea\b", line):
            return True
        if line.count(",") >= 1 and len(line) < 60 and not re.search(r"\d{4}", line):
            return True
        return False

    @staticmethod
    def _is_year_line(line: str) -> bool:
        """True if line is a year or year range (e.g. '2010 - 2014', '1994 – 1996', '2018')."""
        return bool(re.match(r"^\d{4}\s*[-–]\s*(\d{4}|[Pp]resent)$|^\d{4}$", line.strip()))

    @staticmethod
    def _is_degree_line(line: str) -> bool:
        """True if line describes an academic degree.
        Short abbreviations (BS, MA, etc.) require a word boundary so they don't
        match institution names like 'Manipal' (starts with 'Ma').
        """
        return bool(re.match(
            r"(Bachelor|Master|Doctor|MBA|PhD|Ph\.D|Certificate|Diploma|Associate|"
            r"B\.Tech|M\.Tech|B\.|M\.|BEng|MEng|LLB|LLM|"
            r"BS\b|MS\b|BA\b|MA\b|JD\b|MD\b|BE\b|ME\b|"
            r"High School|Secondary|GED|A Level|GCSE)",
            line, re.I,
        ))

    @staticmethod
    def _find_footer(lines: list[str]) -> int:
        """Return index of the LinkedIn page footer ('About' nav link), or len(lines)."""
        for i, line in enumerate(lines):
            if line.lower() == "about" and i > 3:
                return i
        return len(lines)

    @staticmethod
    def _log_error(profile: RawProfile, section: str, exc: Exception) -> None:
        msg = f"{section} — {type(exc).__name__}: {exc}"
        logger.warning("Extraction warning [{}]: {}", section, exc)
        profile.extraction_errors.append(msg)
