"""
Phase 5 — Message Writer tests.

Unit tests mock the Gemini API — no real API key needed.
Integration test requires GEMINI_API_KEY and Phase 4 output for Satya Nadella.

Run unit tests:       pytest tests/phase5/ -m "not integration" -v
Run all (live Gemini): pytest tests/phase5/ -v
"""
import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timezone

from src.models.outreach_strategy import OutreachStrategy
from src.models.customer_profile import WritingStyle
from src.models.generated_message import GeneratedMessage
from src.writer.message_writer import MessageWriter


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

SAMPLE_WRITING_STYLE = WritingStyle(
    tone="conversational and direct",
    avg_post_length="short (<80 words)",
    uses_emojis=False,
    uses_hashtags=False,
    uses_bullet_points=False,
    uses_questions=True,
    opening_patterns=["Starts with a bold statement", "Opens with a personal anecdote"],
    closing_patterns=["Ends with a question"],
    vocabulary_level="plain english",
    example_phrases=[
        "Real wealth is built quietly",
        "Most professionals leave money on the table",
    ],
    style_summary="Direct and unpretentious. Talks like a person, not a brand.",
    model_used="gemini-2.5-flash-lite",
)

MOCK_MESSAGE_RESPONSE = {
    "message_text": (
        "Your mission to empower every person resonates deeply. "
        "I'm building something in a similar space — helping professionals "
        "turn their income into lasting wealth. Would love to connect."
    ),
    "confidence_note": (
        "Leads with the empowerment hook as instructed. Tone is admirer without fawning. "
        "No property mention. Well within 300 chars."
    ),
}

MOCK_OVERLONG_RESPONSE = {
    "message_text": (
        "Your consistent mission to empower every person and organisation to achieve more "
        "has always struck me as genuinely rare in the corporate world. I'm on a similar "
        "path — helping Australian professionals turn years of hard-earned income into "
        "lasting, compounding wealth. Would love to connect and share ideas."
    ),
    "confidence_note": "Used empowerment hook. Slightly long — may need trimming.",
}

MOCK_REWRITE_RESPONSE = {
    "message_text": (
        "Your mission to empower every person is rare at your level. "
        "I'm on a similar path helping professionals build lasting wealth. "
        "Would love to connect."
    ),
    "confidence_note": "Trimmed to fit 300 chars. Core hook preserved.",
}


# ------------------------------------------------------------------ #
# Unit tests — no API key needed
# ------------------------------------------------------------------ #

class TestMessageWriterUnit:

    def _make_writer(self) -> MessageWriter:
        return MessageWriter(api_key=MOCK_API_KEY)

    def _mock_response(self, data: dict) -> MagicMock:
        response = MagicMock()
        response.text = json.dumps(data)
        return response

    def test_writer_requires_api_key(self):
        with pytest.raises(ValueError, match="GEMINI_API_KEY"):
            MessageWriter(api_key="")

    def test_writer_accepts_valid_key(self):
        writer = self._make_writer()
        assert writer.model == "gemini-2.5-flash-lite"

    def test_extract_json_plain(self):
        writer = self._make_writer()
        data = {"message_text": "Hello there.", "confidence_note": "Good."}
        assert writer._extract_json(json.dumps(data)) == data

    def test_extract_json_with_fences(self):
        writer = self._make_writer()
        data = {"message_text": "Hello.", "confidence_note": "Fine."}
        assert writer._extract_json(f"```json\n{json.dumps(data)}\n```") == data

    def test_extract_json_raises_on_no_json(self):
        writer = self._make_writer()
        with pytest.raises(ValueError):
            writer._extract_json("Here is a lovely message for you.")

    @pytest.mark.asyncio
    async def test_write_returns_generated_message(self):
        writer = self._make_writer()
        writer._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_MESSAGE_RESPONSE)
        )
        result = await writer.write(SAMPLE_STRATEGY)

        assert isinstance(result, GeneratedMessage)
        assert result.profile_id == "satyanadella"
        assert result.full_name == "Satya Nadella"

    @pytest.mark.asyncio
    async def test_write_populates_message_text(self):
        writer = self._make_writer()
        writer._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_MESSAGE_RESPONSE)
        )
        result = await writer.write(SAMPLE_STRATEGY)

        assert result.message_text != ""
        assert result.message_text != "[message unavailable]"

    @pytest.mark.asyncio
    async def test_write_char_count_matches_message_text(self):
        writer = self._make_writer()
        writer._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_MESSAGE_RESPONSE)
        )
        result = await writer.write(SAMPLE_STRATEGY)

        assert result.char_count == len(result.message_text)

    @pytest.mark.asyncio
    async def test_write_connection_request_within_limit(self):
        writer = self._make_writer()
        writer._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_MESSAGE_RESPONSE)
        )
        result = await writer.write(SAMPLE_STRATEGY)

        assert result.char_limit == 300
        assert result.within_limit is True
        assert result.char_count <= 300

    @pytest.mark.asyncio
    async def test_write_sets_message_type(self):
        writer = self._make_writer()
        writer._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_MESSAGE_RESPONSE)
        )
        result = await writer.write(SAMPLE_STRATEGY)

        assert result.message_type == "connection_request"

    @pytest.mark.asyncio
    async def test_write_sets_metadata(self):
        writer = self._make_writer()
        writer._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_MESSAGE_RESPONSE)
        )
        before = datetime.now(timezone.utc)
        result = await writer.write(SAMPLE_STRATEGY)
        after = datetime.now(timezone.utc)

        assert before <= result.generated_at <= after
        assert result.model_used == "gemini-2.5-flash-lite"

    @pytest.mark.asyncio
    async def test_write_populates_confidence_note(self):
        writer = self._make_writer()
        writer._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_MESSAGE_RESPONSE)
        )
        result = await writer.write(SAMPLE_STRATEGY)

        assert result.confidence_note != ""

    @pytest.mark.asyncio
    async def test_write_accepts_writing_style(self):
        writer = self._make_writer()
        writer._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_MESSAGE_RESPONSE)
        )
        result = await writer.write(SAMPLE_STRATEGY, writing_style=SAMPLE_WRITING_STYLE)

        assert isinstance(result, GeneratedMessage)
        assert result.message_text != ""

    @pytest.mark.asyncio
    async def test_write_over_limit_triggers_rewrite(self):
        writer = self._make_writer()
        writer._client.aio.models.generate_content = AsyncMock(
            side_effect=[
                self._mock_response(MOCK_OVERLONG_RESPONSE),
                self._mock_response(MOCK_REWRITE_RESPONSE),
            ]
        )
        result = await writer.write(SAMPLE_STRATEGY)

        # Should have called Gemini twice (1 initial + 1 rewrite)
        assert writer._client.aio.models.generate_content.call_count == 2
        assert result.char_count <= 300
        assert result.within_limit is True

    @pytest.mark.asyncio
    async def test_write_handles_api_error_gracefully(self):
        writer = self._make_writer()
        writer._client.aio.models.generate_content = AsyncMock(
            side_effect=Exception("503 UNAVAILABLE: high demand")
        )
        result = await writer.write(SAMPLE_STRATEGY)

        assert isinstance(result, GeneratedMessage)
        assert result.message_text == "[message unavailable]"
        assert "API error" in result.confidence_note
        assert result.within_limit is False

    @pytest.mark.asyncio
    async def test_write_handles_invalid_json_gracefully(self):
        writer = self._make_writer()
        bad = MagicMock()
        bad.text = "Sure! Here is a great message for you: Hi Satya..."
        writer._client.aio.models.generate_content = AsyncMock(return_value=bad)

        result = await writer.write(SAMPLE_STRATEGY)

        assert isinstance(result, GeneratedMessage)
        assert result.message_text == "[message unavailable]"
        assert "JSON parse error" in result.confidence_note

    @pytest.mark.asyncio
    async def test_write_result_serialises_to_json(self):
        writer = self._make_writer()
        writer._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_MESSAGE_RESPONSE)
        )
        result = await writer.write(SAMPLE_STRATEGY)
        data = json.loads(result.model_dump_json(indent=2))

        assert data["profile_id"] == "satyanadella"
        assert isinstance(data["char_count"], int)
        assert isinstance(data["within_limit"], bool)
        assert isinstance(data["message_text"], str)

    @pytest.mark.asyncio
    async def test_inmail_has_no_char_limit(self):
        writer = self._make_writer()
        inmail_strategy = SAMPLE_STRATEGY.model_copy(
            update={"message_type": "inmail", "char_limit": None}
        )
        writer._client.aio.models.generate_content = AsyncMock(
            return_value=self._mock_response(MOCK_MESSAGE_RESPONSE)
        )
        result = await writer.write(inmail_strategy)

        assert result.char_limit is None
        assert result.within_limit is True


# ------------------------------------------------------------------ #
# GeneratedMessage model tests
# ------------------------------------------------------------------ #

class TestGeneratedMessageModel:

    def test_defaults(self):
        m = GeneratedMessage(profile_id="test", full_name="Test User")
        assert m.message_type == "connection_request"
        assert m.char_limit == 300
        assert m.char_count == 0
        assert m.within_limit is True
        assert m.message_text == ""

    def test_construction(self):
        m = GeneratedMessage(
            profile_id="janesmith",
            full_name="Jane Smith",
            message_type="connection_request",
            message_text="Your work in finance is genuinely interesting. Would love to connect.",
            char_count=68,
            char_limit=300,
            within_limit=True,
            confidence_note="Clean execution of the shared_background hook.",
        )
        assert m.profile_id == "janesmith"
        assert m.char_count == 68
        assert m.within_limit is True

    def test_serialisation_round_trip(self):
        m = GeneratedMessage(
            profile_id="abc123",
            full_name="Test Person",
            message_text="Short test message.",
            char_count=19,
            within_limit=True,
            confidence_note="Good.",
        )
        data = json.loads(m.model_dump_json())
        m2 = GeneratedMessage(**data)
        assert m2.profile_id == "abc123"
        assert m2.message_text == "Short test message."
        assert m2.char_count == 19

    def test_within_limit_can_be_false(self):
        m = GeneratedMessage(
            profile_id="test",
            full_name="Test",
            message_text="x" * 350,
            char_count=350,
            char_limit=300,
            within_limit=False,
        )
        assert m.within_limit is False
        assert m.char_count == 350


# ------------------------------------------------------------------ #
# Integration tests — require GEMINI_API_KEY + Phase 4 output
# ------------------------------------------------------------------ #

@pytest.mark.integration
class TestMessageWriterIntegration:
    """Live tests — require GEMINI_API_KEY in .env and Phase 4 output for Satya Nadella."""

    @pytest.mark.asyncio
    async def test_write_real_message_nadella(self):
        from pathlib import Path
        from src.config.settings import settings

        if not settings.gemini_api_key:
            pytest.skip("GEMINI_API_KEY not set")

        strategy_path = Path("data/profiles/satyanadella_strategy.json")
        if not strategy_path.exists():
            pytest.skip("satyanadella_strategy.json not found — run Phase 4 first")

        strategy = OutreachStrategy(
            **json.loads(strategy_path.read_text(encoding="utf-8"))
        )

        # Load writing style if available
        writing_style: WritingStyle | None = None
        customer_path = Path("data/customer_profile.json")
        if customer_path.exists():
            from src.models.customer_profile import CustomerProfile
            customer = CustomerProfile(
                **json.loads(customer_path.read_text(encoding="utf-8"))
            )
            writing_style = customer.writing_style

        writer = MessageWriter(
            api_key=settings.gemini_api_key,
            model=settings.gemini_model,
        )
        result = await writer.write(strategy, writing_style=writing_style)

        assert isinstance(result, GeneratedMessage)
        assert result.full_name == "Satya Nadella"
        assert result.message_text != ""
        assert result.message_text != "[message unavailable]"
        assert result.char_count == len(result.message_text)
        assert result.within_limit is True, (
            f"Message is {result.char_count} chars but limit is {result.char_limit}"
        )
        # Hard safety: connection request must be under 300 chars
        if result.message_type == "connection_request":
            assert result.char_count <= 300, (
                f"Connection request MUST be ≤300 chars. Got {result.char_count}."
            )

        # Save output
        out_path = Path("data/profiles/satyanadella_message.json")
        out_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")
        print(f"\nSaved to {out_path}")
        print(f"Type: {result.message_type} | {result.char_count} chars | within_limit={result.within_limit}")
        print(f"\nMessage:\n{result.message_text}")
        print(f"\nConfidence note: {result.confidence_note}")
