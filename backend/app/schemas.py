from typing import Literal

from pydantic import BaseModel, Field


class UploadUrlRequest(BaseModel):
    filename: str
    mime_type: str
    size_bytes: int = Field(ge=1)


class CreateItemRequest(BaseModel):
    file_key: str | None = None
    text: str | None = None
    url: str | None = None
    filename: str | None = None
    mime_type: str | None = None
    source: str | None = "manual"
    context_text: str | None = None
    context_audio_key: str | None = None


class QueryRequest(BaseModel):
    text: str
    session_id: str | None = None
    language: str | None = None
    input_mode: Literal["voice", "text"] = "text"


class NextRequest(BaseModel):
    rejected_item_id: str | None = None


class FeedbackRequest(BaseModel):
    item_id: str
    action: Literal["selected", "rejected", "opened", "copied", "shared"]


class SpeakRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2500)
    language: str = "en-IN"


class SettingsPatch(BaseModel):
    voice_enabled: bool | None = None
    show_confidence: bool | None = None
    preferred_language: str | None = None


class SeedRequest(BaseModel):
    reset: bool = True
    process_with_ai: bool = False
