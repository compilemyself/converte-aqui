from datetime import datetime
from typing import Any

from sqlalchemy import JSON, BigInteger, DateTime, ForeignKey, Integer, SmallInteger, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


# representa cada resultado derivado de uma imagem; os parâmetros e métricas ficam no banco, enquanto o arquivo permanece no Supabase Storage.
class Conversion(Base):
    __tablename__ = "conversions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    image_id: Mapped[int] = mapped_column(ForeignKey("images.id", ondelete="CASCADE"))
    output_path: Mapped[str] = mapped_column(String(500))
    output_format: Mapped[str] = mapped_column(String(10))
    quality: Mapped[int | None] = mapped_column(SmallInteger)
    target_width: Mapped[int | None] = mapped_column(Integer)
    target_height: Mapped[int | None] = mapped_column(Integer)
    resize_mode: Mapped[str | None] = mapped_column(String(20))
    output_size_bytes: Mapped[int] = mapped_column(BigInteger)
    params: Mapped[dict[str, Any] | None] = mapped_column(JSON().with_variant(JSONB(), "postgresql"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    image: Mapped["Image"] = relationship(back_populates="conversions")  # noqa: F821