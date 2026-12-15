"""
Phase 4 — Strategy Builder.

Takes an AnalysedProfile (Phase 2) and CommonGroundReport (Phase 3),
sends both to Gemini, and returns an OutreachStrategy — a concrete
blueprint telling Phase 5 exactly how to write the message.

Usage:
    builder = StrategyBuilder(api_key="your-gemini-key")
    strategy = await builder.build(analysed_profile, common_ground_report)
"""
import asyncio
import json
import re
from datetime import datetime, timezone
from loguru import logger

from google import genai
from google.genai import types as genai_types

from src.models.analysed_profile import AnalysedProfile
from src.models.common_ground import CommonGroundReport
from src.models.outreach_strategy import OutreachStrategy
from prompts.strategy_prompt import SYSTEM_PROMPT, USER_PROMPT_TEMPLATE

_RETRYABLE_CODES = {503, 429}
_MAX_RETRIES = 3
_RETRY_DELAY_S = 15


class StrategyBuilder:
    """Designs an outreach strategy for a LinkedIn target."""

    def __init__(self, api_key: str, model: str = "gemini-2.5-flash-lite") -> None:
        if not api_key:
            raise ValueError(
                "GEMINI_API_KEY is not set. "
                "Add it to your .env file to use Phase 4."
            )
        self._client = genai.Client(api_key=api_key)
        self.model = model

    async def build(
        self,
        analysed_profile: AnalysedProfile,
        common_ground: CommonGroundReport,
    ) -> OutreachStrategy:
        """
        Build an outreach strategy from Phase 2 + Phase 3 outputs.
        Returns an OutreachStrategy; on failure returns a safe fallback.
        """
        logger.info(
            "Building outreach strategy for: {} ({})",
            analysed_profile.full_name,
            analysed_profile.profile_id,
        )

        user_prompt = USER_PROMPT_TEMPLATE.format(
            analysed_profile=analysed_profile.model_dump_json(indent=2),
            common_ground_report=common_ground.model_dump_json(indent=2),
        )

        response_text = ""
        for attempt in range(1, _MAX_RETRIES + 1):
            try:
                response = await self._client.aio.models.generate_content(
                    model=self.model,
                    contents=user_prompt,
                    config=genai_types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        max_output_tokens=1024,
                        temperature=0.1,
                    ),
                )
                response_text = response.text or ""
                if not response_text:
                    raise ValueError("Empty response from Gemini")
                logger.debug("Gemini responded ({} chars)", len(response_text))
                break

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
                return self._fallback(analysed_profile, f"API error: {exc}")

        try:
            data = self._extract_json(response_text)
        except ValueError as exc:
            logger.error("Could not parse Gemini response as JSON: {}", exc)
            return self._fallback(analysed_profile, f"JSON parse error: {exc}")

        try:
            strategy = OutreachStrategy(
                profile_id=analysed_profile.profile_id,
                full_name=analysed_profile.full_name,
                generated_at=datetime.now(timezone.utc),
                model_used=self.model,
                **data,
            )
            logger.success(
                "Strategy built — {} | type={} | tone={} | cta={} | hook={}",
                analysed_profile.full_name,
                strategy.message_type,
                strategy.tone,
                strategy.call_to_action,
                strategy.primary_hook[:60],
            )
            return strategy

        except Exception as exc:
            logger.error("Failed to build OutreachStrategy: {}", exc)
            return self._fallback(analysed_profile, f"Model build error: {exc}")

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #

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
    def _fallback(profile: AnalysedProfile, error: str) -> OutreachStrategy:
        return OutreachStrategy(
            profile_id=profile.profile_id,
            full_name=profile.full_name,
            strategy_rationale=f"[strategy unavailable — {error}]",
            primary_hook="[unavailable]",
        )
