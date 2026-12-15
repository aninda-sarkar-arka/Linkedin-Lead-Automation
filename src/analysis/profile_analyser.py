"""
Phase 2 — Profile Analyser.

Converts a RawProfile (scraped LinkedIn data) into an AnalysedProfile
(structured analytical understanding) using the Google Gemini API (free tier).

Usage:
    analyser = ProfileAnalyser(api_key="your-gemini-key")
    analysed = await analyser.analyse(raw_profile)
"""
import asyncio
import json
import re
from datetime import datetime, timezone
from loguru import logger

from google import genai
from google.genai import types as genai_types

from src.models.profile import RawProfile
from src.models.analysed_profile import AnalysedProfile
from prompts.analysis_prompt import SYSTEM_PROMPT, USER_PROMPT_TEMPLATE

_RETRYABLE_CODES = {503, 429}
_MAX_RETRIES = 3
_RETRY_DELAY_S = 15


class ProfileAnalyser:
    """Analyses a RawProfile using Gemini and returns a structured AnalysedProfile."""

    def __init__(self, api_key: str, model: str = "gemini-2.5-flash-lite") -> None:
        if not api_key:
            raise ValueError(
                "GEMINI_API_KEY is not set. "
                "Add it to your .env file to use Phase 2. "
                "Get a free key at https://aistudio.google.com"
            )
        self._client = genai.Client(api_key=api_key)
        self.model = model

    async def analyse(self, raw_profile: RawProfile) -> AnalysedProfile:
        """
        Send the raw profile to Gemini and return a structured AnalysedProfile.
        Retries up to 3 times on 503/429 errors (server busy / rate limit).
        On persistent failure, returns a minimal AnalysedProfile with the error in analyst_notes.
        """
        logger.info("Analysing profile: {} ({})", raw_profile.full_name, raw_profile.profile_id)

        completeness = self._assess_completeness(raw_profile)
        raw_json = raw_profile.model_dump_json(indent=2)
        user_prompt = USER_PROMPT_TEMPLATE.format(raw_profile=raw_json)

        response_text = ""
        last_exc: Exception | None = None
        for attempt in range(1, _MAX_RETRIES + 1):
            try:
                response = await self._client.aio.models.generate_content(
                    model=self.model,
                    contents=user_prompt,
                    config=genai_types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        max_output_tokens=2048,
                        temperature=0.2,
                    ),
                )
                response_text = response.text
                if not response_text:
                    raise ValueError("Empty response from Gemini")
                logger.debug("Gemini responded ({} chars)", len(response_text))
                break  # success — exit retry loop

            except Exception as exc:
                last_exc = exc
                code = self._http_code(exc)
                if code in _RETRYABLE_CODES and attempt < _MAX_RETRIES:
                    logger.warning(
                        "Gemini {} (attempt {}/{}) — retrying in {}s",
                        code, attempt, _MAX_RETRIES, _RETRY_DELAY_S,
                    )
                    await asyncio.sleep(_RETRY_DELAY_S)
                    continue
                logger.error("Gemini API error after {} attempt(s): {}", attempt, exc)
                return self._fallback(raw_profile, completeness, f"API error: {exc}")

        try:
            data = self._extract_json(response_text)
        except ValueError as exc:
            logger.error("Could not parse Gemini response as JSON: {}", exc)
            logger.debug("Raw response: {}", response_text[:500])
            return self._fallback(raw_profile, completeness, f"JSON parse error: {exc}")

        try:
            analysed = AnalysedProfile(
                profile_id=raw_profile.profile_id or "unknown",
                full_name=raw_profile.full_name,
                analysed_at=datetime.now(timezone.utc),
                model_used=self.model,
                data_completeness=data.pop("data_completeness", completeness),
                **data,
            )
            logger.success(
                "Analysis complete — {} | fit={} | completeness={}",
                raw_profile.full_name,
                analysed.target_audience_fit,
                analysed.data_completeness,
            )
            return analysed

        except Exception as exc:
            logger.error("Failed to build AnalysedProfile from Gemini output: {}", exc)
            return self._fallback(raw_profile, completeness, f"Model build error: {exc}")

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #

    @staticmethod
    def _assess_completeness(profile: RawProfile) -> str:
        score = 0
        if profile.about:
            score += 2
        if profile.experience:
            score += 2
        if profile.education:
            score += 1
        if profile.recent_posts:
            score += 2
        if profile.headline:
            score += 1
        if profile.skills:
            score += 1
        if score >= 7:
            return "rich"
        if score >= 4:
            return "moderate"
        return "sparse"

    @staticmethod
    def _extract_json(text: str) -> dict:
        """
        Extract and parse a JSON object from Gemini's response text.
        Handles markdown code fences and surrounding prose.
        """
        cleaned = re.sub(r"```(?:json)?\s*", "", text).strip().rstrip("`").strip()
        start = cleaned.find("{")
        end = cleaned.rfind("}") + 1
        if start == -1 or end == 0:
            raise ValueError("No JSON object found in response")
        return json.loads(cleaned[start:end])

    @staticmethod
    def _http_code(exc: Exception) -> int:
        """Extract HTTP status code from a Gemini exception, or 0 if not available."""
        msg = str(exc)
        for code in _RETRYABLE_CODES:
            if str(code) in msg:
                return code
        return 0

    @staticmethod
    def _fallback(profile: RawProfile, completeness: str, error: str) -> AnalysedProfile:
        return AnalysedProfile(
            profile_id=profile.profile_id or "unknown",
            full_name=profile.full_name,
            current_role=profile.headline,
            data_completeness=completeness,
            analyst_notes=f"Analysis failed — {error}",
        )
