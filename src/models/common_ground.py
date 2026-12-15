from pydantic import BaseModel, ConfigDict, Field
from datetime import datetime, timezone


class TalkingPoint(BaseModel):
    """A single genuine point of common ground between Shabab and the target."""

    angle: str
    # Category: e.g. "Finance background" | "Corporate career" | "Entrepreneurship" |
    #           "Content interests" | "Shared values" | "Education" | "Location"

    detail: str
    # Specific overlap — must reference actual data from both profiles.
    # e.g. "Both have corporate finance backgrounds: Shabab as a CA, target as CFO at Goldman"
    # NOT: "Both value success" or "Both are professionals"

    strength: str
    # "strong"   — directly relevant, specific, can anchor the entire message
    # "moderate" — real but less central, useful as a supporting detail
    # "weak"     — a stretch, use only if no stronger hooks exist

    source: str
    # Where the evidence came from: "career" | "education" | "posts" | "values" | "location"


class CommonGroundReport(BaseModel):
    """
    Phase 3 output — specific, genuine common ground between Shabab and a LinkedIn target.
    Feeds directly into Phase 4 (outreach strategy) and Phase 5 (message writer).
    """

    model_config = ConfigDict(protected_namespaces=())

    # Source reference
    profile_id: str
    full_name: str

    # Core output — ordered strongest first
    talking_points: list[TalkingPoint] = Field(default_factory=list)

    strongest_hook: str = ""
    # Single sentence — the single best opening angle for the message.
    # Must be specific and reference something real.
    # e.g. "Both Shabab and [name] built their careers in corporate finance before pivoting."

    outreach_angle: str = ""
    # The overall framing for how Shabab should position himself:
    # "finance peer" | "fellow corporate professional" | "fellow entrepreneur" |
    # "tech industry admirer" | "content follower" | "fellow Australian professional"

    personalisation_score: int = 0
    # 1 = barely anything in common, message will be mostly generic
    # 3 = moderate hooks, decent personalisation possible
    # 5 = rich common ground, message can feel like it was written by someone who really knows them

    things_to_avoid: list[str] = Field(default_factory=list)
    # Specific things NOT to say in the message — overclaims, clichés, or topics that could feel invasive

    # Metadata
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    model_used: str = ""
