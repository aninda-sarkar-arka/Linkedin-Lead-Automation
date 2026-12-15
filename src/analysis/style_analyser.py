"""
Phase 0 — Writing Style Analyser.

Sends the customer's own LinkedIn posts to Gemini and extracts their
writing style so outreach messages can be generated in their voice.
"""
import json
import re
import asyncio
from loguru import logger
from google import genai
from google.genai import types as genai_types

from src.models.customer_profile import WritingStyle
from src.models.profile import RecentPost
from prompts.writing_style_prompt import SYSTEM_PROMPT, USER_PROMPT_TEMPLATE

_MAX_RETRIES = 3
_RETRY_DELAY_S = 15
_RETRYABLE_CODES = {503, 429}


class WritingStyleAnalyser:
    def __init__(self, api_key: str, model: str = "gemini-2.5-flash-lite") -> None:
        if not api_key:
            raise ValueError("GEMINI_API_KEY is not set")
        self._client = genai.Client(api_key=api_key)
        self.model = model

    async def analyse(self, name: str, posts: list[RecentPost]) -> WritingStyle:
        if not posts:
            logger.warning("No posts provided for writing style analysis")
            return WritingStyle(
                style_summary="No posts available to determine writing style.",
                model_used=self.model,
            )

        posts_text = "\n\n---\n\n".join(
            f"Post {i + 1}:\n{p.text}" for i, p in enumerate(posts) if p.text
        )
        if not posts_text.strip():
            logger.warning("All posts are empty — cannot analyse style")
            return WritingStyle(
                style_summary="Posts were empty — no style could be determined.",
                model_used=self.model,
            )

        user_prompt = USER_PROMPT_TEMPLATE.format(name=name, posts_text=posts_text)

        response_text = ""
        for attempt in range(1, _MAX_RETRIES + 1):
            try:
                response = await self._client.aio.models.generate_content(
                    model=self.model,
                    contents=user_prompt,
                    config=genai_types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        temperature=0.1,
                        response_mime_type="application/json",
                    ),
                )
                response_text = response.text or ""
                break
            except Exception as exc:
                exc_str = str(exc)
                retryable = any(str(c) in exc_str for c in _RETRYABLE_CODES)
                if retryable and attempt < _MAX_RETRIES:
                    logger.warning("Style analyser attempt {}/{} — retrying in {}s: {}", attempt, _MAX_RETRIES, _RETRY_DELAY_S, exc_str[:80])
                    await asyncio.sleep(_RETRY_DELAY_S)
                else:
                    logger.error("Style analysis failed after {} attempt(s): {}", attempt, exc_str[:120])
                    return WritingStyle(
                        style_summary=f"Analysis failed: {exc_str[:80]}",
                        model_used=self.model,
                    )

        # Parse JSON
        try:
            # Strip markdown code fences if present
            cleaned = re.sub(r"```(?:json)?\s*|\s*```", "", response_text).strip()
            data = json.loads(cleaned)
            style = WritingStyle(
                tone=data.get("tone", ""),
                avg_post_length=data.get("avg_post_length", ""),
                uses_emojis=bool(data.get("uses_emojis", False)),
                uses_hashtags=bool(data.get("uses_hashtags", False)),
                uses_bullet_points=bool(data.get("uses_bullet_points", False)),
                uses_questions=bool(data.get("uses_questions", False)),
                opening_patterns=data.get("opening_patterns", []),
                closing_patterns=data.get("closing_patterns", []),
                vocabulary_level=data.get("vocabulary_level", ""),
                example_phrases=data.get("example_phrases", []),
                style_summary=data.get("style_summary", ""),
                model_used=self.model,
            )
            logger.success("Writing style analysed for {}: tone={!r}", name, style.tone)
            return style
        except (json.JSONDecodeError, KeyError) as exc:
            logger.error("Style JSON parse error: {} | raw: {}", exc, response_text[:200])
            return WritingStyle(
                style_summary="JSON parse error — raw response stored in analyst_notes.",
                model_used=self.model,
            )
