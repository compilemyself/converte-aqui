from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.conversion import ConversionRead


class ImageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    original_filename: str
    format: str
    mime_type: str
    size_bytes: int
    width: int
    height: int
    uploaded_at: datetime
    download_url: str | None = None


class ImageUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=255)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("O nome não pode ficar vazio.")
        return normalized


class ImageDetail(ImageRead):
    conversions: list[ConversionRead] = Field(default_factory=list)