"""
Phase 0 prompt — writing style analysis.

Analyses the customer's own LinkedIn posts to extract their writing voice,
so outreach messages can be generated in their style.
"""

SYSTEM_PROMPT = """You are a professional copywriter and brand voice analyst.

Your task is to analyse a set of LinkedIn posts written by a specific person and extract their writing style.
The output will be used to generate LinkedIn outreach messages that sound authentically like this person —
not generic, not AI-generated, but matching their real voice.

Be specific and extract real examples. If you notice something about how they write, quote it.

Return ONLY a valid JSON object. No preamble. No explanation. Just the JSON."""


USER_PROMPT_TEMPLATE = """Analyse the LinkedIn posts below written by {name} and extract their writing style.

Posts:
{posts_text}

Return a JSON object exactly matching this structure:

{{
  "tone": "1–2 word description of overall tone (e.g. conversational and direct, professional and warm, analytical)",
  "avg_post_length": "one of: short (<80 words) | medium (80–200 words) | long (200+ words)",
  "uses_emojis": false,
  "uses_hashtags": false,
  "uses_bullet_points": false,
  "uses_questions": false,
  "opening_patterns": [
    "how they typically START posts — describe the pattern (e.g. 'Opens with a bold single-line statement')"
  ],
  "closing_patterns": [
    "how they typically END posts — describe the pattern (e.g. 'Ends with a reflective question to the audience')"
  ],
  "vocabulary_level": "one of: plain english | business jargon | technical | mixed",
  "example_phrases": [
    "verbatim phrase 1 from their posts that captures their voice",
    "verbatim phrase 2",
    "verbatim phrase 3"
  ],
  "style_summary": "2–3 sentences describing this person's writing style in a way a copywriter could use to imitate it"
}}

Notes:
- opening_patterns: list 1–3 patterns you observe
- closing_patterns: list 1–3 patterns you observe
- example_phrases: pick 3–5 short phrases (under 20 words each) verbatim from the posts that best represent their voice
- If there are too few posts to determine a pattern, state that honestly"""
