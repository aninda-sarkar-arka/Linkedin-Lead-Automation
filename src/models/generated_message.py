from pydantic import BaseModel, ConfigDict, Field
from typing import Optional
from datetime import datetime, timezone


class GeneratedMessage(BaseModel):
    """
    Phase 5 output — the actual LinkedIn message text, ready to send.

    Produced by MessageWriter from an OutreachStrategy (Phase 4).
    The char_count and within_limit fields are set by the writer after
    generation so the caller never has to re-count.
    """

    model_config = ConfigDict(protected_namespaces=())

    # Source reference
    profile_id: str
    full_name: str

    # ------------------------------------------------------------------ #
    # Message content
    # ------------------------------------------------------------------ #
    message_type: str = "connection_request"
    message_text: str = ""
    char_count: int = 0
    char_limit: Optional[int] = 300
    within_limit: bool = True

    # ------------------------------------------------------------------ #
    # Quality note
    # ------------------------------------------------------------------ #
    confidence_note: str = ""
    # 1-2 sentences: how well the message follows the strategy,
    # any trade-offs made (e.g. secondary hook dropped to fit char limit).

    # ------------------------------------------------------------------ #
    # Metadata
    # ------------------------------------------------------------------ #
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    model_used: str = ""
