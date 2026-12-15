"""
Phase 4 — Strategy Builder tests.

Unit tests mock the Gemini API — no real API key needed.
Integration tests require GEMINI_API_KEY and Phase 2+3 outputs for Satya Nadella.

Run unit tests:       pytest tests/phase4/ -m "not integration" -v
Run all (live Gemini): pytest tests/phase4/ -v
"""
import json
import pytest
from unittest.mock import AsyncMock, MagicMock
from datetime import datetime, timezone

from src.models.analysed_profile import AnalysedProfile
from src.models.common_ground import CommonGroundReport, TalkingPoint
from src.models.outreach_strategy import OutreachStrategy
from src.analysis.strategy_builder import StrategyBuilder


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
    career_summary="Satya Nadella is Chairman and CEO of Microsoft.",
    years_experience_approx=30,
    career_trajectory="Steady corporate climb",
    notable_employers=["Microsoft"],
    career_highlights=["Chairman and CEO of Microsoft since 2014"],
    has_corporate_background=True,
    has_technology_background=True,
    has_leadership_role=True,
    post_themes=["AI in enterprise", "Leadership and empowerment"],
    communication_tone="Thought leader",
    values_and_interests=["Empowerment", "Innovation"],
    target_audience_fit="strong",
    fit_rationale="High-net-worth C-suite executive.",
    wealth_signals=["Chairman and CEO of Microsoft"],
    model_used="gemini-2.5-flash-lite",
    data_completeness="rich",
)

SAMPLE_COMMON_GROUND = CommonGroundReport(
    profile_id="satyanadella",
    full_name="Satya Nadella",
    talking_points=[
        TalkingPoint(
            angle="Corporate career",
            detail="Both built long careers in large corporate organisations before leadership positions.",
            strength="moderate",
            source="career",
        ),
        TalkingPoint(
            angle="Empowerment values",
            detail="Nadella's mission of 'empowering every person' aligns with Shabab's wealth-building mission.",
            strength="moderate",
            source="values",
        ),
    ],
    strongest_hook="Satya's empowerment mission mirrors Shabab's goal of helping professionals build lasting wealth.",
    outreach_angle="fellow corporate professional",
    personalisation_score=3,
    things_to_avoid=[
        "Don't reference Microsoft's share price",
        "Don't mention property investment in first message",
        "Avoid tech jargon",
    ],
    model_used="gemini-2.5-flash-lite",
)

MOCK_STRATEGY_RESPONSE = {
    "message_type": "connection_request",
    "char_limit": 300,
    "tone": "admirer",
    "opening_move": "make_observation",
    "primary_hook": "Satya's consistent focus on empowering people through technology resonates with Shabab's own work helping professionals build financial independence.",
    "secondary_hook": "",
    "personalisation_element": "Satya's publicly stated mission to 'empower every person and organisation to achieve more'",
    "mention_property": False,
    "call_to_action": "connect_only",
    "things_to_include": [
        "Reference Satya's empowerment mission specifically",
        "Keep the tone genuine and non-transactional",
    ],
    "things_to_exclude": [
        "Don't reference Microsoft's share price or his personal wealth",
        "Don't mention property investment in the first message",
        "Avoid tech jargon or AI references",
        "Don't compliment his company size or market cap",
    ],
    "strategy_rationale": (
        "Satya Nadella is a mega-influencer with a public-figure LinkedIn presence, making genuine connection difficult. "
        "The personalisation score of 3/5 reflects moderate common ground — primarily a shared values alignment around empowerment. "
        "An admirer tone with a single values-based hook is more authentic than claiming peer status with a tech giant."
    ),
}


# ------------------------------------------------------------------ #
# Unit tests — no API key needed
# ------------------------------------------------------------------ #

class TestStrategyBuilderUnit:

    def _make_builder(self) -> StrategyBuilder:
        return StrategyBuilder(api_key=MOCK_API_KEY)

    def _mock_response(self, data: dict) -> MagicMock:
        response = MagicMock()
        response.text = json.dumps(data)
        return response

    def test_builder_requires_api_key(self):
        with pytest.raises(ValueError, match="GEMINI_API_KEY"):
            StrategyBuilder(api_key="")

    def test_builder_accepts_valid_key(self):
        builder = self._make_builder()
        assert builder.model == "gemini-2.5-flash-lite"

    def test_extract_json_plain(self):
        builder = self._make_builder()
        data = {"message_type": "connection_request", "tone": "admirer"}
        assert builder._extract_json(json.dumps(data)) == data

    def test_extract_json_with_fences(self):
        builder = self._make_builder()
        data = {"primary_hook": "Test hook"}
        assert builder._extract_json(f"```json\n{json.dumps(data)}\n```") == data

    def test_extract_json_raises_on_no_json(self):
        builder = self._make_builder()
        with pytest.raises(ValueError):
            builder._extract_json("I cannot help with that.")

    @pytest.mark.asyncio
    async def test_build_returns_outreach_strategy(self):
        builder = self._make_builder()
        builder._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_STRATEGY_RESPONSE)
        )
        result = await builder.build(SAMPLE_ANALYSED_PROFILE, SAMPLE_COMMON_GROUND)

        assert isinstance(result, OutreachStrategy)
        assert result.profile_id == "satyanadella"
        assert result.full_name == "Satya Nadella"

    @pytest.mark.asyncio
    async def test_build_populates_message_type(self):
        builder = self._make_builder()
        builder._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_STRATEGY_RESPONSE)
        )
        result = await builder.build(SAMPLE_ANALYSED_PROFILE, SAMPLE_COMMON_GROUND)

        assert result.message_type in {"connection_request", "inmail", "follow_up"}

    @pytest.mark.asyncio
    async def test_build_populates_tone(self):
        builder = self._make_builder()
        builder._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_STRATEGY_RESPONSE)
        )
        result = await builder.build(SAMPLE_ANALYSED_PROFILE, SAMPLE_COMMON_GROUND)

        assert result.tone in {"peer-to-peer", "admirer", "curious-follower"}

    @pytest.mark.asyncio
    async def test_build_populates_opening_move(self):
        builder = self._make_builder()
        builder._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_STRATEGY_RESPONSE)
        )
        result = await builder.build(SAMPLE_ANALYSED_PROFILE, SAMPLE_COMMON_GROUND)

        valid_moves = {
            "shared_background", "reference_their_content",
            "reference_achievement", "ask_question", "make_observation",
        }
        assert result.opening_move in valid_moves

    @pytest.mark.asyncio
    async def test_build_populates_primary_hook(self):
        builder = self._make_builder()
        builder._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_STRATEGY_RESPONSE)
        )
        result = await builder.build(SAMPLE_ANALYSED_PROFILE, SAMPLE_COMMON_GROUND)

        assert result.primary_hook != ""
        assert result.primary_hook != "[unavailable]"

    @pytest.mark.asyncio
    async def test_build_property_not_mentioned_by_default(self):
        builder = self._make_builder()
        builder._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_STRATEGY_RESPONSE)
        )
        result = await builder.build(SAMPLE_ANALYSED_PROFILE, SAMPLE_COMMON_GROUND)

        assert result.mention_property is False

    @pytest.mark.asyncio
    async def test_build_populates_call_to_action(self):
        builder = self._make_builder()
        builder._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_STRATEGY_RESPONSE)
        )
        result = await builder.build(SAMPLE_ANALYSED_PROFILE, SAMPLE_COMMON_GROUND)

        valid_ctas = {"connect_only", "ask_question", "invite_response", "soft_proposal"}
        assert result.call_to_action in valid_ctas

    @pytest.mark.asyncio
    async def test_build_populates_guardrails(self):
        builder = self._make_builder()
        builder._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_STRATEGY_RESPONSE)
        )
        result = await builder.build(SAMPLE_ANALYSED_PROFILE, SAMPLE_COMMON_GROUND)

        assert len(result.things_to_include) >= 1
        assert len(result.things_to_exclude) >= 1

    @pytest.mark.asyncio
    async def test_build_populates_rationale(self):
        builder = self._make_builder()
        builder._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_STRATEGY_RESPONSE)
        )
        result = await builder.build(SAMPLE_ANALYSED_PROFILE, SAMPLE_COMMON_GROUND)

        assert result.strategy_rationale != ""

    @pytest.mark.asyncio
    async def test_build_sets_metadata(self):
        builder = self._make_builder()
        builder._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_STRATEGY_RESPONSE)
        )
        before = datetime.now(timezone.utc)
        result = await builder.build(SAMPLE_ANALYSED_PROFILE, SAMPLE_COMMON_GROUND)
        after = datetime.now(timezone.utc)

        assert before <= result.generated_at <= after
        assert result.model_used == "gemini-2.5-flash-lite"

    @pytest.mark.asyncio
    async def test_build_handles_api_error_gracefully(self):
        builder = self._make_builder()
        builder._client.aio.models.generate_content = AsyncMock(
            side_effect=Exception("503 UNAVAILABLE: high demand")
        )
        result = await builder.build(SAMPLE_ANALYSED_PROFILE, SAMPLE_COMMON_GROUND)

        assert isinstance(result, OutreachStrategy)
        assert "API error" in result.strategy_rationale
        assert result.primary_hook == "[unavailable]"

    @pytest.mark.asyncio
    async def test_build_handles_invalid_json_gracefully(self):
        builder = self._make_builder()
        bad = MagicMock()
        bad.text = "Here is my recommended strategy: use a friendly tone..."
        builder._client.aio.models.generate_content = AsyncMock(return_value=bad)

        result = await builder.build(SAMPLE_ANALYSED_PROFILE, SAMPLE_COMMON_GROUND)

        assert isinstance(result, OutreachStrategy)
        assert "JSON parse error" in result.strategy_rationale

    @pytest.mark.asyncio
    async def test_build_result_serialises_to_json(self):
        builder = self._make_builder()
        builder._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_STRATEGY_RESPONSE)
        )
        result = await builder.build(SAMPLE_ANALYSED_PROFILE, SAMPLE_COMMON_GROUND)
        data = json.loads(result.model_dump_json(indent=2))

        assert data["profile_id"] == "satyanadella"
        assert isinstance(data["things_to_exclude"], list)
        assert isinstance(data["mention_property"], bool)

    @pytest.mark.asyncio
    async def test_connection_request_char_limit_is_300(self):
        builder = self._make_builder()
        builder._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_STRATEGY_RESPONSE)
        )
        result = await builder.build(SAMPLE_ANALYSED_PROFILE, SAMPLE_COMMON_GROUND)

        if result.message_type == "connection_request":
            assert result.char_limit == 300


# ------------------------------------------------------------------ #
# OutreachStrategy model tests
# ------------------------------------------------------------------ #

class TestOutreachStrategyModel:

    def test_defaults(self):
        s = OutreachStrategy(profile_id="test", full_name="Test User")
        assert s.message_type == "connection_request"
        assert s.char_limit == 300
        assert s.mention_property is False
        assert s.things_to_include == []
        assert s.things_to_exclude == []

    def test_construction(self):
        s = OutreachStrategy(
            profile_id="janesmith",
            full_name="Jane Smith",
            message_type="connection_request",
            char_limit=300,
            tone="peer-to-peer",
            opening_move="shared_background",
            primary_hook="Both Jane and Shabab have corporate finance backgrounds.",
            mention_property=False,
            call_to_action="connect_only",
            things_to_include=["Mention finance background"],
            things_to_exclude=["Don't pitch property"],
            strategy_rationale="Strong finance overlap — peer-to-peer tone is natural.",
        )
        assert s.tone == "peer-to-peer"
        assert s.mention_property is False
        assert len(s.things_to_exclude) == 1

    def test_serialisation_round_trip(self):
        s = OutreachStrategy(
            profile_id="abc123",
            full_name="Test Person",
            tone="admirer",
            primary_hook="Their empowerment mission is genuine.",
            strategy_rationale="Admirer tone suits thin common ground.",
        )
        data = json.loads(s.model_dump_json())
        s2 = OutreachStrategy(**data)
        assert s2.profile_id == "abc123"
        assert s2.tone == "admirer"
        assert s2.primary_hook == "Their empowerment mission is genuine."


# ------------------------------------------------------------------ #
# Integration tests — require GEMINI_API_KEY + Phase 2+3 outputs
# ------------------------------------------------------------------ #

@pytest.mark.integration
class TestStrategyBuilderIntegration:
    """Live tests — require GEMINI_API_KEY in .env and Phase 2+3 outputs."""

    @pytest.mark.asyncio
    async def test_build_real_strategy_nadella(self):
        from pathlib import Path
        from src.config.settings import settings

        if not settings.gemini_api_key:
            pytest.skip("GEMINI_API_KEY not set")

        analysed_path = Path("data/profiles/satyanadella_analysed.json")
        cg_path = Path("data/profiles/satyanadella_common_ground.json")

        if not analysed_path.exists():
            pytest.skip("satyanadella_analysed.json not found — run Phase 2 first")
        if not cg_path.exists():
            pytest.skip("satyanadella_common_ground.json not found — run Phase 3 first")

        analysed = AnalysedProfile(
            **json.loads(analysed_path.read_text(encoding="utf-8"))
        )
        common_ground = CommonGroundReport(
            **json.loads(cg_path.read_text(encoding="utf-8"))
        )

        builder = StrategyBuilder(
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
        )
        result = await builder.build(analysed, common_ground)

        assert isinstance(result, OutreachStrategy)
        assert result.full_name == "Satya Nadella"
        assert result.primary_hook != ""
        assert result.primary_hook != "[unavailable]"
        assert result.tone in {"peer-to-peer", "admirer", "curious-follower"}
        assert result.mention_property is False
        assert "error" not in result.strategy_rationale.lower()

        # Save output
        out_path = Path("data/profiles/satyanadella_strategy.json")
        out_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")
        print(f"\nSaved to {out_path}")
        print(f"Type: {result.message_type} | Tone: {result.tone} | CTA: {result.call_to_action}")
        print(f"Opening: {result.opening_move}")
        print(f"Hook: {result.primary_hook}")
        print(f"Personalisation element: {result.personalisation_element}")
        print(f"Rationale: {result.strategy_rationale}")
        if result.things_to_include:
            print("Include:")
            for t in result.things_to_include:
                print(f"  + {t}")
        if result.things_to_exclude:
            print("Exclude:")
            for t in result.things_to_exclude:
                print(f"  - {t}")
