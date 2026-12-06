from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

OutputFormat = Literal["jpeg", "png", "webp"]
AspectRatio = Literal["1:1", "4:3", "3:2", "16:9", "3:4", "2:3", "9:16"]
QualityMode = Literal["manual", "psnr"]


class ProcessingParams(BaseModel):
    output_format: OutputFormat
    quality: int = Field(default=80, ge=1, le=95)
    quality_mode: QualityMode = "manual"
    psnr_target_db: float | None = Field(default=None, ge=20, le=50)
    lossless: bool = False
    width: int | None = Field(default=None, ge=1, le=8000)
    height: int | None = Field(default=None, ge=1, le=8000)
    fit: Literal["contain", "cover"] = "contain"
    aspect_ratio: AspectRatio | None = None
    reference_dimension: Literal["width", "height"] = "width"
    reference_size: int | None = Field(default=None, ge=1, le=8000)
    allow_upscale: bool = False

    @field_validator("output_format", mode="before")
    @classmethod
    def normalize_output_format(cls, value: object) -> object:
        if isinstance(value, str) and value.lower() == "jpg":
            return "jpeg"
        if isinstance(value, str):
            return value.lower()
        return value

    @model_validator(mode="after")
    def validate_processing_options(self) -> "ProcessingParams":
        has_dimensions = self.width is not None or self.height is not None
        if self.aspect_ratio is not None and has_dimensions:
            raise ValueError("Use aspect_ratio com reference_size, ou width/height, nunca os dois.")
        if self.reference_size is not None and self.aspect_ratio is None:
            raise ValueError("reference_size só é válido junto com aspect_ratio.")
        if self.fit != "contain" and not (self.width is not None and self.height is not None):
            raise ValueError("fit só pode ser usado quando width e height forem informados.")
        if self.quality_mode == "psnr":
            if self.psnr_target_db is None:
                raise ValueError("Informe psnr_target_db para usar o modo PSNR.")
            if self.output_format not in {"jpeg", "webp"} or self.lossless:
                raise ValueError("O modo PSNR só está disponível para JPEG e WebP com perdas.")
        elif self.psnr_target_db is not None:
            raise ValueError("psnr_target_db só pode ser usado no modo PSNR.")
        return self