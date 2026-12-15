from pydantic import BaseModel, ConfigDict, Field
from typing import Optional
from datetime import datetime, timezone


class AnalysedProfile(BaseModel):
    """
    Structured analytical understanding of a LinkedIn profile.
    Produced by Phase 2 (ProfileAnalyser) from a RawProfile.
    Consumed by Phase 3 (common ground), Phase 4 (strategy), Phase 5 (message writer).
    """

    model_config = ConfigDict(protected_namespaces=())

    # Source reference
    profile_id: str
    full_name: str

    # ------------------------------------------------------------------ #
    # Professional identity
    # ------------------------------------------------------------------ #
    current_role: str = ""
    current_company: str = ""

    seniority_level: str = ""
    # Expected values: C-Suite | VP/Director | Senior Manager | Manager |
    #                  Senior IC | Founder/Co-Founder | Other

    industry: str = ""
    # Expected values: Technology | Finance | Healthcare | Construction |
    #                  Real Estate | Professional Services | Government |
    #                  Education | Other

    function: str = ""
    # Expected values: Engineering/Technology | Finance/Accounting |
    #                  Sales/Business Development | Operations |
    #                  Executive/Leadership | Marketing | Legal/Compliance | Other

    # ------------------------------------------------------------------ #
    # Career narrative
    # ------------------------------------------------------------------ #
    career_summary: str = ""
    # 2-3 sentences capturing the person's journey and who they are professionally

    years_experience_approx: int = 0

    career_trajectory: str = ""
    # Expected values: Steady corporate climb | Corporate → Entrepreneurship |
    #                  Industry pivot | Lateral move | Early career

    notable_employers: list[str] = Field(default_factory=list)
    # Recognisable companies worth mentioning in outreach

    career_highlights: list[str] = Field(default_factory=list)
    # 2-4 specific things that stand out: achievements, long tenures, transitions, leadership

    # ------------------------------------------------------------------ #
    # Background flags — key inputs for common ground discovery (Phase 3)
    # ------------------------------------------------------------------ #
    is_founder_or_entrepreneur: bool = False
    has_finance_or_accounting_background: bool = False
    has_technology_background: bool = False
    has_corporate_background: bool = False
    has_leadership_role: bool = False

    # ------------------------------------------------------------------ #
    # Education
    # ------------------------------------------------------------------ #
    highest_qualification: str = ""
    # Expected values: PhD | MBA | Master's | Bachelor's |
    #                  Professional Certification | Unknown

    alma_maters: list[str] = Field(default_factory=list)

    # ------------------------------------------------------------------ #
    # Content and voice — from about section + recent posts
    # ------------------------------------------------------------------ #
    post_themes: list[str] = Field(default_factory=list)
    # 3-5 topics they regularly write or share about

    communication_tone: str = ""
    # Expected values: Thought leader | Technical expert | Inspirational |
    #                  Conversational | Analytical

    values_and_interests: list[str] = Field(default_factory=list)
    # Values and interests visible from their profile and posts

    # ------------------------------------------------------------------ #
    # Outreach relevance for Prime Pursuit Properties
    # ------------------------------------------------------------------ #
    target_audience_fit: str = ""
    # Expected values: strong | moderate | weak

    fit_rationale: str = ""
    # 1-2 sentences explaining the fit score

    wealth_signals: list[str] = Field(default_factory=list)
    # Evidence of high income / wealth-building mindset:
    # seniority, company prestige, long tenures, posts about investment/finance

    # ------------------------------------------------------------------ #
    # Analysis metadata
    # ------------------------------------------------------------------ #
    analysed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    model_used: str = ""
    data_completeness: str = ""
    # Expected values: rich | moderate | sparse

    analyst_notes: str = ""
    # Caveats, observations, or special context for the message writer
