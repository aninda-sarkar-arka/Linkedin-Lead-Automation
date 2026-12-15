"""
Phase 7 — Message Sender tests.

Unit tests mock the individual browser methods on MessageSender — no real
Playwright page or LinkedIn session needed.
Integration test requires a live browser session and a valid LinkedIn account.

Run unit tests:   pytest tests/phase7/ -m "not integration" -v
Run all:          pytest tests/phase7/ -v
"""
import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timezone

from src.models.quality_report import QualityReport
from src.models.send_result import SendResult
from src.browser.message_sender import MessageSender


# ------------------------------------------------------------------ #
# Shared fixtures
# ------------------------------------------------------------------ #

SAMPLE_QUALITY_PASSED = QualityReport(
    profile_id="satyanadella",
    full_name="Satya Nadella",
    message_type="connection_request",
    message_text=(
        "Your focus on the empowerment mission stood out in your Azure keynote. "
        "It's a philosophy I recognise from my own work helping professionals "
        "build financial independence. Would love to connect."
    ),
    passed=True,
    overall_score=8,
    spam_score=9,
    personalisation_score=8,
    tone_score=8,
    natural_flow_score=8,
    grammar_score=10,
    has_common_ground_mention=True,
    has_soft_intro=True,
    no_hard_sell=True,
    issues=[],
    reviewer_note="Strong execution. Admirer tone lands well.",
)

SAMPLE_QUALITY_FAILED = SAMPLE_QUALITY_PASSED.model_copy(
    update={
        "passed": False,
        "overall_score": 5,
        "spam_score": 4,
        "issues": ["Opens with 'Your mission to empower' which is vague."],
        "reviewer_note": "Fails on personalisation.",
    }
)

PROFILE_URL = "https://www.linkedin.com/in/satyanadella/"


def _make_sender() -> MessageSender:
    return MessageSender(page=MagicMock())


def _auto_send(quality: QualityReport):
    async def _func(q):
        return "send"
    return _func(quality)


def _approval(decision: str):
    """Returns an _approval_func coroutine that returns the given decision."""
    async def _func(quality):
        return decision
    return _func


# ------------------------------------------------------------------ #
# Unit tests — no browser needed
# ------------------------------------------------------------------ #

class TestMessageSenderUnit:

    def test_sender_stores_page(self):
        page = MagicMock()
        sender = MessageSender(page=page)
        assert sender._page is page

    @pytest.mark.asyncio
    async def test_send_navigation_failed_returns_failed(self):
        sender = _make_sender()
        sender._navigate_to_profile = AsyncMock(return_value=False)

        result = await sender.send(SAMPLE_QUALITY_PASSED, PROFILE_URL)

        assert result.action == "failed"
        assert "Navigation" in result.reason

    @pytest.mark.asyncio
    async def test_send_already_connected_returns_skipped(self):
        sender = _make_sender()
        sender._navigate_to_profile = AsyncMock(return_value=True)
        sender._find_connect_button = AsyncMock(return_value="connected")

        result = await sender.send(SAMPLE_QUALITY_PASSED, PROFILE_URL)

        assert result.action == "skipped"
        assert "connected" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_send_pending_invite_returns_skipped(self):
        sender = _make_sender()
        sender._navigate_to_profile = AsyncMock(return_value=True)
        sender._find_connect_button = AsyncMock(return_value="pending")

        result = await sender.send(SAMPLE_QUALITY_PASSED, PROFILE_URL)

        assert result.action == "skipped"
        assert "pending" in result.reason.lower()

    @pytest.mark.asyncio
    async def test_send_connect_not_found_returns_failed(self):
        sender = _make_sender()
        sender._navigate_to_profile = AsyncMock(return_value=True)
        sender._find_connect_button = AsyncMock(return_value="not_found")

        result = await sender.send(SAMPLE_QUALITY_PASSED, PROFILE_URL)

        assert result.action == "failed"
        assert "Connect button not found" in result.reason

    @pytest.mark.asyncio
    async def test_send_add_note_not_found_returns_failed(self):
        sender = _make_sender()
        sender._navigate_to_profile = AsyncMock(return_value=True)
        sender._find_connect_button = AsyncMock(return_value="found")
        sender._handle_how_do_you_know = AsyncMock(return_value=False)
        sender._click_add_note = AsyncMock(return_value=False)
        sender._close_modal = AsyncMock()

        result = await sender.send(SAMPLE_QUALITY_PASSED, PROFILE_URL)

        assert result.action == "failed"
        assert "Add a note" in result.reason
        sender._close_modal.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_send_fill_message_failed_returns_failed(self):
        sender = _make_sender()
        sender._navigate_to_profile = AsyncMock(return_value=True)
        sender._find_connect_button = AsyncMock(return_value="found")
        sender._handle_how_do_you_know = AsyncMock(return_value=False)
        sender._click_add_note = AsyncMock(return_value=True)
        sender._fill_message = AsyncMock(return_value=False)
        sender._close_modal = AsyncMock()

        result = await sender.send(SAMPLE_QUALITY_PASSED, PROFILE_URL)

        assert result.action == "failed"
        assert "textarea" in result.reason.lower()
        sender._close_modal.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_send_user_cancels_returns_cancelled(self):
        sender = _make_sender()
        sender._navigate_to_profile = AsyncMock(return_value=True)
        sender._find_connect_button = AsyncMock(return_value="found")
        sender._handle_how_do_you_know = AsyncMock(return_value=False)
        sender._click_add_note = AsyncMock(return_value=True)
        sender._fill_message = AsyncMock(return_value=True)
        sender._close_modal = AsyncMock()

        result = await sender.send(
            SAMPLE_QUALITY_PASSED,
            PROFILE_URL,
            _approval_func=_approval("cancel"),
        )

        assert result.action == "cancelled"
        sender._close_modal.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_send_user_skips_returns_skipped(self):
        sender = _make_sender()
        sender._navigate_to_profile = AsyncMock(return_value=True)
        sender._find_connect_button = AsyncMock(return_value="found")
        sender._handle_how_do_you_know = AsyncMock(return_value=False)
        sender._click_add_note = AsyncMock(return_value=True)
        sender._fill_message = AsyncMock(return_value=True)
        sender._close_modal = AsyncMock()

        result = await sender.send(
            SAMPLE_QUALITY_PASSED,
            PROFILE_URL,
            _approval_func=_approval("skip"),
        )

        assert result.action == "skipped"
        assert "Skipped by user" in result.reason

    @pytest.mark.asyncio
    async def test_send_button_not_found_returns_failed(self):
        sender = _make_sender()
        sender._navigate_to_profile = AsyncMock(return_value=True)
        sender._find_connect_button = AsyncMock(return_value="found")
        sender._handle_how_do_you_know = AsyncMock(return_value=False)
        sender._click_add_note = AsyncMock(return_value=True)
        sender._fill_message = AsyncMock(return_value=True)
        sender._click_send_invitation = AsyncMock(return_value=False)

        result = await sender.send(
            SAMPLE_QUALITY_PASSED,
            PROFILE_URL,
            _approval_func=_approval("send"),
        )

        assert result.action == "failed"
        assert "Send invitation" in result.reason

    @pytest.mark.asyncio
    async def test_send_success_returns_sent(self):
        sender = _make_sender()
        sender._navigate_to_profile = AsyncMock(return_value=True)
        sender._find_connect_button = AsyncMock(return_value="found")
        sender._handle_how_do_you_know = AsyncMock(return_value=False)
        sender._click_add_note = AsyncMock(return_value=True)
        sender._fill_message = AsyncMock(return_value=True)
        sender._click_send_invitation = AsyncMock(return_value=True)

        result = await sender.send(
            SAMPLE_QUALITY_PASSED,
            PROFILE_URL,
            _approval_func=_approval("send"),
        )

        assert result.action == "sent"
        assert result.reason == "Invitation sent successfully"

    @pytest.mark.asyncio
    async def test_send_sent_sets_sent_at(self):
        sender = _make_sender()
        sender._navigate_to_profile = AsyncMock(return_value=True)
        sender._find_connect_button = AsyncMock(return_value="found")
        sender._handle_how_do_you_know = AsyncMock(return_value=False)
        sender._click_add_note = AsyncMock(return_value=True)
        sender._fill_message = AsyncMock(return_value=True)
        sender._click_send_invitation = AsyncMock(return_value=True)

        before = datetime.now(timezone.utc)
        result = await sender.send(
            SAMPLE_QUALITY_PASSED,
            PROFILE_URL,
            _approval_func=_approval("send"),
        )
        after = datetime.now(timezone.utc)

        assert result.sent_at is not None
        assert before <= result.sent_at <= after

    @pytest.mark.asyncio
    async def test_send_uses_quality_message_text(self):
        sender = _make_sender()
        sender._navigate_to_profile = AsyncMock(return_value=True)
        sender._find_connect_button = AsyncMock(return_value="found")
        sender._handle_how_do_you_know = AsyncMock(return_value=False)
        sender._click_add_note = AsyncMock(return_value=True)
        sender._fill_message = AsyncMock(return_value=True)
        sender._click_send_invitation = AsyncMock(return_value=True)

        result = await sender.send(
            SAMPLE_QUALITY_PASSED,
            PROFILE_URL,
            _approval_func=_approval("send"),
        )

        assert result.message_text == SAMPLE_QUALITY_PASSED.message_text
        # fill_message was called with the quality report's message text
        sender._fill_message.assert_awaited_once_with(SAMPLE_QUALITY_PASSED.message_text)

    @pytest.mark.asyncio
    async def test_send_auto_mode_sends_if_quality_passed(self):
        sender = _make_sender()
        sender._navigate_to_profile = AsyncMock(return_value=True)
        sender._find_connect_button = AsyncMock(return_value="found")
        sender._handle_how_do_you_know = AsyncMock(return_value=False)
        sender._click_add_note = AsyncMock(return_value=True)
        sender._fill_message = AsyncMock(return_value=True)
        sender._click_send_invitation = AsyncMock(return_value=True)

        result = await sender.send(
            SAMPLE_QUALITY_PASSED,
            PROFILE_URL,
            approval_mode="auto",
        )

        assert result.action == "sent"

    @pytest.mark.asyncio
    async def test_send_auto_mode_skips_if_quality_failed(self):
        sender = _make_sender()
        sender._navigate_to_profile = AsyncMock(return_value=True)
        sender._find_connect_button = AsyncMock(return_value="found")
        sender._handle_how_do_you_know = AsyncMock(return_value=False)
        sender._click_add_note = AsyncMock(return_value=True)
        sender._fill_message = AsyncMock(return_value=True)
        sender._close_modal = AsyncMock()

        result = await sender.send(
            SAMPLE_QUALITY_FAILED,
            PROFILE_URL,
            approval_mode="auto",
        )

        assert result.action == "skipped"
        sender._close_modal.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_send_how_do_you_know_handled_then_add_note(self):
        """When LinkedIn shows the intermediate dialog, flow continues after it's handled."""
        sender = _make_sender()
        sender._navigate_to_profile = AsyncMock(return_value=True)
        sender._find_connect_button = AsyncMock(return_value="found")
        sender._handle_how_do_you_know = AsyncMock(return_value=True)  # dialog was shown
        sender._click_add_note = AsyncMock(return_value=True)
        sender._fill_message = AsyncMock(return_value=True)
        sender._click_send_invitation = AsyncMock(return_value=True)

        result = await sender.send(
            SAMPLE_QUALITY_PASSED,
            PROFILE_URL,
            _approval_func=_approval("send"),
        )

        sender._handle_how_do_you_know.assert_awaited_once()
        sender._click_add_note.assert_awaited_once()
        assert result.action == "sent"

    @pytest.mark.asyncio
    async def test_send_result_serialises_to_json(self):
        sender = _make_sender()
        sender._navigate_to_profile = AsyncMock(return_value=True)
        sender._find_connect_button = AsyncMock(return_value="found")
        sender._handle_how_do_you_know = AsyncMock(return_value=False)
        sender._click_add_note = AsyncMock(return_value=True)
        sender._fill_message = AsyncMock(return_value=True)
        sender._click_send_invitation = AsyncMock(return_value=True)

        result = await sender.send(
            SAMPLE_QUALITY_PASSED,
            PROFILE_URL,
            _approval_func=_approval("send"),
        )
        data = json.loads(result.model_dump_json(indent=2))

        assert data["profile_id"] == "satyanadella"
        assert data["action"] == "sent"
        assert isinstance(data["reason"], str)
        assert data["sent_at"] is not None


# ------------------------------------------------------------------ #
# SendResult model tests
# ------------------------------------------------------------------ #

class TestSendResultModel:

    def test_defaults(self):
        r = SendResult(
            profile_id="test",
            full_name="Test User",
            message_text="Hello.",
        )
        assert r.action == "pending"
        assert r.reason == ""
        assert r.sent_at is None

    def test_construction(self):
        now = datetime.now(timezone.utc)
        r = SendResult(
            profile_id="janesmith",
            full_name="Jane Smith",
            message_type="connection_request",
            message_text="Your work in finance is interesting.",
            action="sent",
            reason="Invitation sent successfully",
            sent_at=now,
        )
        assert r.action == "sent"
        assert r.sent_at == now

    def test_serialisation_round_trip(self):
        r = SendResult(
            profile_id="abc123",
            full_name="Test Person",
            message_text="Short test message.",
            action="skipped",
            reason="Already connected",
        )
        data = json.loads(r.model_dump_json())
        r2 = SendResult(**data)
        assert r2.profile_id == "abc123"
        assert r2.action == "skipped"
        assert r2.sent_at is None

    def test_sent_at_is_none_by_default(self):
        r = SendResult(profile_id="x", full_name="X", message_text="Hi.")
        assert r.sent_at is None


# ------------------------------------------------------------------ #
# Integration tests — require live browser + LinkedIn session
# ------------------------------------------------------------------ #

@pytest.mark.integration
class TestMessageSenderIntegration:
    """
    Live test — requires LINKEDIN_EMAIL, LINKEDIN_PASSWORD in .env
    and an active browser session. Runs Phase 7 against Satya Nadella's
    profile in interactive mode; the test pauses for human approval.

    This test does NOT send automatically — human must press Enter/s/n.
    """

    @pytest.mark.asyncio
    async def test_send_interactive_nadella(self):
        import json
        from pathlib import Path
        from src.config.settings import settings
        from src.browser.session import BrowserSession
        from src.models.quality_report import QualityReport

        quality_path = Path("data/profiles/satyanadella_quality.json")
        if not quality_path.exists():
            pytest.skip("satyanadella_quality.json not found — run Phase 6 first")
        if not settings.linkedin_email:
            pytest.skip("LINKEDIN credentials not set")

        quality = QualityReport(
            **json.loads(quality_path.read_text(encoding="utf-8"))
        )

        async with BrowserSession() as session:
            logged_in = await session.login()
            if not logged_in:
                pytest.skip("LinkedIn login failed")

            sender = MessageSender(page=session.page)
            result = await sender.send(
                quality,
                "https://www.linkedin.com/in/satyanadella/",
                approval_mode="interactive",
            )

        assert isinstance(result, SendResult)
        assert result.action in ("sent", "skipped", "cancelled", "failed")
        assert result.message_text != ""

        out_path = Path("data/profiles/satyanadella_send_result.json")
        out_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")
        print(f"\nSaved to {out_path}")
        print(f"Action: {result.action.upper()} | Reason: {result.reason}")
        if result.sent_at:
            print(f"Sent at: {result.sent_at}")
