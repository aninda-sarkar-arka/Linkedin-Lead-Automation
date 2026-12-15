"""
Phase 7 — Message Sender.

Takes a QualityReport (Phase 6) and sends the message via the live
Playwright browser session. The browser must already be logged into
LinkedIn before calling send().

Flow:
  1. Navigate back to the target's profile URL.
  2. Detect connection state (already-connected / pending / available).
  3. Click Connect → Add a note → fill the message.
  4. Show the approval prompt and wait for the user's decision.
  5. Send the invitation (or cancel/skip based on the user's choice).
  6. Return a SendResult with the outcome.

The approval gate NEVER sends blindly — either the human confirms, or the
auto-mode setting sends only when the QualityReport has passed=True.

Usage:
    sender = MessageSender(page=session.page)
    result = await sender.send(quality, profile_url)
"""
import asyncio
from datetime import datetime, timezone
from typing import Callable, Awaitable, Optional

from loguru import logger
from playwright.async_api import Page

from src.models.quality_report import QualityReport
from src.models.send_result import SendResult

# ------------------------------------------------------------------ #
# Selector banks — tried in order; first visible match wins
# ------------------------------------------------------------------ #

_CONNECT_SELECTORS = [
    'button[aria-label^="Invite "]',
    'button[aria-label*="Invite"][aria-label*="connect"]',
    'main section.artdeco-card button:has-text("Connect")',
    'section button:has-text("Connect")',
]

_PENDING_SELECTORS = [
    'button[aria-label*="Pending"]',
    'button[aria-label*="pending"]',
]

_CONNECTED_SELECTORS = [
    'button[aria-label^="Send a message to"]',
    'button[aria-label^="Message"]',
]

_MORE_BUTTON_SELECTOR = 'button[aria-label="More actions"]'

_DROPDOWN_CONNECT_SELECTORS = [
    'div[role="menu"] span:has-text("Connect")',
    'li[role="option"]:has-text("Connect")',
    'ul li span:text-is("Connect")',
]

_HOW_DO_YOU_KNOW_OTHER_SELECTORS = [
    'input[value="OTHER"]',
    'label:has-text("Other")',
]

_HOW_DO_YOU_KNOW_PROCEED_SELECTORS = [
    'div[role="dialog"] button[aria-label="Connect"]',
    'div[role="dialog"] button:has-text("Connect")',
    '[data-test-modal] button:has-text("Connect")',
]

_ADD_NOTE_SELECTORS = [
    'button[aria-label="Add a note"]',
    'button:has-text("Add a note")',
]

_TEXTAREA_SELECTORS = [
    'textarea[name="message"]',
    'textarea[placeholder*="note"]',
    'div[role="dialog"] textarea',
]

_SEND_SELECTORS = [
    'button[aria-label="Send invitation"]',
    'button:has-text("Send invitation")',
]

_DISMISS_SELECTORS = [
    'button[aria-label="Dismiss"]',
    'button[aria-label="Cancel"]',
    'button[data-test-modal-close-btn]',
]


class MessageSender:
    """
    Sends a LinkedIn connection-request note using an active Playwright page.

    All browser interactions are split into small async methods so they can
    be mocked cleanly in unit tests without touching a real browser.
    """

    def __init__(self, page: Page) -> None:
        self._page = page

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #

    async def send(
        self,
        quality: QualityReport,
        profile_url: str,
        approval_mode: str = "interactive",
        _approval_func: Optional[Callable[..., Awaitable[str]]] = None,
    ) -> SendResult:
        """
        Send the message in the QualityReport to the target's LinkedIn profile.

        approval_mode:
          "interactive" — pause at terminal; human types Enter/s/n to decide.
          "auto"        — send automatically if quality.passed, else skip.

        _approval_func: inject a coroutine for testing (bypasses terminal prompt).
        Returns a SendResult recording what happened.
        """
        logger.info(
            "Phase 7: preparing to send {} for {} ({})",
            quality.message_type,
            quality.full_name,
            quality.profile_id,
        )

        # Step 1 — navigate to profile
        if not await self._navigate_to_profile(profile_url):
            return self._make_result(quality, "failed", "Navigation to profile failed")

        await asyncio.sleep(2)

        # Step 2 — detect connection state and click Connect
        state = await self._find_connect_button()

        if state == "pending":
            logger.info("Skipping {}: invitation already pending", quality.full_name)
            return self._make_result(quality, "skipped", "Invitation already pending")

        if state == "connected":
            logger.info("Skipping {}: already connected", quality.full_name)
            return self._make_result(quality, "skipped", "Already connected — use a follow-up message instead")

        if state != "found":
            logger.warning("Connect button not found for {} (state={})", quality.full_name, state)
            return self._make_result(quality, "failed", f"Connect button not found ({state})")

        await asyncio.sleep(1)

        # Step 2b — dismiss "How do you know?" dialog if LinkedIn shows it
        await self._handle_how_do_you_know()

        # Step 3 — click "Add a note" in the modal
        if not await self._click_add_note():
            await self._close_modal()
            return self._make_result(quality, "failed", "Add a note button not found in connect modal")

        await asyncio.sleep(0.5)

        # Step 4 — fill the message textarea
        if not await self._fill_message(quality.message_text):
            await self._close_modal()
            return self._make_result(quality, "failed", "Message textarea not found in connect modal")

        # Step 5 — approval gate
        if _approval_func is not None:
            decision = await _approval_func(quality)
        else:
            decision = await self._get_approval(quality, approval_mode)

        if decision != "send":
            await self._close_modal()
            if decision == "skip":
                return self._make_result(quality, "skipped", "Skipped by user")
            return self._make_result(quality, "cancelled", "Cancelled by user")

        # Step 6 — send invitation
        if not await self._click_send_invitation():
            return self._make_result(quality, "failed", "Send invitation button not found or click failed")

        logger.success(
            "Invitation sent to {} ({}) — {} chars",
            quality.full_name,
            quality.profile_id,
            len(quality.message_text),
        )
        return self._make_result(quality, "sent", "Invitation sent successfully", sent=True)

    # ------------------------------------------------------------------ #
    # Browser steps — individually mockable for unit tests
    # ------------------------------------------------------------------ #

    async def _navigate_to_profile(self, url: str) -> bool:
        """Navigate to the target's profile URL. Returns False on timeout."""
        try:
            await self._page.goto(url, wait_until="domcontentloaded", timeout=30_000)
            logger.debug("Navigated to: {}", url)
            return True
        except Exception as exc:
            logger.error("Navigation failed: {}", exc)
            return False

    async def _find_connect_button(self) -> str:
        """
        Look for the Connect button on the profile page.

        Returns:
          "found"     — button found and clicked; modal should now be open.
          "pending"   — an invitation was already sent.
          "connected" — already a 1st-degree connection.
          "not_found" — button not found and no other state detected.
        """
        # Try direct Connect button selectors
        for sel in _CONNECT_SELECTORS:
            try:
                btn = await self._page.wait_for_selector(sel, state="visible", timeout=2_000)
                if btn:
                    await btn.click()
                    logger.info("Connect button clicked (selector: {})", sel)
                    return "found"
            except Exception:
                continue

        # Check pending state
        for sel in _PENDING_SELECTORS:
            try:
                el = await self._page.query_selector(sel)
                if el and await el.is_visible():
                    return "pending"
            except Exception:
                continue

        # Check already-connected state
        for sel in _CONNECTED_SELECTORS:
            try:
                el = await self._page.query_selector(sel)
                if el and await el.is_visible():
                    return "connected"
            except Exception:
                continue

        # Try "More actions" dropdown as a last resort
        try:
            more = await self._page.wait_for_selector(
                _MORE_BUTTON_SELECTOR, state="visible", timeout=2_000
            )
            if more:
                await more.click()
                await asyncio.sleep(0.5)
                for sel in _DROPDOWN_CONNECT_SELECTORS:
                    try:
                        item = await self._page.wait_for_selector(
                            sel, state="visible", timeout=2_000
                        )
                        if item:
                            await item.click()
                            logger.info("Connect clicked via More actions dropdown ({})", sel)
                            return "found"
                    except Exception:
                        continue
        except Exception:
            pass

        return "not_found"

    async def _handle_how_do_you_know(self) -> bool:
        """
        Handle the 'How do you know X?' dialog LinkedIn sometimes shows
        before the 'Add a note' step. Selects 'Other' and clicks proceed.
        Returns True if handled, False if the dialog was not present.
        """
        for sel in _HOW_DO_YOU_KNOW_OTHER_SELECTORS:
            try:
                el = await self._page.wait_for_selector(sel, state="visible", timeout=2_000)
                if el:
                    await el.click()
                    logger.debug("Selected 'Other' in how-do-you-know dialog ({})", sel)
                    await asyncio.sleep(0.5)
                    for proceed_sel in _HOW_DO_YOU_KNOW_PROCEED_SELECTORS:
                        try:
                            btn = await self._page.wait_for_selector(
                                proceed_sel, state="visible", timeout=2_000
                            )
                            if btn:
                                await btn.click()
                                logger.info("'How do you know?' dialog dismissed — proceeding")
                                await asyncio.sleep(1)
                                return True
                        except Exception:
                            continue
                    return True
            except Exception:
                continue
        return False

    async def _click_add_note(self) -> bool:
        """Click the 'Add a note' button in the connect modal."""
        for sel in _ADD_NOTE_SELECTORS:
            try:
                btn = await self._page.wait_for_selector(sel, state="visible", timeout=5_000)
                if btn:
                    await btn.click()
                    logger.debug("Clicked Add a note ({})", sel)
                    return True
            except Exception:
                continue
        logger.warning("Add a note button not found")
        return False

    async def _fill_message(self, text: str) -> bool:
        """Fill the note textarea with the message text."""
        for sel in _TEXTAREA_SELECTORS:
            try:
                textarea = await self._page.wait_for_selector(
                    sel, state="visible", timeout=5_000
                )
                if textarea:
                    await textarea.fill(text)
                    logger.debug("Filled message textarea ({} chars)", len(text))
                    return True
            except Exception:
                continue
        logger.warning("Message textarea not found")
        return False

    async def _click_send_invitation(self) -> bool:
        """Click the 'Send invitation' button."""
        for sel in _SEND_SELECTORS:
            try:
                btn = await self._page.wait_for_selector(sel, state="visible", timeout=5_000)
                if btn:
                    await btn.click()
                    await asyncio.sleep(1)
                    logger.debug("Send invitation clicked ({})", sel)
                    return True
            except Exception:
                continue
        logger.warning("Send invitation button not found")
        return False

    async def _close_modal(self) -> None:
        """Close the connect modal without sending (dismiss button or Escape)."""
        for sel in _DISMISS_SELECTORS:
            try:
                btn = await self._page.query_selector(sel)
                if btn and await btn.is_visible():
                    await btn.click()
                    logger.debug("Modal dismissed ({})", sel)
                    return
            except Exception:
                continue
        # Fallback: press Escape
        try:
            await self._page.keyboard.press("Escape")
            logger.debug("Modal dismissed via Escape")
        except Exception as exc:
            logger.debug("Could not dismiss modal: {}", exc)

    # ------------------------------------------------------------------ #
    # Approval gate
    # ------------------------------------------------------------------ #

    async def _get_approval(self, quality: QualityReport, approval_mode: str) -> str:
        """
        Return 'send', 'skip', or 'cancel'.

        interactive: pause at terminal and ask the human.
        auto:        send if quality.passed, otherwise skip.
        """
        if approval_mode == "auto":
            if quality.passed:
                logger.info("Auto-mode: quality passed — sending automatically")
                return "send"
            logger.warning("Auto-mode: quality did not pass — skipping send")
            return "skip"

        # Interactive
        self._print_approval_prompt(quality)
        loop = asyncio.get_event_loop()
        try:
            raw = await loop.run_in_executor(
                None, input, "Your choice [Enter = send  /  s = skip  /  n = cancel]: "
            )
            choice = raw.strip().lower()
            if choice == "":
                return "send"
            elif choice == "s":
                return "skip"
            else:
                return "cancel"
        except (EOFError, KeyboardInterrupt):
            return "cancel"

    @staticmethod
    def _print_approval_prompt(quality: QualityReport) -> None:
        passed_str = "PASSED" if quality.passed else "FAILED (review recommended)"
        print("\n" + "=" * 60)
        print("PHASE 7 -- REVIEW BEFORE SENDING")
        print("=" * 60)
        print(f"Target  : {quality.full_name}")
        print(f"Type    : {quality.message_type} ({len(quality.message_text)} chars)")
        print(f"Quality : {passed_str} ({quality.overall_score}/10) | Rewrites: {quality.rewrite_count}")
        print()
        print("Message to be sent:")
        # Wrap at 56 chars
        words = quality.message_text.split()
        line, lines = [], []
        for w in words:
            if len(" ".join(line + [w])) > 56:
                lines.append(" ".join(line))
                line = [w]
            else:
                line.append(w)
        if line:
            lines.append(" ".join(line))
        for ln in lines:
            print(f"  {ln}")
        print()
        if not quality.passed:
            print("  WARNING: message did not pass quality check.")
            if quality.issues:
                for issue in quality.issues:
                    print(f"    Issue: {issue}")
            print()
        print("  Press Enter   -> Send invitation")
        print("  Type 's'      -> Skip (don't send this time)")
        print("  Type 'n'      -> Cancel (close modal without sending)")
        print("-" * 60)

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #

    @staticmethod
    def _make_result(
        quality: QualityReport,
        action: str,
        reason: str,
        sent: bool = False,
    ) -> SendResult:
        return SendResult(
            profile_id=quality.profile_id,
            full_name=quality.full_name,
            message_type=quality.message_type,
            message_text=quality.message_text,
            action=action,
            reason=reason,
            sent_at=datetime.now(timezone.utc) if sent else None,
        )
