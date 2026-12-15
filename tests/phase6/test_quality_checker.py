"""
Phase 6 — Quality Checker tests.

Unit tests mock the Gemini API — no real API key needed.
Integration test requires GEMINI_API_KEY and Phase 5 output for Satya Nadella.

Run unit tests:       pytest tests/phase6/ -m "not integration" -v
Run all (live Gemini): pytest tests/phase6/ -v
"""
import json
import pytest
from unittest.mock import AsyncMock, MagicMock
from datetime import datetime, timezone

from src.models.outreach_strategy import OutreachStrategy
from src.models.generated_message import GeneratedMessage
from src.models.quality_report import QualityReport
from src.quality.quality_checker import QualityChecker


# ------------------------------------------------------------------ #
# Shared fixtures
# ------------------------------------------------------------------ #

MOCK_API_KEY = "test-gemini-key-not-real"

SAMPLE_STRATEGY = OutreachStrategy(
    profile_id="satyanadella",
    full_name="Satya Nadella",
    message_type="connection_request",
    char_limit=300,
    tone="admirer",
    opening_move="make_observation",
    primary_hook="Satya's consistent focus on empowering people through technology resonates with Shabab's work helping professionals build financial independence.",
    secondary_hook="",
    personalisation_element="Satya's publicly stated mission to 'empower every person and organisation to achieve more'",
    mention_property=False,
    call_to_action="connect_only",
    things_to_include=["Reference Satya's empowerment mission specifically"],
    things_to_exclude=[
        "Don't mention property investment",
        "Don't reference Microsoft's share price",
        "Avoid tech jargon",
    ],
    strategy_rationale="Admirer tone suits thin common ground with a values-based hook.",
)

SAMPLE_MESSAGE = GeneratedMessage(
    profile_id="satyanadella",
    full_name="Satya Nadella",
    message_type="connection_request",
    message_text=(
        "Your mission to empower every person and organization to achieve more "
        "deeply resonates with my own professional drive. Would love to connect."
    ),
    char_count=140,
    char_limit=300,
    within_limit=True,
    confidence_note="Leads with the empowerment hook as instructed.",
)

MOCK_PASS_RESPONSE = {
    "passed": True,
    "overall_score": 8,
    "spam_score": 9,
    "personalisation_score": 7,
    "tone_score": 8,
    "natural_flow_score": 8,
    "grammar_score": 10,
    "has_common_ground_mention": True,
    "has_soft_intro": True,
    "no_hard_sell": True,
    "issues": [],
    "suggestions": ["Could reference a specific post for stronger personalisation."],
    "reviewer_note": "Strong execution. Admirer tone lands well and the hook is specific.",
}

MOCK_FAIL_RESPONSE = {
    "passed": False,
    "overall_score": 5,
    "spam_score": 5,
    "personalisation_score": 4,
    "tone_score": 7,
    "natural_flow_score": 5,
    "grammar_score": 9,
    "has_common_ground_mention": False,
    "has_soft_intro": False,
    "no_hard_sell": True,
    "issues": [
        "Opens with 'Your mission to empower' which is vague and could apply to any CEO.",
        "No reference to any specific thing the target said or wrote.",
    ],
    "suggestions": ["Reference a specific post or achievement to lift personalisation."],
    "reviewer_note": "Fails on personalisation — reads like it could go to any tech leader.",
}

MOCK_REWRITE_RESPONSE = {
    "message_text": (
        "Your focus on the empowerment mission stood out in your Azure keynote. "
        "It's a philosophy I recognise from my own work helping professionals build financial independence. "
        "Would love to connect."
    ),
    "rewrite_note": "Added reference to the Azure keynote to anchor personalisation on a specific event.",
}

MOCK_PASS_AFTER_REWRITE = {
    "passed": True,
    "overall_score": 8,
    "spam_score": 8,
    "personalisation_score": 8,
    "tone_score": 8,
    "natural_flow_score": 7,
    "grammar_score": 10,
    "has_common_ground_mention": True,
    "has_soft_intro": True,
    "no_hard_sell": True,
    "issues": [],
    "suggestions": [],
    "reviewer_note": "Rewrite successfully addressed the personalisation gap.",
}


# ------------------------------------------------------------------ #
# Unit tests — no API key needed
# ------------------------------------------------------------------ #

class TestQualityCheckerUnit:

    def _make_checker(self) -> QualityChecker:
        return QualityChecker(api_key=MOCK_API_KEY)

    def _mock_response(self, data: dict) -> MagicMock:
        response = MagicMock()
        response.text = json.dumps(data)
        return response

    def test_checker_requires_api_key(self):
        with pytest.raises(ValueError, match="GEMINI_API_KEY"):
            QualityChecker(api_key="")

    def test_checker_accepts_valid_key(self):
        checker = self._make_checker()
        assert checker.model == "gemini-2.5-flash-lite"

    def test_extract_json_plain(self):
        checker = self._make_checker()
        data = {"passed": True, "overall_score": 8}
        assert checker._extract_json(json.dumps(data)) == data

    def test_extract_json_with_fences(self):
        checker = self._make_checker()
        data = {"passed": False, "overall_score": 4}
        assert checker._extract_json(f"```json\n{json.dumps(data)}\n```") == data

    def test_extract_json_raises_on_no_json(self):
        checker = self._make_checker()
        with pytest.raises(ValueError):
            checker._extract_json("Here is my review of the message.")

    @pytest.mark.asyncio
    async def test_check_returns_quality_report(self):
        checker = self._make_checker()
        checker._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_PASS_RESPONSE)
        )
        result = await checker.check(SAMPLE_MESSAGE, SAMPLE_STRATEGY)

        assert isinstance(result, QualityReport)
        assert result.profile_id == "satyanadella"
        assert result.full_name == "Satya Nadella"

    @pytest.mark.asyncio
    async def test_check_pass_scenario(self):
        checker = self._make_checker()
        checker._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_PASS_RESPONSE)
        )
        result = await checker.check(SAMPLE_MESSAGE, SAMPLE_STRATEGY)

        assert result.passed is True
        assert result.overall_score == 8

    @pytest.mark.asyncio
    async def test_check_populates_all_scores(self):
        checker = self._make_checker()
        checker._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_PASS_RESPONSE)
        )
        result = await checker.check(SAMPLE_MESSAGE, SAMPLE_STRATEGY)

        assert result.spam_score == 9
        assert result.personalisation_score == 7
        assert result.tone_score == 8
        assert result.natural_flow_score == 8
        assert result.grammar_score == 10

    @pytest.mark.asyncio
    async def test_check_populates_boolean_checks(self):
        checker = self._make_checker()
        checker._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_PASS_RESPONSE)
        )
        result = await checker.check(SAMPLE_MESSAGE, SAMPLE_STRATEGY)

        assert result.has_common_ground_mention is True
        assert result.has_soft_intro is True
        assert result.no_hard_sell is True

    @pytest.mark.asyncio
    async def test_check_preserves_message_text(self):
        checker = self._make_checker()
        checker._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_PASS_RESPONSE)
        )
        result = await checker.check(SAMPLE_MESSAGE, SAMPLE_STRATEGY)

        assert result.message_text == SAMPLE_MESSAGE.message_text

    @pytest.mark.asyncio
    async def test_check_populates_issues_on_fail(self):
        checker = self._make_checker()
        checker._client.aio.models.generate_content = AsyncMock(
            side_effect=[
                self._mock_response(MOCK_FAIL_RESPONSE),
                self._mock_response(MOCK_REWRITE_RESPONSE),
                self._mock_response(MOCK_PASS_AFTER_REWRITE),
            ]
        )
        # First call returns fail with issues — check those issues were acted on
        # (rewrite was triggered, so rewrite_count > 0)
        result = await checker.check(SAMPLE_MESSAGE, SAMPLE_STRATEGY)
        assert result.rewrite_count >= 1

    @pytest.mark.asyncio
    async def test_check_populates_reviewer_note(self):
        checker = self._make_checker()
        checker._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_PASS_RESPONSE)
        )
        result = await checker.check(SAMPLE_MESSAGE, SAMPLE_STRATEGY)

        assert result.reviewer_note != ""

    @pytest.mark.asyncio
    async def test_check_fail_triggers_rewrite_then_pass(self):
        checker = self._make_checker()
        checker._client.aio.models.generate_content = AsyncMock(
            side_effect=[
                self._mock_response(MOCK_FAIL_RESPONSE),    # review 1 → fail
                self._mock_response(MOCK_REWRITE_RESPONSE), # rewrite 1
                self._mock_response(MOCK_PASS_AFTER_REWRITE), # review 2 → pass
            ]
        )
        result = await checker.check(SAMPLE_MESSAGE, SAMPLE_STRATEGY)

        assert checker._client.aio.models.generate_content.call_count == 3
        assert result.passed is True
        assert result.rewrite_count == 1

    @pytest.mark.asyncio
    async def test_check_rewrite_updates_message_text(self):
        checker = self._make_checker()
        checker._client.aio.models.generate_content = AsyncMock(
            side_effect=[
                self._mock_response(MOCK_FAIL_RESPONSE),
                self._mock_response(MOCK_REWRITE_RESPONSE),
                self._mock_response(MOCK_PASS_AFTER_REWRITE),
            ]
        )
        result = await checker.check(SAMPLE_MESSAGE, SAMPLE_STRATEGY)

        assert result.message_text == MOCK_REWRITE_RESPONSE["message_text"]

    @pytest.mark.asyncio
    async def test_check_fail_all_rewrites_still_returns_report(self):
        checker = self._make_checker()
        checker._client.aio.models.generate_content = AsyncMock(
            side_effect=[
                self._mock_response(MOCK_FAIL_RESPONSE),    # review 1 → fail
                self._mock_response(MOCK_REWRITE_RESPONSE), # rewrite 1
                self._mock_response(MOCK_FAIL_RESPONSE),    # review 2 → fail
                self._mock_response(MOCK_REWRITE_RESPONSE), # rewrite 2
                self._mock_response(MOCK_FAIL_RESPONSE),    # review 3 → fail (max)
            ]
        )
        result = await checker.check(SAMPLE_MESSAGE, SAMPLE_STRATEGY)

        assert isinstance(result, QualityReport)
        assert result.passed is False
        assert result.rewrite_count == 2

    @pytest.mark.asyncio
    async def test_check_char_limit_breach_overrides_pass(self):
        checker = self._make_checker()
        over_limit_message = SAMPLE_MESSAGE.model_copy(
            update={
                "message_text": "x" * 350,
                "char_count": 350,
                "within_limit": False,
            }
        )
        # Rewrites also return over-limit messages — char breach persists all three reviews
        overlong_rewrite = {
            "message_text": "y" * 310,  # still over 300
            "rewrite_note": "Could not shorten further.",
        }
        # Gemini says pass for every review, but char limit overrides to fail each time
        checker._client.aio.models.generate_content = AsyncMock(
            side_effect=[
                self._mock_response(MOCK_PASS_RESPONSE),  # review 1 → Gemini says pass
                self._mock_response(overlong_rewrite),     # rewrite 1 → still >300
                self._mock_response(MOCK_PASS_RESPONSE),  # review 2 → Gemini says pass
                self._mock_response(overlong_rewrite),     # rewrite 2 → still >300
                self._mock_response(MOCK_PASS_RESPONSE),  # review 3 (final) → Gemini says pass
            ]
        )
        result = await checker.check(over_limit_message, SAMPLE_STRATEGY)

        # Char limit breach must appear in issues and final verdict must be fail
        assert any("limit" in issue.lower() for issue in result.issues)
        assert result.passed is False

    @pytest.mark.asyncio
    async def test_check_handles_api_error_gracefully(self):
        checker = self._make_checker()
        checker._client.aio.models.generate_content = AsyncMock(
            side_effect=Exception("503 UNAVAILABLE: high demand")
        )
        result = await checker.check(SAMPLE_MESSAGE, SAMPLE_STRATEGY)

        assert isinstance(result, QualityReport)
        assert result.passed is False
        assert "API error" in result.reviewer_note

    @pytest.mark.asyncio
    async def test_check_handles_invalid_json_gracefully(self):
        checker = self._make_checker()
        bad = MagicMock()
        bad.text = "Sure! Here is my review: overall score 7, looks good to me."
        checker._client.aio.models.generate_content = AsyncMock(return_value=bad)

        result = await checker.check(SAMPLE_MESSAGE, SAMPLE_STRATEGY)

        assert isinstance(result, QualityReport)
        assert result.passed is False
        assert "JSON parse error" in result.reviewer_note

    @pytest.mark.asyncio
    async def test_check_sets_metadata(self):
        checker = self._make_checker()
        checker._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_PASS_RESPONSE)
        )
        before = datetime.now(timezone.utc)
        result = await checker.check(SAMPLE_MESSAGE, SAMPLE_STRATEGY)
        after = datetime.now(timezone.utc)

        assert before <= result.checked_at <= after
        assert result.model_used == "gemini-2.5-flash-lite"

    @pytest.mark.asyncio
    async def test_check_result_serialises_to_json(self):
        checker = self._make_checker()
        checker._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_PASS_RESPONSE)
        )
        result = await checker.check(SAMPLE_MESSAGE, SAMPLE_STRATEGY)
        data = json.loads(result.model_dump_json(indent=2))

        assert data["profile_id"] == "satyanadella"
        assert isinstance(data["overall_score"], int)
        assert isinstance(data["passed"], bool)
        assert isinstance(data["issues"], list)
        assert isinstance(data["suggestions"], list)

    @pytest.mark.asyncio
    async def test_check_message_type_preserved(self):
        checker = self._make_checker()
        checker._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_PASS_RESPONSE)
        )
        result = await checker.check(SAMPLE_MESSAGE, SAMPLE_STRATEGY)

        assert result.message_type == "connection_request"

    @pytest.mark.asyncio
    async def test_check_no_hard_sell_false_in_review_forces_fail(self):
        checker = self._make_checker()
        hard_sell_response = MOCK_PASS_RESPONSE.copy()
        hard_sell_response["no_hard_sell"] = False
        hard_sell_response["passed"] = False  # Gemini should also set this, but test the field

        checker._client.aio.models.generate_content = AsyncMock(
            side_effect=[
                self._mock_response(hard_sell_response),
                self._mock_response(MOCK_REWRITE_RESPONSE),
                self._mock_response(hard_sell_response),
                self._mock_response(MOCK_REWRITE_RESPONSE),
                self._mock_response(hard_sell_response),
            ]
        )
        result = await checker.check(SAMPLE_MESSAGE, SAMPLE_STRATEGY)

        assert result.no_hard_sell is False
        assert result.passed is False


# ------------------------------------------------------------------ #
# QualityReport model tests
# ------------------------------------------------------------------ #

class TestQualityReportModel:

    def test_defaults(self):
        r = QualityReport(profile_id="test", full_name="Test User")
        assert r.passed is False
        assert r.overall_score == 0
        assert r.rewrite_count == 0
        assert r.issues == []
        assert r.suggestions == []
        assert r.no_hard_sell is True

    def test_construction(self):
        r = QualityReport(
            profile_id="janesmith",
            full_name="Jane Smith",
            message_type="connection_request",
            message_text="Your work in finance is genuinely interesting. Would love to connect.",
            passed=True,
            overall_score=8,
            spam_score=9,
            personalisation_score=8,
            tone_score=8,
            natural_flow_score=9,
            grammar_score=10,
            has_common_ground_mention=True,
            has_soft_intro=True,
            no_hard_sell=True,
            issues=[],
            suggestions=["Could be slightly more specific."],
            reviewer_note="Clean execution of the shared_background hook.",
        )
        assert r.profile_id == "janesmith"
        assert r.passed is True
        assert r.overall_score == 8

    def test_serialisation_round_trip(self):
        r = QualityReport(
            profile_id="abc123",
            full_name="Test Person",
            message_text="Short test message.",
            passed=True,
            overall_score=9,
            reviewer_note="Excellent.",
        )
        data = json.loads(r.model_dump_json())
        r2 = QualityReport(**data)
        assert r2.profile_id == "abc123"
        assert r2.passed is True
        assert r2.overall_score == 9

    def test_passed_false_by_default(self):
        r = QualityReport(profile_id="x", full_name="X")
        assert r.passed is False


# ------------------------------------------------------------------ #
# Integration tests — require GEMINI_API_KEY + Phase 5 output
# ------------------------------------------------------------------ #

@pytest.mark.integration
class TestQualityCheckerIntegration:
    """Live tests — require GEMINI_API_KEY in .env and Phase 5 output for Satya Nadella."""

    @pytest.mark.asyncio
    async def test_check_real_message_nadella(self):
        from pathlib import Path
        from src.config.settings import settings

        if not settings.gemini_api_key:
            pytest.skip("GEMINI_API_KEY not set")

        message_path = Path("data/profiles/satyanadella_message.json")
        strategy_path = Path("data/profiles/satyanadella_strategy.json")

        if not message_path.exists():
            pytest.skip("satyanadella_message.json not found — run Phase 5 first")
        if not strategy_path.exists():
            pytest.skip("satyanadella_strategy.json not found — run Phase 4 first")

        message = GeneratedMessage(
            **json.loads(message_path.read_text(encoding="utf-8"))
        )
        strategy = OutreachStrategy(
            **json.loads(strategy_path.read_text(encoding="utf-8"))
        )

        checker = QualityChecker(
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
        )
        result = await checker.check(message, strategy)

        assert isinstance(result, QualityReport)
        assert result.full_name == "Satya Nadella"
        assert result.message_text != ""
        assert 0 <= result.overall_score <= 10
        assert isinstance(result.passed, bool)
        assert isinstance(result.issues, list)
        assert result.model_used == settings.gemini_model

        # Save output
        out_path = Path("data/profiles/satyanadella_quality.json")
        out_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")
        print(f"\nSaved to {out_path}")
        print(f"Passed: {result.passed} | Score: {result.overall_score}/10 | Rewrites: {result.rewrite_count}")
        print(f"Spam: {result.spam_score} | Personal: {result.personalisation_score} | Tone: {result.tone_score}")
        print(f"Flow: {result.natural_flow_score} | Grammar: {result.grammar_score}")
        if result.issues:
            print(f"Issues: {result.issues}")
        print(f"Note: {result.reviewer_note}")
        print(f"\nFinal message:\n{result.message_text}")
