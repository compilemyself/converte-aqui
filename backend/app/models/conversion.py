from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, SmallInteger, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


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
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    image: Mapped["Image"] = relationship(back_populates="conversions")  # noqa: F821
