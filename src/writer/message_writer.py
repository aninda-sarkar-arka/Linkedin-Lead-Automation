"""
Phase 5 — Message Writer.

Takes an OutreachStrategy (Phase 4) and an optional WritingStyle (Phase 0),
sends both to Gemini, and returns a GeneratedMessage — the final text ready
to send on LinkedIn.

For connection requests the writer enforces the 300-char hard cap with an
automatic rewrite loop (up to _MAX_REWRITE_ATTEMPTS total calls).

Usage:
    writer = MessageWriter(api_key="your-gemini-key")
    message = await writer.write(strategy, writing_style=customer.writing_style)
"""
import asyncio
import json
import re
from datetime import datetime, timezone
from typing import Optional

from loguru import logger
from google import genai
from google.genai import types as genai_types

from src.models.outreach_strategy import OutreachStrategy
from src.models.customer_profile import WritingStyle
from src.models.generated_message import GeneratedMessage
from prompts.message_prompt import SYSTEM_PROMPT, USER_PROMPT_TEMPLATE, REWRITE_PROMPT_TEMPLATE

_RETRYABLE_CODES = {503, 429}
_MAX_RETRIES = 3
_RETRY_DELAY_S = 15
_MAX_REWRITE_ATTEMPTS = 3


class MessageWriter:
    """Writes a personalized LinkedIn message from an OutreachStrategy blueprint."""

    def __init__(self, api_key: str, model: str = "gemini-2.5-flash-lite") -> None:
        if not api_key:
            raise ValueError(
                "GEMINI_API_KEY is not set. "
                "Add it to your .env file to use Phase 5."
            )
        self._client = genai.Client(api_key=api_key)
        self.model = model

    async def write(
        self,
        strategy: OutreachStrategy,
        writing_style: Optional[WritingStyle] = None,
    ) -> GeneratedMessage:
        """
        Write a LinkedIn message from the Phase 4 strategy.
        Returns a GeneratedMessage; on failure returns a safe fallback.
        """
        logger.info(
            "Writing {} message for: {} ({})",
            strategy.message_type,
            strategy.full_name,
            strategy.profile_id,
        )

        char_limit_instruction = self._char_limit_instruction(strategy)
        writing_style_text = (
            writing_style.model_dump_json(indent=2)
            if writing_style
            else "Not available — write in a natural, genuine professional voice."
        )

        user_prompt = USER_PROMPT_TEMPLATE.format(
            strategy=strategy.model_dump_json(indent=2),
            writing_style=writing_style_text,
            message_type=strategy.message_type,
            char_limit_instruction=char_limit_instruction,
        )

        response_text = await self._call_gemini(user_prompt)
        if response_text is None:
            return self._fallback(strategy, "API error on first attempt")

        try:
            data = self._extract_json(response_text)
        except ValueError as exc:
            logger.error("Could not parse Gemini response as JSON: {}", exc)
            return self._fallback(strategy, f"JSON parse error: {exc}")

        message_text = data.get("message_text", "")
        confidence_note = data.get("confidence_note", "")

        # Enforce character limit with rewrite loop
        if strategy.char_limit and len(message_text) > strategy.char_limit:
            message_text, confidence_note = await self._enforce_char_limit(
                strategy, message_text, confidence_note
            )

        char_count = len(message_text)
        within_limit = strategy.char_limit is None or char_count <= strategy.char_limit

        if not within_limit:
            logger.warning(
                "Message for {} is {} chars (limit {}), could not trim further",
                strategy.full_name, char_count, strategy.char_limit,
            )
            confidence_note = (
                f"[WARNING: {char_count} chars — exceeds {strategy.char_limit}-char limit] "
                + confidence_note
            )

        logger.success(
            "Message written — {} | type={} | {} chars | within_limit={}",
            strategy.full_name,
            strategy.message_type,
            char_count,
            within_limit,
        )

        return GeneratedMessage(
            profile_id=strategy.profile_id,
            full_name=strategy.full_name,
            message_type=strategy.message_type,
            message_text=message_text,
            char_count=char_count,
            char_limit=strategy.char_limit,
            within_limit=within_limit,
            confidence_note=confidence_note,
            generated_at=datetime.now(timezone.utc),
            model_used=self.model,
        )

    # ------------------------------------------------------------------ #
    # Rewrite loop
    # ------------------------------------------------------------------ #

    async def _enforce_char_limit(
        self,
        strategy: OutreachStrategy,
        message_text: str,
        confidence_note: str,
    ) -> tuple[str, str]:
        """Rewrite loop — calls Gemini up to _MAX_REWRITE_ATTEMPTS to trim."""
        for attempt in range(1, _MAX_REWRITE_ATTEMPTS):
            current_chars = len(message_text)
            logger.warning(
                "Message is {} chars (limit {}), rewriting (attempt {}/{})",
                current_chars, strategy.char_limit, attempt, _MAX_REWRITE_ATTEMPTS - 1,
            )

            rewrite_prompt = REWRITE_PROMPT_TEMPLATE.format(
                strategy=strategy.model_dump_json(indent=2),
                current_message=message_text,
                current_chars=current_chars,
                char_limit=strategy.char_limit,
            )

            response_text = await self._call_gemini(rewrite_prompt)
            if response_text is None:
                break

            try:
                data = self._extract_json(response_text)
            except ValueError:
                break

            new_text = data.get("message_text", message_text)
            confidence_note = data.get("confidence_note", confidence_note)

            if len(new_text) <= strategy.char_limit:
                return new_text, confidence_note

            message_text = new_text

        return message_text, confidence_note

    # ------------------------------------------------------------------ #
    # Gemini call with API retry
    # ------------------------------------------------------------------ #

    async def _call_gemini(self, user_prompt: str) -> str | None:
        """Call Gemini with API-level retry on 503/429. Returns text or None."""
        for attempt in range(1, _MAX_RETRIES + 1):
            try:
                response = await self._client.aio.models.generate_content(
                    model=self.model,
                    contents=user_prompt,
                    config=genai_types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        max_output_tokens=512,
                        temperature=0.3,
                    ),
                )
                text = response.text or ""
                if not text:
                    raise ValueError("Empty response from Gemini")
                logger.debug("Gemini responded ({} chars)", len(text))
                return text

            except Exception as exc:
                code = self._http_code(exc)
                if code in _RETRYABLE_CODES and attempt < _MAX_RETRIES:
                    logger.warning(
                        "Gemini {} (attempt {}/{}) — retrying in {}s",
                        code, attempt, _MAX_RETRIES, _RETRY_DELAY_S,
                    )
                    await asyncio.sleep(_RETRY_DELAY_S)
                    continue
                logger.error("Gemini API error after {} attempt(s): {}", attempt, exc)
                return None

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #

    @staticmethod
    def _char_limit_instruction(strategy: OutreachStrategy) -> str:
        if strategy.message_type == "connection_request":
            return (
                f"HARD CAP of {strategy.char_limit} characters. "
                "LinkedIn will reject the request if the note exceeds this limit. "
                "Count every character including spaces and punctuation."
            )
        if strategy.message_type == "inmail":
            return "Up to 2000 characters. Keep it focused and concise — aim for under 150 words."
        return "No hard limit. Keep it conversational and proportionate to the relationship."

    @staticmethod
    def _http_code(exc: Exception) -> int:
        msg = str(exc)
        for code in _RETRYABLE_CODES:
            if str(code) in msg:
                return code
        return 0

    @staticmethod
    def _extract_json(text: str) -> dict:
        cleaned = re.sub(r"```(?:json)?\s*", "", text).strip().rstrip("`").strip()
        start = cleaned.find("{")
        end = cleaned.rfind("}") + 1
        if start == -1 or end == 0:
            raise ValueError("No JSON object found in response")
        return json.loads(cleaned[start:end])

    @staticmethod
    def _fallback(strategy: OutreachStrategy, error: str) -> GeneratedMessage:
        return GeneratedMessage(
            profile_id=strategy.profile_id,
            full_name=strategy.full_name,
            message_type=strategy.message_type,
            message_text="[message unavailable]",
            char_count=0,
            char_limit=strategy.char_limit,
            within_limit=False,
            confidence_note=f"[message unavailable — {error}]",
        )
