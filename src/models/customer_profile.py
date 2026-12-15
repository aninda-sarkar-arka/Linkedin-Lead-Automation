from pydantic import BaseModel, ConfigDict, Field
from datetime import datetime, timezone
from src.models.profile import RawProfile, RecentPost


class WritingStyle(BaseModel):
    """
    Analysis of the customer's LinkedIn writing style.
    Used by Phase 5 (message writer) to generate outreach in the customer's voice.
    """
    model_config = ConfigDict(protected_namespaces=())

    tone: str = ""
    # e.g. "conversational and direct" | "professional and formal" | "inspirational"

    avg_post_length: str = ""
    # "short (<80 words)" | "medium (80–200 words)" | "long (200+ words)"

    uses_emojis: bool = False
    uses_hashtags: bool = False
    uses_bullet_points: bool = False
    uses_questions: bool = False  # Ends posts with a question to audience

    opening_patterns: list[str] = Field(default_factory=list)
    # e.g. ["Starts with a bold statement", "Opens with a personal anecdote"]

    closing_patterns: list[str] = Field(default_factory=list)
    # e.g. ["Ends with a call to action", "Closes with a question"]

    vocabulary_level: str = ""
    # "plain english" | "business jargon" | "technical" | "mixed"

    example_phrases: list[str] = Field(default_factory=list)
    # 3–5 verbatim phrases extracted from posts that are characteristic of their voice

    style_summary: str = ""
    # 2–3 sentence overall description for the message writer to use as a guide

    model_used: str = ""
    analysed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class CustomerProfile(BaseModel):
    """
    Phase 0 output — the outreach sender's own LinkedIn profile + writing style.
    Stored as data/customer_profile.json and used across all phases.
    """
    model_config = ConfigDict(protected_namespaces=())

    # Identity (mirrors RawProfile fields for the customer)
    linkedin_url: str = ""
    full_name: str = ""
    headline: str = ""
    location: str = ""
    about: str = ""

    # Their own posts (source of writing style analysis)
    recent_posts: list[RecentPost] = Field(default_factory=list)

    # Writing style extracted from their posts
    writing_style: WritingStyle = Field(default_factory=WritingStyle)

    scraped_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
