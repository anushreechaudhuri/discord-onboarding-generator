"""Pydantic models for the pipeline.

Two groups:
- Normalized workspace models: what any parser (Discord, Slack) must produce.
- LLM output schemas: what the generation step must return. These have no
  author-name fields, so personal identifiers can't appear in artifacts
  by construction.
"""

from enum import Enum

from pydantic import BaseModel, Field


# --- Normalized workspace models (parser output) ---


class MessageSample(BaseModel):
    author: str = Field(description="Pseudonym like 'member-3', never a real handle")
    timestamp: str
    content: str
    is_pinned: bool = False
    is_bot: bool = False
    reaction_emoji: list[str] = []


class ChannelStats(BaseModel):
    message_count: int
    distinct_authors: int
    first_message: str | None = None
    last_message: str | None = None
    top_reactions: list[str] = []
    pinned_count: int = 0


class ChannelSummary(BaseModel):
    name: str
    category: str | None = None
    topic: str | None = None
    stats: ChannelStats
    samples: list[MessageSample] = []


class WorkspaceSummary(BaseModel):
    name: str
    channel_count: int
    categories: list[str]
    channels: list[ChannelSummary]


# --- LLM output schemas ---


class ActivityLevel(str, Enum):
    high = "high"
    moderate = "moderate"
    low = "low"
    inactive = "inactive"


class Recommendation(str, Enum):
    default = "default"
    team_specific = "team_specific"
    needs_review = "needs_review"


class Confidence(str, Enum):
    high = "high"
    medium = "medium"
    low = "low"


class ChannelManifestEntry(BaseModel):
    name: str
    category: str | None = None
    purpose: str = Field(description="One sentence on what the channel is actually used for, based on observed activity")
    activity: ActivityLevel
    recommendation: Recommendation = Field(description="Whether a new starter should join by default, or it's team/role-specific, or a human needs to decide")
    evidence: str = Field(description="Brief, qualified justification citing observed signals (volume, topic, posting pattern). No names or quotes of individuals.")
    confidence: Confidence


class ChannelsManifest(BaseModel):
    workspace: str
    generated_note: str = Field(description="One sentence stating this is a draft inferred from workspace activity, for human review")
    entries: list[ChannelManifestEntry]


class NormsSection(BaseModel):
    heading: str
    bullets: list[str] = Field(description="Short, concrete norms. Each must be grounded in observed usage and qualified where inference is uncertain.")


class NormsGuide(BaseModel):
    title: str
    intro: str = Field(description="2-3 sentences: what this guide is, that it's a draft inferred from public-channel activity")
    sections: list[NormsSection]
    limitations: list[str] = Field(description="What couldn't be inferred from the export (DMs, private channels, read activity) and therefore needs a human to fill in")
