from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ImageRead(BaseModel):
    """Dados de uma imagem devolvidos pela API em JSON."""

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
