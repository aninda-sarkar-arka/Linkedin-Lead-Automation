"""
Connection Discovery — navigates LinkedIn's "People You May Know" page
(https://www.linkedin.com/mynetwork/grow/) to surface potential outreach targets.

Bio pre-screening:
  Before doing a full Phase 1+2+3 scrape, each profile card's headline/bio is
  checked against qualifying keywords. Only profiles that pass the filter are
  added to the outreach queue. This prevents wasting time scraping irrelevant
  profiles.

Output:
  A list of ProspectCard objects — name, bio, profile URL, and whether they
  passed the bio filter. Callers can then run the full pipeline on qualifying ones.
"""
import asyncio
import re
from dataclasses import dataclass, field
from typing import Optional
from loguru import logger
from playwright.async_api import Page, TimeoutError as PlaywrightTimeout

NAV_TIMEOUT = 40_000
DISCOVER_URL = "https://www.linkedin.com/mynetwork/grow/"

# Keywords that suggest a person is likely in Prime Pursuit's target audience:
# corporate professionals with income / leadership who might consider property investment.
_QUALIFY_KEYWORDS: set[str] = {
    # seniority
    "vp", "vice president", "director", "head of", "head,", "manager",
    "ceo", "cfo", "coo", "cto", "cso", "president",
    "founder", "co-founder", "partner", "executive", "principal", "lead",
    "senior", "associate director",
    # function / domain
    "finance", "financial", "accounting", "accountant", "investment",
    "banker", "banking", "analyst", "consultant", "advisory",
    "engineer", "developer", "software", "technology", "product",
    "operations", "strategy", "commercial", "sales",
    # geography (Australian connection preferred)
    "australia", "australian", "melbourne", "sydney", "brisbane",
    "perth", "adelaide", "canberra",
}


@dataclass
class ProspectCard:
    name: str
    bio: str          # headline/tagline from the network card
    profile_url: str
    qualifies: bool   # True if bio passed the keyword filter
    rank: int = 0     # Order found on page (higher rank = found earlier)


class ConnectionDiscovery:
    """
    Scrapes LinkedIn's 'People You May Know' page and returns a list of ProspectCards.
    """

    def __init__(self, page: Page) -> None:
        self.page = page

    async def discover(
        self,
        scroll_rounds: int = 4,
        limit: Optional[int] = None,
    ) -> list[ProspectCard]:
        """
        Navigate to mynetwork/grow/, scroll to load suggestions, return ProspectCards.

        Args:
            scroll_rounds: How many times to scroll to load more cards (default 4).
            limit: Cap on total cards to return (None = no cap).

        Returns:
            List of ProspectCards sorted by rank (first found first),
            all entries included — callers filter by `qualifies` flag.
        """
        logger.info("Connection discovery: navigating to {}", DISCOVER_URL)
        try:
            await self.page.goto(DISCOVER_URL, wait_until="domcontentloaded", timeout=NAV_TIMEOUT)
            await asyncio.sleep(3)
        except PlaywrightTimeout:
            logger.error("Connection discovery: page load timeout")
            return []
        except Exception as exc:
            logger.error("Connection discovery: navigation error: {}", exc)
            return []

        if "authwall" in self.page.url or "join" in self.page.url:
            logger.error("Connection discovery: LinkedIn authwall — session expired")
            return []

        # Scroll to load more suggestions
        for _ in range(scroll_rounds):
            await self.page.evaluate("window.scrollBy(0, 900)")
            await asyncio.sleep(1.2)
        await asyncio.sleep(1)

        # Extract profile cards
        raw_cards = await self._extract_cards()
        logger.info("Connection discovery: found {} raw cards", len(raw_cards))

        prospects: list[ProspectCard] = []
        for rank, card in enumerate(raw_cards):
            url = card.get("url", "")
            name = card.get("name", "").strip()
            bio = card.get("bio", "").strip()
            if not url or not name:
                continue
            qualifies = self._bio_qualifies(bio)
            prospects.append(ProspectCard(
                name=name,
                bio=bio,
                profile_url=url,
                qualifies=qualifies,
                rank=rank,
            ))

        if limit:
            prospects = prospects[:limit]

        qualified = sum(1 for p in prospects if p.qualifies)
        logger.success(
            "Connection discovery: {} prospects | {} qualify for outreach",
            len(prospects), qualified,
        )
        return prospects

    async def _extract_cards(self) -> list[dict]:
        """
        Use JavaScript to extract profile data from network suggestion cards.
        LinkedIn's CSS classes change frequently, so we use structural heuristics:
        find all /in/ profile links and attempt to find associated bio text nearby.
        """
        try:
            cards: list[dict] = await self.page.evaluate(r"""
                () => {
                    const results = [];
                    const seen = new Set();

                    // All profile links on the page
                    const links = Array.from(document.querySelectorAll('a[href*="/in/"]'));

                    links.forEach(link => {
                        const href = link.href || '';
                        if (!href.includes('/in/')) return;

                        // Extract clean username
                        const username = href.split('/in/')[1]?.split('/')[0]?.split('?')[0];
                        if (!username || seen.has(username)) return;
                        seen.add(username);

                        // Crawl up the DOM to find a card container
                        let container = link.parentElement;
                        for (let i = 0; i < 6 && container; i++) {
                            const cls = (container.className || '').toLowerCase();
                            if (cls.includes('card') || cls.includes('entity') || cls.includes('person')) break;
                            container = container.parentElement;
                        }
                        if (!container) container = link.parentElement;

                        // Get the name from link text or aria-label
                        let name = link.textContent?.trim() || link.getAttribute('aria-label') || '';
                        // Remove "View X's profile" prefix if present
                        name = name.replace(/^view\s+/i, '').replace(/'s\s+profile$/i, '').trim();

                        // Find bio: look for short text siblings/children
                        // that are NOT "Connect", "Follow", "Message", or the name itself
                        const SKIP_TEXTS = new Set(['connect', 'follow', 'message', 'ignore', 'pending', 'withdraw']);
                        let bio = '';
                        if (container) {
                            const candidates = Array.from(container.querySelectorAll('span, p, div'))
                                .map(el => el.childNodes.length === 1 && el.firstChild.nodeType === 3
                                    ? el.textContent.trim()
                                    : '')
                                .filter(t => t && t.length > 5 && t.length < 200)
                                .filter(t => !SKIP_TEXTS.has(t.toLowerCase()))
                                .filter(t => t !== name);
                            // Prefer the first non-name candidate that looks like a job title
                            bio = candidates.find(t => /at |@|senior|head|vp|director|manager|lead|engineer|analyst/i.test(t))
                                || candidates[0] || '';
                        }

                        results.push({
                            url: `https://www.linkedin.com/in/${username}/`,
                            name,
                            bio,
                        });
                    });

                    return results;
                }
            """)
            return cards or []
        except Exception as exc:
            logger.error("Card extraction JS error: {}", exc)
            return []

    @staticmethod
    def _bio_qualifies(bio: str) -> bool:
        """
        True if the bio/headline contains at least one qualifying keyword.
        Fast keyword scan — no API call needed.
        """
        if not bio:
            return False
        bio_lower = bio.lower()
        return any(kw in bio_lower for kw in _QUALIFY_KEYWORDS)
