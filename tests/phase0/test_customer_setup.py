"""
Unit tests for Phase 0 — Customer Account Scraping.

Tests:
  - WritingStyle model (defaults, construction)
  - CustomerProfile model (construction, serialisation)
  - WritingStyleAnalyser (mocked Gemini — tests JSON parsing + fallback paths)
  - ConnectionDiscovery bio pre-filter logic (pure function, no browser)
"""
import json
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

from src.models.customer_profile import CustomerProfile, WritingStyle
from src.models.profile import RecentPost
from src.analysis.style_analyser import WritingStyleAnalyser
from src.pipeline.connection_discovery import ConnectionDiscovery, ProspectCard


# ------------------------------------------------------------------ #
# WritingStyle model
# ------------------------------------------------------------------ #

class TestWritingStyleModel:
    def test_defaults(self):
        ws = WritingStyle()
        assert ws.tone == ""
        assert ws.uses_emojis is False
        assert ws.uses_hashtags is False
        assert ws.opening_patterns == []
        assert ws.example_phrases == []

    def test_construction(self):
        ws = WritingStyle(
            tone="conversational and direct",
            avg_post_length="medium (80–200 words)",
            uses_emojis=True,
            uses_hashtags=True,
            uses_bullet_points=False,
            uses_questions=True,
            opening_patterns=["Opens with a hook"],
            closing_patterns=["Ends with a question"],
            vocabulary_level="plain english",
            example_phrases=["Build wealth before you need it"],
            style_summary="Direct, warm, no jargon.",
            model_used="gemini-2.5-flash-lite",
        )
        assert ws.tone == "conversational and direct"
        assert ws.uses_emojis is True
        assert ws.example_phrases == ["Build wealth before you need it"]


# ------------------------------------------------------------------ #
# CustomerProfile model
# ------------------------------------------------------------------ #

class TestCustomerProfileModel:
    def test_defaults(self):
        cp = CustomerProfile()
        assert cp.full_name == ""
        assert cp.recent_posts == []
        assert isinstance(cp.writing_style, WritingStyle)

    def test_construction_with_posts(self):
        posts = [
            RecentPost(text="Post number one with full content.", is_repost=False),
            RecentPost(text="Post number two.", image_description="A chart of property prices."),
        ]
        ws = WritingStyle(tone="professional", style_summary="Formal but approachable.")
        cp = CustomerProfile(
            linkedin_url="https://www.linkedin.com/in/shabab/",
            full_name="Shabab Mortuza",
            headline="Founder at Prime Pursuit Properties",
            recent_posts=posts,
            writing_style=ws,
        )
        assert cp.full_name == "Shabab Mortuza"
        assert len(cp.recent_posts) == 2
        assert cp.recent_posts[1].image_description == "A chart of property prices."
        assert cp.writing_style.tone == "professional"

    def test_serialisation_round_trip(self):
        cp = CustomerProfile(
            full_name="Shabab Mortuza",
            recent_posts=[RecentPost(text="Hello world")],
            writing_style=WritingStyle(tone="casual"),
        )
        j = cp.model_dump_json()
        data = json.loads(j)
        cp2 = CustomerProfile(**data)
        assert cp2.full_name == "Shabab Mortuza"
        assert cp2.writing_style.tone == "casual"
        assert cp2.recent_posts[0].text == "Hello world"


# ------------------------------------------------------------------ #
# RecentPost — image_description field
# ------------------------------------------------------------------ #

class TestRecentPostImageDescription:
    def test_default_empty(self):
        p = RecentPost(text="Some text")
        assert p.image_description == ""

    def test_set_description(self):
        p = RecentPost(text="Look at this chart", image_description="Bar chart showing Sydney property prices 2024.")
        assert "property prices" in p.image_description


# ------------------------------------------------------------------ #
# WritingStyleAnalyser — mocked Gemini
# ------------------------------------------------------------------ #

MOCK_STYLE_JSON = json.dumps({
    "tone": "conversational and warm",
    "avg_post_length": "medium (80–200 words)",
    "uses_emojis": False,
    "uses_hashtags": True,
    "uses_bullet_points": False,
    "uses_questions": True,
    "opening_patterns": ["Starts with a personal story or observation"],
    "closing_patterns": ["Ends with a question to the audience"],
    "vocabulary_level": "plain english",
    "example_phrases": ["Financial freedom isn't a luxury", "The corporate grind taught me"],
    "style_summary": "Shabab writes with authority but warmth, often drawing from personal experience.",
})


@pytest.fixture
def mock_gemini_client():
    """Mock google.genai.Client with a valid style JSON response."""
    mock_response = MagicMock()
    mock_response.text = MOCK_STYLE_JSON

    mock_aio = MagicMock()
    mock_aio.models.generate_content = AsyncMock(return_value=mock_response)

    client = MagicMock()
    client.aio = mock_aio
    return client


class TestWritingStyleAnalyser:
    def test_requires_api_key(self):
        with pytest.raises(ValueError, match="GEMINI_API_KEY"):
            WritingStyleAnalyser(api_key="")

    @pytest.mark.asyncio
    async def test_no_posts_returns_fallback(self):
        with patch("src.analysis.style_analyser.genai") as mock_genai:
            mock_genai.Client.return_value = MagicMock()
            analyser = WritingStyleAnalyser(api_key="fake-key")
            result = await analyser.analyse("Test User", [])
        assert result.style_summary != ""
        assert "No posts" in result.style_summary

    @pytest.mark.asyncio
    async def test_valid_response_parsed(self, mock_gemini_client):
        with patch("src.analysis.style_analyser.genai") as mock_genai:
            mock_genai.Client.return_value = mock_gemini_client
            analyser = WritingStyleAnalyser(api_key="fake-key")
            posts = [
                RecentPost(text="Financial freedom isn't a luxury — it's a choice."),
                RecentPost(text="The corporate grind taught me one thing: time is finite."),
            ]
            result = await analyser.analyse("Shabab Mortuza", posts)

        assert result.tone == "conversational and warm"
        assert result.uses_hashtags is True
        assert result.uses_questions is True
        assert "Financial freedom isn't a luxury" in result.example_phrases
        assert "Shabab writes with authority" in result.style_summary

    @pytest.mark.asyncio
    async def test_json_wrapped_in_code_fence_is_parsed(self, mock_gemini_client):
        """Gemini sometimes wraps JSON in ```json``` fences — we should strip them."""
        mock_gemini_client.aio.models.generate_content.return_value.text = (
            f"```json\n{MOCK_STYLE_JSON}\n```"
        )
        with patch("src.analysis.style_analyser.genai") as mock_genai:
            mock_genai.Client.return_value = mock_gemini_client
            analyser = WritingStyleAnalyser(api_key="fake-key")
            result = await analyser.analyse("Shabab", [RecentPost(text="Hello world.")])

        assert result.tone == "conversational and warm"

    @pytest.mark.asyncio
    async def test_api_error_returns_fallback(self):
        with patch("src.analysis.style_analyser.genai") as mock_genai:
            mock_client = MagicMock()
            mock_client.aio.models.generate_content = AsyncMock(
                side_effect=Exception("503 Service Unavailable")
            )
            mock_genai.Client.return_value = mock_client
            analyser = WritingStyleAnalyser(api_key="fake-key")
            result = await analyser.analyse("Test", [RecentPost(text="Any post.")])

        assert "failed" in result.style_summary.lower() or "503" in result.style_summary


# ------------------------------------------------------------------ #
# ConnectionDiscovery — bio_qualifies (pure function, no browser)
# ------------------------------------------------------------------ #

class TestBioQualifiesFilter:
    """Tests for the static _bio_qualifies method — no browser needed."""

    def _check(self, bio: str) -> bool:
        return ConnectionDiscovery._bio_qualifies(bio)

    def test_empty_bio_does_not_qualify(self):
        assert self._check("") is False

    def test_vp_qualifies(self):
        assert self._check("VP of Sales at TechCorp") is True

    def test_director_qualifies(self):
        assert self._check("Director, Finance & Operations") is True

    def test_software_engineer_qualifies(self):
        assert self._check("Senior Software Engineer at Atlassian") is True

    def test_ceo_qualifies(self):
        assert self._check("CEO & Co-Founder") is True

    def test_australia_geo_qualifies(self):
        assert self._check("Marketing Manager | Melbourne, Australia") is True

    def test_finance_qualifies(self):
        assert self._check("Finance & Risk Lead") is True

    def test_student_does_not_qualify(self):
        # No qualifying keyword
        assert self._check("Student at University") is False

    def test_generic_bio_does_not_qualify(self):
        assert self._check("Passionate about life") is False

    def test_case_insensitive(self):
        assert self._check("DIRECTOR OF TECHNOLOGY") is True

    def test_sydney_qualifies(self):
        assert self._check("Accountant | Sydney NSW") is True


# ------------------------------------------------------------------ #
# ProspectCard dataclass
# ------------------------------------------------------------------ #

class TestProspectCard:
    def test_construction(self):
        card = ProspectCard(
            name="Jane Smith",
            bio="VP of Finance at BigCo",
            profile_url="https://www.linkedin.com/in/janesmith/",
            qualifies=True,
            rank=0,
        )
        assert card.qualifies is True
        assert card.rank == 0

    def test_default_rank(self):
        card = ProspectCard(
            name="Jane", bio="", profile_url="", qualifies=False
        )
        assert card.rank == 0
