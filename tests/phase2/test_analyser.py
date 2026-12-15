"""
Phase 2 — Profile analyser tests.

Unit tests mock the Gemini API — no real API key or credits needed.
Integration tests require GEMINI_API_KEY set in .env.

Run unit tests only:  pytest tests/phase2/ -m "not integration" -v
Run all:              pytest tests/phase2/ -v
"""
import json
import pytest
from unittest.mock import AsyncMock, MagicMock
from datetime import datetime, timezone

from src.models.profile import RawProfile, ExperienceEntry, EducationEntry, RecentPost
from src.models.analysed_profile import AnalysedProfile
from src.analysis.profile_analyser import ProfileAnalyser


# ------------------------------------------------------------------ #
# Shared fixtures
# ------------------------------------------------------------------ #

MOCK_API_KEY = "test-gemini-key-not-real"

SAMPLE_RAW_PROFILE = RawProfile(
    url="https://www.linkedin.com/in/satyanadella/",
    full_name="Satya Nadella",
    headline="Chairman and CEO at Microsoft",
    location="Redmond, Washington, United States",
    connection_degree="3rd",
    about="As chairman and CEO of Microsoft, I define my mission as empowering every person and organization on the planet to achieve more.",
    experience=[
        ExperienceEntry(title="Chairman and CEO", company="Microsoft", duration="Feb 2014 - Present · 12 yrs"),
        ExperienceEntry(title="Board Member", company="Starbucks", duration="2017 - 2024 · 7 yrs"),
    ],
    education=[
        EducationEntry(institution="University of Wisconsin-Milwaukee", degree="Master's Degree, Computer Science"),
        EducationEntry(institution="Manipal Institute of Technology", degree="Bachelor's Degree, Electrical Engineering"),
    ],
    recent_posts=[
        RecentPost(text="Today we're bringing AI skills to Copilot for Excel.", is_repost=False),
        RecentPost(text="The most automated decade in business history will reward companies that invest in their people.", is_repost=True),
    ],
    profile_id="satyanadella",
)

MOCK_GEMINI_RESPONSE = {
    "current_role": "Chairman and CEO",
    "current_company": "Microsoft",
    "seniority_level": "C-Suite",
    "industry": "Technology",
    "function": "Executive/Leadership",
    "career_summary": "Satya Nadella is the Chairman and CEO of Microsoft, one of the world's most valuable companies. With a background in electrical engineering and computer science, he has led Microsoft's transformation into a cloud-first, AI-first company over more than a decade.",
    "years_experience_approx": 30,
    "career_trajectory": "Steady corporate climb",
    "notable_employers": ["Microsoft", "Starbucks"],
    "career_highlights": [
        "Chairman and CEO of Microsoft since 2014 — over 12 years",
        "Led Microsoft's pivot to cloud computing and AI",
        "Board member at Starbucks for 7 years",
    ],
    "is_founder_or_entrepreneur": False,
    "has_finance_or_accounting_background": False,
    "has_technology_background": True,
    "has_corporate_background": True,
    "has_leadership_role": True,
    "highest_qualification": "Master's",
    "alma_maters": ["University of Wisconsin-Milwaukee", "Manipal Institute of Technology"],
    "post_themes": ["AI in enterprise", "Cloud computing", "Leadership and empowerment", "Sustainability"],
    "communication_tone": "Thought leader",
    "values_and_interests": ["Empowerment", "Innovation", "Sustainability", "Human potential"],
    "target_audience_fit": "strong",
    "fit_rationale": "Satya Nadella is a high-net-worth C-suite executive with decades of corporate experience and clear wealth-building capacity. His profile strongly matches Prime Pursuit Properties' target audience.",
    "wealth_signals": [
        "Chairman and CEO of Microsoft — one of the world's most valuable companies",
        "12+ years in C-suite role",
        "Board memberships at multiple major corporations",
    ],
    "data_completeness": "rich",
    "analyst_notes": "High-profile public figure — messaging should acknowledge his position without being sycophantic. Focus on shared professional curiosity rather than property pitch.",
}


# ------------------------------------------------------------------ #
# Unit tests — no API key needed, Gemini is mocked
# ------------------------------------------------------------------ #

class TestProfileAnalyserUnit:

    def _make_analyser(self) -> ProfileAnalyser:
        return ProfileAnalyser(api_key=MOCK_API_KEY)

    def _mock_gemini_response(self, data: dict) -> MagicMock:
        """Build a mock Gemini API response containing JSON."""
        response = MagicMock()
        response.text = json.dumps(data)
        return response

    def test_analyser_requires_api_key(self):
        with pytest.raises(ValueError, match="GEMINI_API_KEY"):
            ProfileAnalyser(api_key="")

    def test_analyser_accepts_valid_key(self):
        analyser = self._make_analyser()
        assert analyser.model == "gemini-2.5-flash-lite"

    def test_assess_completeness_rich(self):
        analyser = self._make_analyser()
        result = analyser._assess_completeness(SAMPLE_RAW_PROFILE)
        assert result == "rich"

    def test_assess_completeness_sparse(self):
        analyser = self._make_analyser()
        sparse = RawProfile(url="https://www.linkedin.com/in/test/", full_name="Test User", profile_id="test")
        result = analyser._assess_completeness(sparse)
        assert result == "sparse"

    def test_extract_json_plain(self):
        analyser = self._make_analyser()
        data = {"key": "value", "num": 42}
        result = analyser._extract_json(json.dumps(data))
        assert result == data

    def test_extract_json_with_markdown_fences(self):
        analyser = self._make_analyser()
        data = {"seniority_level": "C-Suite"}
        text = f"```json\n{json.dumps(data)}\n```"
        result = analyser._extract_json(text)
        assert result == data

    def test_extract_json_raises_on_no_json(self):
        analyser = self._make_analyser()
        with pytest.raises(ValueError):
            analyser._extract_json("This is just plain text with no JSON object.")

    @pytest.mark.asyncio
    async def test_analyse_returns_analysed_profile(self):
        analyser = self._make_analyser()
        mock_resp = self._mock_gemini_response(MOCK_GEMINI_RESPONSE)
        analyser._client.aio.models.generate_content = AsyncMock(return_value=mock_resp)

        result = await analyser.analyse(SAMPLE_RAW_PROFILE)

        assert isinstance(result, AnalysedProfile)
        assert result.full_name == "Satya Nadella"
        assert result.profile_id == "satyanadella"

    @pytest.mark.asyncio
    async def test_analyse_populates_all_key_fields(self):
        analyser = self._make_analyser()
        mock_resp = self._mock_gemini_response(MOCK_GEMINI_RESPONSE)
        analyser._client.aio.models.generate_content = AsyncMock(return_value=mock_resp)

        result = await analyser.analyse(SAMPLE_RAW_PROFILE)

        assert result.current_role == "Chairman and CEO"
        assert result.current_company == "Microsoft"
        assert result.seniority_level == "C-Suite"
        assert result.industry == "Technology"
        assert result.has_technology_background is True
        assert result.has_corporate_background is True
        assert result.has_leadership_role is True
        assert result.target_audience_fit == "strong"
        assert result.highest_qualification == "Master's"
        assert "University of Wisconsin-Milwaukee" in result.alma_maters
        assert len(result.post_themes) >= 1
        assert len(result.wealth_signals) >= 1

    @pytest.mark.asyncio
    async def test_analyse_sets_metadata_fields(self):
        analyser = self._make_analyser()
        mock_resp = self._mock_gemini_response(MOCK_GEMINI_RESPONSE)
        analyser._client.aio.models.generate_content = AsyncMock(return_value=mock_resp)

        before = datetime.now(timezone.utc)
        result = await analyser.analyse(SAMPLE_RAW_PROFILE)
        after = datetime.now(timezone.utc)

        assert before <= result.analysed_at <= after
        assert result.model_used == "gemini-2.5-flash-lite"
        assert result.data_completeness in {"rich", "moderate", "sparse"}

    @pytest.mark.asyncio
    async def test_analyse_handles_api_error_gracefully(self):
        analyser = self._make_analyser()
        analyser._client.aio.models.generate_content = AsyncMock(
            side_effect=Exception("quota_exceeded: free tier limit reached")
        )

        result = await analyser.analyse(SAMPLE_RAW_PROFILE)

        assert isinstance(result, AnalysedProfile)
        assert "API error" in result.analyst_notes

    @pytest.mark.asyncio
    async def test_analyse_handles_empty_response_gracefully(self):
        analyser = self._make_analyser()
        empty_resp = MagicMock()
        empty_resp.text = None
        analyser._client.aio.models.generate_content = AsyncMock(return_value=empty_resp)

        result = await analyser.analyse(SAMPLE_RAW_PROFILE)

        assert isinstance(result, AnalysedProfile)
        assert "API error" in result.analyst_notes

    @pytest.mark.asyncio
    async def test_analyse_handles_invalid_json_gracefully(self):
        analyser = self._make_analyser()
        bad_resp = MagicMock()
        bad_resp.text = "Sorry, I cannot process this request."
        analyser._client.aio.models.generate_content = AsyncMock(return_value=bad_resp)

        result = await analyser.analyse(SAMPLE_RAW_PROFILE)

        assert isinstance(result, AnalysedProfile)
        assert "JSON parse error" in result.analyst_notes

    @pytest.mark.asyncio
    async def test_analyse_result_serialises_to_json(self):
        analyser = self._make_analyser()
        mock_resp = self._mock_gemini_response(MOCK_GEMINI_RESPONSE)
        analyser._client.aio.models.generate_content = AsyncMock(return_value=mock_resp)

        result = await analyser.analyse(SAMPLE_RAW_PROFILE)
        json_str = result.model_dump_json(indent=2)
        data = json.loads(json_str)

        assert data["full_name"] == "Satya Nadella"
        assert data["target_audience_fit"] == "strong"
        assert isinstance(data["post_themes"], list)


# ------------------------------------------------------------------ #
# Integration tests — require GEMINI_API_KEY in .env
# ------------------------------------------------------------------ #

@pytest.mark.integration
class TestProfileAnalyserIntegration:
    """Live tests — require GEMINI_API_KEY in .env (free tier)."""

    @pytest.mark.asyncio
    async def test_analyse_real_profile_from_file(self):
        from pathlib import Path
        from src.config.settings import settings

        if not settings.gemini_api_key:
            pytest.skip("GEMINI_API_KEY not set — skipping integration test")

        profile_path = Path("data/profiles/satyanadella.json")
        if not profile_path.exists():
            pytest.skip("satyanadella.json not found — run Phase 1 first")

        raw = RawProfile(**json.loads(profile_path.read_text(encoding="utf-8")))
        analyser = ProfileAnalyser(
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
        )

        result = await analyser.analyse(raw)

        assert isinstance(result, AnalysedProfile)
        assert result.full_name == "Satya Nadella"
        assert result.current_company != ""
        assert result.seniority_level != ""
        assert result.target_audience_fit in {"strong", "moderate", "weak"}
        assert result.data_completeness in {"rich", "moderate", "sparse"}
        assert result.analysed_at is not None
        assert "error" not in result.analyst_notes.lower()

        # Save result so we can inspect it
        out_path = Path("data/profiles/satyanadella_analysed.json")
        out_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")
        print(f"\nSaved analysed profile to {out_path}")
        print(f"Fit: {result.target_audience_fit} — {result.fit_rationale}")
        print(f"Career: {result.career_summary}")
