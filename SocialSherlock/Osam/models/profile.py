from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List, Any
from .post import Post

class Identity(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    username: str
    full_name: Optional[str] = None
    user_id: Optional[str] = "0"
    profile_pic_url: Optional[str] = None
    profile_pic_local: Optional[str] = None
    profile_banner_url: Optional[str] = None
    profile_banner_local: Optional[str] = None
    is_verified: bool = False
    verified_type: Optional[str] = None  # Blue, Gold, Grey, None
    account_type: str = "personal"  # personal / creator / business
    external_url: Optional[str] = None
    location: Optional[str] = None
    pinned_tweet_id: Optional[str] = None
    created_at: Optional[str] = None  # ISO 8601 string

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(by_alias=True)

class BioStats(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    bio: Optional[str] = None
    follower_count: Optional[int] = 0
    following_count: Optional[int] = 0
    post_count: Optional[int] = 0
    media_count: Optional[int] = 0
    listed_count: Optional[int] = 0
    is_private: bool = False
    is_business: bool = False
    category: Optional[str] = None
    scraped_at: Optional[str] = None  # ISO 8601 string

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(by_alias=True)

class UserProfile(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    identity: Identity
    bio_stats: BioStats
    posts: List[Post] = Field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(by_alias=True)
