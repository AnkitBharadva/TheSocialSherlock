from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List, Any

class Reply(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    reply_id: str = Field(..., alias="reply_id")
    username: str
    user_id: Optional[str] = "0"
    profile_pic_url: Optional[str] = None
    text: Optional[str] = ""
    posted_at: Optional[str] = None  # ISO 8601 string
    like_count: Optional[int] = 0
    replied_to_user: Optional[str] = None
    # Comment media (image comment — Instagram's new feature)
    media_url: Optional[str] = None        # Remote URL of image attached to the reply
    media_local_path: Optional[str] = None # Local path e.g. comment_media/<reply_id>_image.jpg
    # GIF / animated sticker
    gif_url: Optional[str] = None          # Remote URL of GIF/sticker
    gif_local_path: Optional[str] = None   # Local path e.g. comment_media/<reply_id>_gif.gif

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(by_alias=True)

class Comment(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    comment_id: str = Field(..., alias="comment_id")
    username: str
    user_id: Optional[str] = "0"
    profile_pic_url: Optional[str] = None
    is_verified: bool = False
    is_author: bool = False
    text: Optional[str] = ""
    posted_at: Optional[str] = None  # ISO 8601 string
    like_count: Optional[int] = 0
    reply_count: Optional[int] = 0
    is_reply: bool = False
    parent_comment_id: Optional[str] = None
    mentions: List[str] = Field(default_factory=list)
    replies: List[Reply] = Field(default_factory=list)
    # Comment media (image comment — Instagram's new feature)
    media_url: Optional[str] = None        # Remote URL of image attached to the comment
    media_local_path: Optional[str] = None # Local path e.g. comment_media/<comment_id>_image.jpg
    # GIF / animated sticker
    gif_url: Optional[str] = None          # Remote URL of GIF/sticker
    gif_local_path: Optional[str] = None   # Local path e.g. comment_media/<comment_id>_gif.gif

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(by_alias=True)
