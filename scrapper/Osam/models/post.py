from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List, Any
from .comment import Comment

class Liker(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    username: str
    full_name: Optional[str] = None
    user_id: Optional[str] = "0"
    profile_pic_url: Optional[str] = None
    description: Optional[str] = None
    followers_count: Optional[int] = None
    is_verified: bool = False

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(by_alias=True)

class Engagement(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    like_count: Optional[int] = 0
    comment_count: Optional[int] = 0
    share_count: Optional[int] = None  # Maps to retweet_count for X, forwards for TG
    retweet_count: Optional[int] = None
    quote_count: Optional[int] = None
    bookmark_count: Optional[int] = None
    save_count: Optional[int] = None
    play_count: Optional[int] = None
    view_count: Optional[int] = None
    reactions_breakdown: Optional[dict[str, int]] = Field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(by_alias=True)

class MediaItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    media_index: int
    media_type: str  # photo / video / animated_gif
    media_url: str
    local_path: str
    width: Optional[int] = None
    height: Optional[int] = None
    duration_sec: Optional[float] = None
    video_info: Optional[dict] = None  # duration_ms, aspect_ratio, mp4_urls, m3u8_url
    media_view_count: Optional[int] = None
    alt_text: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(by_alias=True)

class PollOption(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    option_id: Optional[int] = None
    label: str
    votes: Optional[int] = 0
    percentage: Optional[float] = 0.0
    is_winner: bool = False

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(by_alias=True)

class PollData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    question: str
    poll_type: str = "poll"  # poll / quiz / anonymous
    total_votes: Optional[int] = 0
    is_closed: bool = False
    options: List[PollOption] = Field(default_factory=list)
    end_time: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(by_alias=True)

class DocumentItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    document_id: Optional[str] = None
    file_name: str
    file_size_bytes: Optional[int] = None
    file_size_formatted: Optional[str] = None
    mime_type: Optional[str] = None
    file_url: str
    local_path: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(by_alias=True)

class CommunityNote(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    note_id: Optional[str] = None
    text: str
    state: str = "displayed"  # displayed / rating_in_progress
    source_urls: List[str] = Field(default_factory=list)
    created_at: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(by_alias=True)

class LocationData(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    name: Optional[str] = None           # e.g. "Times Square, New York"
    place_id: Optional[str] = None       # Platform-specific Place ID / PK
    latitude: Optional[float] = None     # GPS Latitude
    longitude: Optional[float] = None    # GPS Longitude
    city: Optional[str] = None           # City Name
    state: Optional[str] = None          # State / Region
    country: Optional[str] = None        # Country Name
    country_code: Optional[str] = None   # e.g. "US", "FR"
    street_address: Optional[str] = None # Physical address
    bounding_box: Optional[Any] = None   # Coordinates polygon (e.g. from X)

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(by_alias=True)

class Post(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    post_id: str = Field(..., alias="post_id")
    post_url: str
    post_type: str  # photo / video / text / quote / reply / carousel / poll / document
    author_username: Optional[str] = None
    author_name: Optional[str] = None
    caption: Optional[str] = None  # full_text
    lang: Optional[str] = None
    source: Optional[str] = None
    is_quote_status: bool = False
    is_repost: bool = False
    original_post_url: Optional[str] = None
    is_reply: bool = False
    in_reply_to_tweet_id: Optional[str] = None
    in_reply_to_user_id: Optional[str] = None
    conversation_id: Optional[str] = None
    possibly_sensitive: bool = False
    hashtags: List[str] = Field(default_factory=list)
    mentions: List[str] = Field(default_factory=list)
    user_mentions: List[dict] = Field(default_factory=list)  # list of {username, user_id}
    urls: List[dict] = Field(default_factory=list)  # list of {url, expanded_url, display_url}
    posted_at: str  # ISO 8601 string
    engagement: Engagement
    media: List[MediaItem] = Field(default_factory=list)
    comments: List[Comment] = Field(default_factory=list)
    likers: List[Liker] = Field(default_factory=list)
    reposters: List[Liker] = Field(default_factory=list)
    quote_tweets: List[Any] = Field(default_factory=list)
    
    # Advanced OSINT, Geo & Telemetry Extensions
    location: Optional[LocationData] = None
    poll: Optional[PollData] = None
    documents: List[DocumentItem] = Field(default_factory=list)
    community_notes: List[CommunityNote] = Field(default_factory=list)
    author_signature: Optional[str] = None
    is_edited: bool = False
    edited_at: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(by_alias=True)
