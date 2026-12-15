"""
Phase 3 — Common Ground Finder tests.

Unit tests mock the Gemini API — no real API key needed.
Integration tests require GEMINI_API_KEY set in .env and
data/profiles/satyanadella_analysed.json to exist (run Phase 1+2 first).

Run unit tests:        pytest tests/phase3/ -m "not integration" -v
Run all (including live Gemini call): pytest tests/phase3/ -v
"""
import json
import pytest
from unittest.mock import AsyncMock, MagicMock
from datetime import datetime, timezone

from src.models.analysed_profile import AnalysedProfile
from src.models.common_ground import CommonGroundReport, TalkingPoint
from src.analysis.common_ground_finder import CommonGroundFinder


# ------------------------------------------------------------------ #
# Shared fixtures
# ------------------------------------------------------------------ #

MOCK_API_KEY = "test-gemini-key-not-real"

SAMPLE_ANALYSED_PROFILE = AnalysedProfile(
    profile_id="satyanadella",
    full_name="Satya Nadella",
    current_role="Chairman and CEO",
    current_company="Microsoft",
    seniority_level="C-Suite",
    industry="Technology",
    function="Executive/Leadership",
    career_summary="Satya Nadella is Chairman and CEO of Microsoft, leading the company's transformation into a cloud-first, AI-first company.",
    years_experience_approx=30,
    career_trajectory="Steady corporate climb",
    notable_employers=["Microsoft", "Starbucks"],
    career_highlights=["Chairman and CEO of Microsoft since 2014"],
    is_founder_or_entrepreneur=False,
    has_finance_or_accounting_background=False,
    has_technology_background=True,
    has_corporate_background=True,
    has_leadership_role=True,
    highest_qualification="Master's",
    alma_maters=["University of Wisconsin-Milwaukee", "Manipal Institute of Technology"],
    post_themes=["AI in enterprise", "Leadership and empowerment", "Sustainability"],
    communication_tone="Thought leader",
    values_and_interests=["Empowerment", "Innovation", "Sustainability"],
    target_audience_fit="strong",
    fit_rationale="High-net-worth C-suite executive, prime fit for property investment outreach.",
    wealth_signals=["Chairman and CEO of Microsoft", "12+ years in C-suite"],
    model_used="gemini-2.5-flash-lite",
    data_completeness="rich",
)

MOCK_GEMINI_RESPONSE = {
    "talking_points": [
        {
            "angle": "Corporate career",
            "detail": "Both Shabab and Satya built long careers in large corporate organisations before reaching senior/leadership positions. Shabab as a Chartered Accountant in corporate finance, Nadella as a career-long Microsoft executive.",
            "strength": "moderate",
            "source": "career",
        },
        {
            "angle": "Empowerment values",
            "detail": "Nadella's stated mission is 'empowering every person and organisation to achieve more' — directly aligned with Shabab's mission of empowering professionals to build wealth.",
            "strength": "moderate",
            "source": "values",
        },
        {
            "angle": "Content theme: long-term thinking",
            "detail": "Nadella's posts consistently focus on sustainable, long-term value creation — matching Shabab's philosophy of long-term wealth building over speculation.",
            "strength": "weak",
            "source": "posts",
        },
    ],
    "strongest_hook": "Satya's focus on empowering people through technology mirrors Shabab's mission of empowering professionals to build lasting wealth — a genuine philosophical alignment worth mentioning.",
    "outreach_angle": "fellow corporate professional",
    "personalisation_score": 3,
    "things_to_avoid": [
        "Don't reference Microsoft's share price or Nadella's personal wealth directly",
        "Avoid tech jargon or AI references — keep the message about the person, not the company",
        "Don't mention property investment in the first message",
    ],
}


# ------------------------------------------------------------------ #
# Unit tests — no API key needed
# ------------------------------------------------------------------ #

class TestCommonGroundFinderUnit:

    def _make_finder(self) -> CommonGroundFinder:
        return CommonGroundFinder(api_key=MOCK_API_KEY)

    def _mock_gemini_response(self, data: dict) -> MagicMock:
        response = MagicMock()
        response.text = json.dumps(data)
        return response

    def test_finder_requires_api_key(self):
        with pytest.raises(ValueError, match="GEMINI_API_KEY"):
            CommonGroundFinder(api_key="")

    def test_finder_accepts_valid_key(self):
        finder = self._make_finder()
        assert finder.model == "gemini-2.5-flash-lite"

    def test_extract_json_plain(self):
        finder = self._make_finder()
        data = {"talking_points": [], "personalisation_score": 2}
        assert finder._extract_json(json.dumps(data)) == data

    def test_extract_json_with_fences(self):
        finder = self._make_finder()
        data = {"strongest_hook": "Test hook"}
        assert finder._extract_json(f"```json\n{json.dumps(data)}\n```") == data

    def test_extract_json_raises_on_no_json(self):
        finder = self._make_finder()
        with pytest.raises(ValueError):
            finder._extract_json("Sorry, I cannot help with that.")

    @pytest.mark.asyncio
    async def test_find_returns_common_ground_report(self):
        finder = self._make_finder()
        finder._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_gemini_response(MOCK_GEMINI_RESPONSE)
        )

        result = await finder.find(SAMPLE_ANALYSED_PROFILE)

        assert isinstance(result, CommonGroundReport)
        assert result.profile_id == "satyanadella"
        assert result.full_name == "Satya Nadella"

    @pytest.mark.asyncio
    async def test_find_populates_talking_points(self):
        finder = self._make_finder()
        finder._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_gemini_response(MOCK_GEMINI_RESPONSE)
        )

        result = await finder.find(SAMPLE_ANALYSED_PROFILE)

        assert len(result.talking_points) == 3
        assert all(isinstance(tp, TalkingPoint) for tp in result.talking_points)
        assert result.talking_points[0].angle == "Corporate career"
        assert result.talking_points[0].strength in {"strong", "moderate", "weak"}
        assert result.talking_points[0].source in {"career", "education", "posts", "values", "location"}

    @pytest.mark.asyncio
    async def test_find_populates_all_top_level_fields(self):
        finder = self._make_finder()
        finder._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_gemini_response(MOCK_GEMINI_RESPONSE)
        )

        result = await finder.find(SAMPLE_ANALYSED_PROFILE)

        assert result.strongest_hook != ""
        assert result.outreach_angle != ""
        assert 1 <= result.personalisation_score <= 5
        assert len(result.things_to_avoid) >= 1

    @pytest.mark.asyncio
    async def test_find_sets_metadata(self):
        finder = self._make_finder()
        finder._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_gemini_response(MOCK_GEMINI_RESPONSE)
        )

        before = datetime.now(timezone.utc)
        result = await finder.find(SAMPLE_ANALYSED_PROFILE)
        after = datetime.now(timezone.utc)

        assert before <= result.generated_at <= after
        assert result.model_used == "gemini-2.5-flash-lite"

    @pytest.mark.asyncio
    async def test_find_handles_api_error_gracefully(self):
        finder = self._make_finder()
        finder._client.aio.models.generate_content = AsyncMock(
            side_effect=Exception("503 UNAVAILABLE: high demand")
        )

        result = await finder.find(SAMPLE_ANALYSED_PROFILE)

        assert isinstance(result, CommonGroundReport)
        assert result.personalisation_score == 1
        assert "API error" in result.strongest_hook

    @pytest.mark.asyncio
    async def test_find_handles_invalid_json_gracefully(self):
        finder = self._make_finder()
        bad = MagicMock()
        bad.text = "Here is my analysis: there are several things in common..."
        finder._client.aio.models.generate_content = AsyncMock(return_value=bad)

        result = await finder.find(SAMPLE_ANALYSED_PROFILE)

        assert isinstance(result, CommonGroundReport)
        assert "JSON parse error" in result.strongest_hook

    @pytest.mark.asyncio
    async def test_find_result_serialises_to_json(self):
        finder = self._make_finder()
        finder._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_gemini_response(MOCK_GEMINI_RESPONSE)
        )

        result = await finder.find(SAMPLE_ANALYSED_PROFILE)
        data = json.loads(result.model_dump_json(indent=2))

        assert data["profile_id"] == "satyanadella"
        assert isinstance(data["talking_points"], list)
        assert isinstance(data["personalisation_score"], int)

    @pytest.mark.asyncio
    async def test_talking_points_have_valid_strength_values(self):
        finder = self._make_finder()
        finder._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_gemini_response(MOCK_GEMINI_RESPONSE)
        )

        result = await finder.find(SAMPLE_ANALYSED_PROFILE)

        valid_strengths = {"strong", "moderate", "weak"}
        for tp in result.talking_points:
            assert tp.strength in valid_strengths, f"Invalid strength: {tp.strength}"

    @pytest.mark.asyncio
    async def test_talking_points_have_valid_source_values(self):
        finder = self._make_finder()
        finder._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_gemini_response(MOCK_GEMINI_RESPONSE)
        )

        result = await finder.find(SAMPLE_ANALYSED_PROFILE)

        valid_sources = {"career", "education", "posts", "values", "location"}
        for tp in result.talking_points:
            assert tp.source in valid_sources, f"Invalid source: {tp.source}"


# ------------------------------------------------------------------ #
# Integration tests — require GEMINI_API_KEY + satyanadella_analysed.json
# ------------------------------------------------------------------ #

@pytest.mark.integration
class TestCommonGroundFinderIntegration:
    """Live tests — require GEMINI_API_KEY in .env and Phase 2 output to exist."""

    @pytest.mark.asyncio
    async def test_find_real_common_ground_nadella(self):
        from pathlib import Path
        from src.config.settings import settings

        if not settings.gemini_api_key:
            pytest.skip("GEMINI_API_KEY not set")

        analysed_path = Path("data/profiles/satyanadella_analysed.json")
        if not analysed_path.exists():
            pytest.skip("satyanadella_analysed.json not found — run Phase 2 first")

        analysed = AnalysedProfile(
            **json.loads(analysed_path.read_text(encoding="utf-8"))
        )
        finder = CommonGroundFinder(
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
        )

        result = await finder.find(analysed)

        assert isinstance(result, CommonGroundReport)
        assert result.full_name == "Satya Nadella"
        assert result.personalisation_score >= 1
        assert result.strongest_hook != ""
        assert result.outreach_angle != ""
        assert "error" not in result.strongest_hook.lower()

        # Save output
        out_path = Path("data/profiles/satyanadella_common_ground.json")
        out_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")
        print(f"\nSaved to {out_path}")
        print(f"Score: {result.personalisation_score}/5 | Angle: {result.outreach_angle}")
        print(f"Hook: {result.strongest_hook}")
        for tp in result.talking_points:
            print(f"  [{tp.strength}] {tp.angle}: {tp.detail[:80]}...")
