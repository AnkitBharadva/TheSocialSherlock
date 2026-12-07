from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List, Any

class StoryItem(BaseModel):
    """Canonical schema for 24-hour active ephemeral stories across Instagram & Facebook."""
    model_config = ConfigDict(populate_by_name=True)

    story_id: str
    media_type: str = "photo"  # photo / video
    media_url: str
    local_path: Optional[str] = None
    expiring_at: Optional[str] = None  # ISO 8601 UTC
    posted_at: Optional[str] = None    # ISO 8601 UTC
    caption: Optional[str] = None
    story_mentions: List[str] = Field(default_factory=list)
    story_links: List[str] = Field(default_factory=list)
    duration_sec: Optional[float] = None
    width: Optional[int] = None
    height: Optional[int] = None

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(by_alias=True)

class HighlightAlbum(BaseModel):
    """Canonical schema for permanently curated story highlight albums (Instagram)."""
    model_config = ConfigDict(populate_by_name=True)

    highlight_id: str
    title: str
    cover_media_url: Optional[str] = None
    cover_local_path: Optional[str] = None
    media_count: int = 0
    created_at: Optional[str] = None
    stories: List[StoryItem] = Field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(by_alias=True)
