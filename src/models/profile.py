from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime, timezone


class ExperienceEntry(BaseModel):
    title: str = ""
    company: str = ""
    duration: str = ""
    description: str = ""


class EducationEntry(BaseModel):
    institution: str = ""
    degree: str = ""
    field: str = ""
    years: str = ""


class RecentPost(BaseModel):
    text: str = ""
    engagement: str = ""
    is_repost: bool = False
    image_description: str = ""  # Gemini vision description if post contains an image


class RawProfile(BaseModel):
    url: str
    scraped_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    # Identity
    full_name: str = ""
    headline: str = ""
    location: str = ""
    connection_degree: str = ""

    # About
    about: str = ""

    # Work history
    experience: list[ExperienceEntry] = Field(default_factory=list)

    # Education
    education: list[EducationEntry] = Field(default_factory=list)

    # Certifications
    certifications: list[str] = Field(default_factory=list)

    # Recent activity
    recent_posts: list[RecentPost] = Field(default_factory=list)

    # Mutual / social signals
    mutual_connections: int = 0
    mutual_connections_label: str = ""

    # Skills (visible on profile)
    skills: list[str] = Field(default_factory=list)

    # Meta
    profile_id: Optional[str] = None  # extracted from URL slug
    extraction_errors: list[str] = Field(default_factory=list)

    def linkedin_id_from_url(self) -> str:
        parts = self.url.rstrip("/").split("/")
        try:
            in_idx = parts.index("in")
            return parts[in_idx + 1]
        except (ValueError, IndexError):
            return "unknown"
