from pydantic import BaseModel, ConfigDict, Field
from typing import Optional
from datetime import datetime, timezone


class SendResult(BaseModel):
    """
    Phase 7 output — the outcome of attempting to send a LinkedIn message.

    Produced by MessageSender from a QualityReport (Phase 6).
    The action field records what actually happened.
    """

    model_config = ConfigDict(protected_namespaces=())

    # Source reference
    profile_id: str
    full_name: str
    message_type: str = "connection_request"

    # The exact message text that was (or would have been) sent
    message_text: str = ""

    # Outcome
    action: str = "pending"
    # "sent"      — invitation sent successfully
    # "skipped"   — human chose to skip, or already connected / pending
    # "cancelled" — human cancelled in the approval prompt
    # "failed"    — browser error (button not found, navigation failed, etc.)

    reason: str = ""  # one-line explanation of the action

    # Metadata
    sent_at: Optional[datetime] = None  # set only when action == "sent"
