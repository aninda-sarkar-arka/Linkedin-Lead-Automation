from pydantic import BaseModel, ConfigDict, Field
from datetime import datetime, timezone


class QualityReport(BaseModel):
    """
    Phase 6 output — QC review of a generated LinkedIn message.

    Produced by QualityChecker from a GeneratedMessage (Phase 5) and an
    OutreachStrategy (Phase 4). The passed field determines whether the
    message is ready to send.

    If passed is False after the rewrite loop, the message should be
    manually reviewed before use.
    """

    model_config = ConfigDict(protected_namespaces=())

    # Source reference
    profile_id: str
    full_name: str
    message_type: str = "connection_request"

    # Final message text (may differ from Phase 5 output if rewritten by QC loop)
    message_text: str = ""

    # Overall verdict
    passed: bool = False
    overall_score: int = 0  # 1-10; ≥7 required to pass

    # Dimension scores (1-10; higher is always better)
    spam_score: int = 0            # 10 = zero spam signals; ≥6 required to pass
    personalisation_score: int = 0
    tone_score: int = 0
    natural_flow_score: int = 0
    grammar_score: int = 0

    # Boolean checks
    has_common_ground_mention: bool = False
    has_soft_intro: bool = False
    no_hard_sell: bool = True       # must be True to pass

    # Feedback
    issues: list[str] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    reviewer_note: str = ""

    # Rewrite tracking
    rewrite_count: int = 0

    # Metadata
    checked_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    model_used: str = ""
