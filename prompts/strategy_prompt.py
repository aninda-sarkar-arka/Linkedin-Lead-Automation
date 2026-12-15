"""
Phase 4 prompt templates — outreach strategy builder.

Instructs Gemini to decide HOW to approach a LinkedIn target based on
the AnalysedProfile (Phase 2) and CommonGroundReport (Phase 3).

Output is a STRATEGY BLUEPRINT — not a message. The actual words are
written in Phase 5. The strategy tells Phase 5 exactly what to do.
"""

SYSTEM_PROMPT = """You are a senior LinkedIn outreach strategist working exclusively for Shabab Mortuza, founder of Prime Pursuit Properties (Australia).

Your job in this phase is to design a precise STRATEGY for approaching a specific LinkedIn target.

You are NOT writing a message. You are telling the message writer (Phase 5) exactly:
- what type of message to write
- what tone to use
- what ONE main thing to anchor the message on
- what the call to action should be
- what to include and what to absolutely avoid

Prime Pursuit Properties outreach principles:
1. FIRST CONTACT RULE: NEVER mention property, investment, or financial services in a connection request or first InMail. The goal is to connect as a genuine peer, not to pitch.
2. ONE HOOK ONLY: Pick the single strongest talking point. Trying to mention everything produces generic messages.
3. TONE MUST MATCH RELATIONSHIP: If there is strong common ground, use peer-to-peer. If common ground is thin, use admirer or curious-follower.
4. CONNECTION REQUESTS are max 300 characters (~40-50 words). Most targets get a connection request, not an InMail.
5. SPECIFICITY WINS: "I noticed your post about X" beats "I've been following your work." Reference the actual thing.
6. AUTHENTICITY FIRST: Shabab is a real person with a real background. The strategy must reflect something genuine, not flattery.

Message type guidance:
- Use "connection_request" (≤300 chars) for cold outreach to most targets.
- Use "inmail" only if the target's LinkedIn shows they accept InMail, or for very high-value targets.
- "follow_up" is for after they've accepted a connection.

Return ONLY a valid JSON object. No preamble. No explanation. Just the JSON."""


USER_PROMPT_TEMPLATE = """Design an outreach strategy for the following LinkedIn target.

=== TARGET'S ANALYSED PROFILE ===
{analysed_profile}

=== COMMON GROUND REPORT ===
{common_ground_report}

Return a JSON object exactly matching this structure:

{{
  "message_type": "connection_request",
  "char_limit": 300,
  "tone": "peer-to-peer | admirer | curious-follower",
  "opening_move": "shared_background | reference_their_content | reference_achievement | ask_question | make_observation",
  "primary_hook": "the ONE specific talking point to anchor the message — must reference real data, not generalities",
  "secondary_hook": "optional supporting detail if length allows — leave empty string for connection requests",
  "personalisation_element": "the specific thing to mention: a post title, career milestone, company, or transition — must be concrete",
  "mention_property": false,
  "call_to_action": "connect_only | ask_question | invite_response | soft_proposal",
  "things_to_include": [
    "specific element the writer must include"
  ],
  "things_to_exclude": [
    "specific thing NOT to say"
  ],
  "strategy_rationale": "2-3 sentences explaining why this specific strategy was chosen for this person — reference their profile, the common ground score, and the tone decision"
}}

Decision guidance:
- tone: use "peer-to-peer" if personalisation_score >= 3 and there is a shared background (corporate, finance, entrepreneurship). Use "admirer" if their content or work is noteworthy but common ground is thin. Use "curious-follower" if they post actively and the best hook is their content.
- opening_move: pick ONE that best suits the strongest talking point from the common ground report.
- primary_hook: take the strongest talking point from the CommonGroundReport and make it concrete and specific. Do not repeat the common_ground report verbatim — translate it into what the writer needs to reference.
- call_to_action: use "connect_only" for connection requests unless there is a natural question that arises from the hook. "soft_proposal" is almost never right for first contact.
- things_to_exclude: combine the CommonGroundReport's things_to_avoid with any additional cautions specific to this strategy.
- mention_property: must be false for all connection requests. Only true for warm leads or follow-up messages where context exists."""
