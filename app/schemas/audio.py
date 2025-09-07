from pydantic import BaseModel, HttpUrl
from typing import Optional
from datetime import datetime


class AudioUploadRequest(BaseModel):
    audio_url: HttpUrl
    webhook_url: Optional[HttpUrl] = None


class AudioUploadResponse(BaseModel):
    success: bool
    data: Optional[dict] = None
    error: Optional[str] = None


class ConversationResponse(BaseModel):
    conversation_id: int
    status: str
    audio_url: str
    local_file_path: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True