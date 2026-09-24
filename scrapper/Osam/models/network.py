from pydantic import BaseModel, Field, ConfigDict, model_validator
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

    @model_validator(mode="before")
    @classmethod
    def sanitize_fields(cls, data: Any) -> Any:
        if isinstance(data, dict):
            raw_uname = str(data.get("username") or "").strip().lstrip("@")
            raw_name = str(data.get("full_name") or "").strip()
            raw_uid = str(data.get("user_id") or "").strip()

            # Recover username if blank or placeholder
            if not raw_uname or raw_uname.lower() in ("profile.php", "unknown", "none", "null"):
                if raw_name and raw_name.lower() not in ("follower", "following", "facebook", "unknown", "none"):
                    raw_uname = raw_name
                elif raw_uid and raw_uid not in ("0", ""):
                    raw_uname = f"user_{raw_uid}"
                else:
                    raw_uname = "anonymous"

            if not raw_name:
                raw_name = raw_uname

            if not raw_uid or raw_uid == "0":
                raw_uid = raw_uname

            data["username"] = raw_uname
            data["full_name"] = raw_name
            data["user_id"] = raw_uid
        return data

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
