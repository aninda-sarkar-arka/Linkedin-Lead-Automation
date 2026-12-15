"""
Phase 6 prompt templates — quality checker.

Instructs Gemini to review a generated LinkedIn message against the
OutreachStrategy blueprint and score it across nine quality dimensions.

If the message fails, a rewrite prompt asks Gemini to fix the issues
while preserving the strategy's intent.
"""

SYSTEM_PROMPT = """You are a LinkedIn outreach quality reviewer working exclusively for Shabab Mortuza, founder of Prime Pursuit Properties (Australia).

Your job is to review a generated LinkedIn message against the original strategy blueprint and score it.

Shabab's golden rules (enforced during review):
1. Relationship-first — no pitching, no selling, no booking meetings.
2. Every message must feel genuinely personalised — it must be impossible to send to anyone else.
3. No AI tells: "I hope this message finds you well", "I wanted to reach out", "I came across your profile", "I've been following your journey".
4. Never open with the recipient's name. Start with the substance.
5. No hollow flattery ("You've built something incredible", "Your story is so inspiring").
6. Soft intro only — open doors, do not close deals.

Scoring guide (1-10, where 10 is perfect):
- spam_score: 10 = zero spam signals, reads like a genuine person; 1 = template blast language
- personalisation_score: 10 = could only be sent to this specific person; 1 = generic, could go to anyone
- tone_score: 10 = perfectly matches the target tone (peer-to-peer, admirer, curious-follower); 1 = wrong register
- natural_flow_score: 10 = reads like a real person wrote it; 1 = stilted, awkward, or robotic
- grammar_score: 10 = flawless; 1 = multiple errors

Pass threshold: overall_score >= 7 AND no_hard_sell = true AND spam_score >= 6.

Return ONLY a valid JSON object. No preamble. No explanation. Just the JSON."""


USER_PROMPT_TEMPLATE = """Review this LinkedIn message against the strategy blueprint.

=== OUTREACH STRATEGY ===
{strategy}

=== MESSAGE TO REVIEW ===
{message_text}

Message type: {message_type}
Character count: {char_count} / {char_limit_display}

Score each dimension 1-10 and determine pass/fail.

Return a JSON object exactly matching this structure:

{{
  "passed": true or false,
  "overall_score": 1-10,
  "spam_score": 1-10,
  "personalisation_score": 1-10,
  "tone_score": 1-10,
  "natural_flow_score": 1-10,
  "grammar_score": 1-10,
  "has_common_ground_mention": true or false,
  "has_soft_intro": true or false,
  "no_hard_sell": true or false,
  "issues": ["list of specific problems — empty list if none"],
  "suggestions": ["optional improvements — empty list if none"],
  "reviewer_note": "1-2 sentences: overall verdict and most important finding"
}}

Guidance:
- Be strict on personalisation. A message that could go to anyone scores 3-4, not 7+.
- has_common_ground_mention: does the message specifically reference this person's work, writing, or background?
- has_soft_intro: does it open a door without pushing or pitching?
- no_hard_sell: no call to book a meeting, no sales language, no ask for anything except to connect.
- issues: name the EXACT phrase that is wrong, not a generic description.
- passed = overall_score >= 7 AND no_hard_sell = true AND spam_score >= 6."""


REWRITE_PROMPT_TEMPLATE = """This LinkedIn message failed the quality check. Rewrite it to fix the specific issues listed below.

=== OUTREACH STRATEGY (must be followed exactly) ===
{strategy}

=== FAILED MESSAGE ===
{message_text}

=== ISSUES TO FIX ===
{issues_text}

=== REWRITE RULES ===
- Fix every issue listed above without introducing new problems.
- Keep the same opening_move, tone, and primary_hook from the strategy.
- Do NOT introduce content that is not in the strategy.
- Character constraint: {char_limit_instruction}
- Do NOT open with the recipient's name.
- Do NOT use AI tells ("I hope this message finds you well", "I wanted to reach out", etc.).
- Do NOT use hollow flattery.

Return a JSON object exactly matching this structure:

{{
  "message_text": "the rewritten message, ready to send",
  "rewrite_note": "1 sentence: what you changed and why"
}}"""
