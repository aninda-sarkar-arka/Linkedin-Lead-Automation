from pydantic import BaseModel, ConfigDict, Field
from typing import Optional
from datetime import datetime, timezone


class OutreachStrategy(BaseModel):
    """
    Phase 4 output — a concrete blueprint for how to approach a LinkedIn target.

    This is NOT a message. It tells Phase 5 (message writer) exactly:
    - what type of message to write
    - what tone to use
    - what ONE thing to lead with
    - what length to aim for
    - what to include and exclude

    Produced by StrategyBuilder from AnalysedProfile + CommonGroundReport.
    """

    model_config = ConfigDict(protected_namespaces=())

    # Source reference
    profile_id: str
    full_name: str

    # ------------------------------------------------------------------ #
    # Message type
    # ------------------------------------------------------------------ #
    message_type: str = "connection_request"
    # "connection_request" — LinkedIn note with connection request (≤300 chars)
    # "inmail"            — standalone InMail (up to 2000 chars, no connection needed)
    # "follow_up"         — message after connection accepted

    char_limit: Optional[int] = 300
    # 300 for connection_request, None for inmail / follow_up

    # ------------------------------------------------------------------ #
    # Tone and positioning
    # ------------------------------------------------------------------ #
    tone: str = ""
    # "peer-to-peer"      — talking as an equal; both have similar corporate/professional backgrounds
    # "admirer"           — Shabab admires the target's work or mission
    # "curious-follower"  — Shabab follows their content and found it interesting

    # ------------------------------------------------------------------ #
    # Opening move — how to start the message
    # ------------------------------------------------------------------ #
    opening_move: str = ""
    # "shared_background"          — lead with something they have in common
    # "reference_their_content"    — start by mentioning a specific post or idea they shared
    # "reference_achievement"      — acknowledge a specific career milestone or company
    # "ask_question"               — open with a genuine question about their work or thinking
    # "make_observation"           — open with a thoughtful observation about their space or journey

    # ------------------------------------------------------------------ #
    # What to say
    # ------------------------------------------------------------------ #
    primary_hook: str = ""
    # The single talking point to anchor the message on.
    # Must be specific — references actual data from the profile.
    # e.g. "Both built careers in corporate finance before pivoting"

    secondary_hook: str = ""
    # Optional supporting detail to add if length allows.
    # Leave empty for connection requests (too short for two hooks).

    personalisation_element: str = ""
    # Specific thing to mention: a post title, an achievement, a company, a career transition.
    # e.g. "Their recent post about AI in enterprise" or "Their 12-year tenure at Microsoft"

    mention_property: bool = False
    # Almost always False for first contact. True only for warm/referral leads.

    # ------------------------------------------------------------------ #
    # Call to action
    # ------------------------------------------------------------------ #
    call_to_action: str = ""
    # "connect_only"     — just ask to connect, no ask beyond that
    # "ask_question"     — end with a genuine question to invite response
    # "invite_response"  — softly invite them to share their thoughts
    # "soft_proposal"    — very soft intro of what Shabab does (only for warm/strong fit)

    # ------------------------------------------------------------------ #
    # Guardrails for the writer
    # ------------------------------------------------------------------ #
    things_to_include: list[str] = Field(default_factory=list)
    # Specific elements that must appear in the message.
    # e.g. ["reference their corporate finance background", "mention empowerment theme"]

    things_to_exclude: list[str] = Field(default_factory=list)
    # Hard rules for what NOT to say.
    # e.g. ["don't mention property", "don't reference their net worth", "no compliments about their company size"]

    # ------------------------------------------------------------------ #
    # Rationale (for human review)
    # ------------------------------------------------------------------ #
    strategy_rationale: str = ""
    # 2-3 sentences explaining WHY this strategy was chosen for this person.
    # Used by human reviewer to sanity-check before Phase 5 runs.

    # ------------------------------------------------------------------ #
    # Metadata
    # ------------------------------------------------------------------ #
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    model_used: str = ""
