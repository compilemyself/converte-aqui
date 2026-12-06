from datetime import datetime

from pydantic import BaseModel


class ConversionRead(BaseModel):
    id: int
    image_id: int
    output_format: str
    quality: int | None
    quality_mode: str = "manual"
    psnr_db: float | None = None
    psnr_exact_match: bool | None = None
    psnr_target_db: float | None = None
    psnr_target_met: bool | None = None
    target_width: int | None
    target_height: int | None
    resize_mode: str | None
    output_size_bytes: int
    created_at: datetime
    download_url: str