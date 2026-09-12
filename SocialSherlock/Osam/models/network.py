from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List, Any

class UserNetworkItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    user_id: str
    username: str
    full_name: Optional[str] = None
    profile_pic_url: Optional[str] = None
    profile_pic_local: Optional[str] = None
    bio: Optional[str] = None
    is_verified: bool = False
    is_private: bool = False
    followers_count: Optional[int] = 0
    following_count: Optional[int] = 0
    relationship_type: str = "follower"  # follower / following / member / admin
    scraped_at: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(by_alias=True)

class TwitterList(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    list_id: str
    name: str
    description: Optional[str] = None
    member_count: Optional[int] = 0
    subscriber_count: Optional[int] = 0
    creator_username: Optional[str] = None
    creator_user_id: Optional[str] = None
    is_private: bool = False
    created_at: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(by_alias=True)
