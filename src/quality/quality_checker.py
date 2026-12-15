"""
Phase 6 — Quality Checker.

Takes a GeneratedMessage (Phase 5) and its OutreachStrategy (Phase 4),
asks Gemini to review the message across nine quality dimensions, and
returns a QualityReport with pass/fail and dimension scores.

If the message fails, an automatic rewrite loop asks Gemini to fix the
specific issues and re-reviews the result (up to _MAX_REWRITE_ATTEMPTS).

Usage:
    checker = QualityChecker(api_key="your-gemini-key")
    report = await checker.check(message, strategy)
"""
import asyncio
import json
import re
from datetime import datetime, timezone

from loguru import logger
from google import genai
from google.genai import types as genai_types

from src.models.generated_message import GeneratedMessage
from src.models.outreach_strategy import OutreachStrategy
from src.models.quality_report import QualityReport
from prompts.quality_prompt import SYSTEM_PROMPT, USER_PROMPT_TEMPLATE, REWRITE_PROMPT_TEMPLATE

_RETRYABLE_CODES = {503, 429}
_MAX_RETRIES = 3
_RETRY_DELAY_S = 15
_MAX_REWRITE_ATTEMPTS = 2


class QualityChecker:
    """Reviews a GeneratedMessage against its OutreachStrategy using Gemini."""

    def __init__(self, api_key: str, model: str = "gemini-2.5-flash-lite") -> None:
        if not api_key:
            raise ValueError(
                "GEMINI_API_KEY is not set. "
                "Add it to your .env file to use Phase 6."
            )
        self._client = genai.Client(api_key=api_key)
        self.model = model

    async def check(
        self,
        message: GeneratedMessage,
        strategy: OutreachStrategy,
    ) -> QualityReport:
        """
        Review the message against the strategy.
        Returns a QualityReport; on failure returns a safe fallback.
        """
        logger.info(
            "Quality checking message for: {} ({})",
            message.full_name,
            message.profile_id,
        )

        message_text = message.message_text
        rewrite_count = 0

        while True:
            # Review current message
            review_prompt = self._review_prompt(message_text, message, strategy)
            raw = await self._call_gemini(review_prompt)
            if raw is None:
                return self._fallback(message, "API error during review")

            try:
                data = self._extract_json(raw)
            except ValueError as exc:
                logger.error("Could not parse Gemini review response as JSON: {}", exc)
                return self._fallback(message, f"JSON parse error: {exc}")

            # Hard safety: char limit breach overrides pass
            if message.char_limit and len(message_text) > message.char_limit:
                data["passed"] = False
                issues = data.get("issues", [])
                issues.append(
                    f"Message exceeds {message.char_limit}-char limit "
                    f"({len(message_text)} chars)."
                )
                data["issues"] = issues

            passed = data.get("passed", False)

            if passed or rewrite_count >= _MAX_REWRITE_ATTEMPTS:
                report = self._build_report(message, message_text, data, rewrite_count)
                if passed:
                    logger.success(
                        "Message passed QC — {} | score={} | rewrites={}",
                        message.full_name,
                        report.overall_score,
                        rewrite_count,
                    )
                else:
                    logger.warning(
                        "Message failed QC after {} rewrite(s) — {} | score={}",
                        rewrite_count,
                        message.full_name,
                        report.overall_score,
                    )
                return report

            # Rewrite
            rewrite_count += 1
            issues = data.get("issues", [])
            logger.warning(
                "Message failed QC (score={}) — rewriting (attempt {}/{}) for: {}",
                data.get("overall_score", 0),
                rewrite_count,
                _MAX_REWRITE_ATTEMPTS,
                message.full_name,
            )

            rewrite_prompt = self._rewrite_prompt(message_text, strategy, issues)
            raw_rw = await self._call_gemini(rewrite_prompt)
            if raw_rw is None:
                return self._build_report(message, message_text, data, rewrite_count)

            try:
                rw_data = self._extract_json(raw_rw)
            except ValueError:
                return self._build_report(message, message_text, data, rewrite_count)

            new_text = rw_data.get("message_text", "").strip()
            if new_text:
                message_text = new_text

    # ------------------------------------------------------------------ #
    # Prompt builders
    # ------------------------------------------------------------------ #

    def _review_prompt(
        self,
        message_text: str,
        message: GeneratedMessage,
        strategy: OutreachStrategy,
    ) -> str:
        char_limit_display = str(message.char_limit) if message.char_limit else "no limit"
        return USER_PROMPT_TEMPLATE.format(
            strategy=strategy.model_dump_json(indent=2),
            message_text=message_text,
            message_type=message.message_type,
            char_count=len(message_text),
            char_limit_display=char_limit_display,
        )

    def _rewrite_prompt(
        self,
        message_text: str,
        strategy: OutreachStrategy,
        issues: list[str],
    ) -> str:
        issues_text = (
            "\n".join(f"- {issue}" for issue in issues)
            if issues
            else "- General quality issues — improve personalisation and natural flow."
        )
        return REWRITE_PROMPT_TEMPLATE.format(
            strategy=strategy.model_dump_json(indent=2),
            message_text=message_text,
            issues_text=issues_text,
            char_limit_instruction=self._char_limit_instruction(strategy),
        )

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
                        temperature=0.2,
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

    def _build_report(
        self,
        message: GeneratedMessage,
        message_text: str,
        data: dict,
        rewrite_count: int,
    ) -> QualityReport:
        return QualityReport(
            profile_id=message.profile_id,
            full_name=message.full_name,
            message_type=message.message_type,
            message_text=message_text,
            passed=data.get("passed", False),
            overall_score=data.get("overall_score", 0),
            spam_score=data.get("spam_score", 0),
            personalisation_score=data.get("personalisation_score", 0),
            tone_score=data.get("tone_score", 0),
            natural_flow_score=data.get("natural_flow_score", 0),
            grammar_score=data.get("grammar_score", 0),
            has_common_ground_mention=data.get("has_common_ground_mention", False),
            has_soft_intro=data.get("has_soft_intro", False),
            no_hard_sell=data.get("no_hard_sell", True),
            issues=data.get("issues", []),
            suggestions=data.get("suggestions", []),
            reviewer_note=data.get("reviewer_note", ""),
            rewrite_count=rewrite_count,
            checked_at=datetime.now(timezone.utc),
            model_used=self.model,
        )

    @staticmethod
    def _char_limit_instruction(strategy: OutreachStrategy) -> str:
        if strategy.message_type == "connection_request":
            return f"HARD CAP of {strategy.char_limit} characters."
        if strategy.message_type == "inmail":
            return "Up to 2000 characters. Keep it focused and concise."
        return "No hard limit. Keep it conversational and proportionate."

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
    def _fallback(message: GeneratedMessage, error: str) -> QualityReport:
        return QualityReport(
            profile_id=message.profile_id,
            full_name=message.full_name,
            message_type=message.message_type,
            message_text=message.message_text,
            passed=False,
            overall_score=0,
            reviewer_note=f"[quality check unavailable — {error}]",
        )
