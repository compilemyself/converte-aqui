import logging
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.processing_limit import acquire_processing_slot
from app.core.rate_limit import rate_limiter
from app.db.session import get_db
from app.models import Conversion, Image, User
from app.schemas.conversion import ConversionRead
from app.schemas.processing import ProcessingParams
from app.services.image_processing import (
    FORMAT_EXTENSIONS,
    FORMAT_MIME_TYPES,
    ImageTooLargeError,
    InvalidImageError,
    UnsupportedFormatError,
    process_image,
)
from app.services.storage import FileStorage, get_file_storage

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Conversões"])


def _conversion_read(conversion: Conversion) -> ConversionRead:
    return ConversionRead(
        id=conversion.id,
        image_id=conversion.image_id,
        output_format=conversion.output_format,
        quality=conversion.quality,
        target_width=conversion.target_width,
        target_height=conversion.target_height,
        resize_mode=conversion.resize_mode,
        output_size_bytes=conversion.output_size_bytes,
        created_at=conversion.created_at,
        download_url=f"/api/v1/conversions/{conversion.id}/download",
    )


def _owned_conversion(db: Session, conversion_id: int, user_id: int) -> Conversion:
    conversion = db.scalar(
        select(Conversion)
        .join(Image, Image.id == Conversion.image_id)
        .where(Conversion.id == conversion_id, Image.user_id == user_id)
    )
    if conversion is None:
        raise HTTPException(status_code=404, detail="Conversão não encontrada.")
    return conversion


def _download_name(filename: str, output_format: str) -> str:
    stem = Path(filename.replace("\\", "/")).name.rsplit(".", 1)[0].strip()
    if not stem or stem in {".", ".."}:
        stem = "imagem"
    extension = FORMAT_EXTENSIONS[output_format]
    return f"{stem}-convertida.{extension}"


@router.post(
    "/images/{image_id}/conversions",
    response_model=ConversionRead,
    status_code=status.HTTP_201_CREATED,
)
def create_conversion(
    image_id: int,
    params: ProcessingParams,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    storage: FileStorage = Depends(get_file_storage),
    processing_slot: None = Depends(acquire_processing_slot),
) -> ConversionRead:
    rate_limiter.check("image-conversion", str(current_user.id), limit=20, window_seconds=600)
    image = db.scalar(
        select(Image).where(Image.id == image_id, Image.user_id == current_user.id)
    )
    if image is None:
        raise HTTPException(status_code=404, detail="Imagem não encontrada.")
    try:
        source_path = storage.resolve(image.storage_path)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Arquivo original não encontrado.") from exc
    if not source_path.is_file():
        raise HTTPException(status_code=404, detail="Arquivo original não encontrado.")

    extension = FORMAT_EXTENSIONS[params.output_format]
    relative_path, destination_path = storage.new_converted_path(extension)
    try:
        result = process_image(source_path, destination_path, params)
    except ImageTooLargeError as exc:
        storage.delete(relative_path)
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except UnsupportedFormatError as exc:
        storage.delete(relative_path)
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    except InvalidImageError as exc:
        storage.delete(relative_path)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ValueError as exc:
        storage.delete(relative_path)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        storage.delete(relative_path)
        logger.exception("Falha inesperada durante o processamento da imagem.")
        raise HTTPException(status_code=500, detail="Não foi possível processar a imagem.") from exc

    resize_mode = params.fit if params.width is not None and params.height is not None else (
        "cover" if params.aspect_ratio is not None else None
    )
    conversion = Conversion(
        image_id=image.id,
        output_path=relative_path,
        output_format=params.output_format,
        quality=result.quality,
        target_width=result.width,
        target_height=result.height,
        resize_mode=resize_mode,
        output_size_bytes=result.size_bytes,
        params=params.model_dump(mode="json"),
    )
    try:
        db.add(conversion)
        db.commit()
        db.refresh(conversion)
    except Exception as exc:
        db.rollback()
        storage.delete(relative_path)
        logger.exception("Falha ao registrar a conversão no banco de dados.")
        raise HTTPException(status_code=500, detail="Não foi possível registrar a conversão.") from exc
    return _conversion_read(conversion)


@router.get("/conversions", response_model=list[ConversionRead])
def list_conversions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ConversionRead]:
    conversions = db.scalars(
        select(Conversion)
        .join(Image, Image.id == Conversion.image_id)
        .where(Image.user_id == current_user.id)
        .order_by(Conversion.created_at.desc(), Conversion.id.desc())
    ).all()
    return [_conversion_read(item) for item in conversions]


@router.get("/conversions/{conversion_id}", response_model=ConversionRead)
def get_conversion(
    conversion_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ConversionRead:
    return _conversion_read(_owned_conversion(db, conversion_id, current_user.id))


@router.delete("/conversions/{conversion_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversion(
    conversion_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    storage: FileStorage = Depends(get_file_storage),
) -> Response:
    conversion = _owned_conversion(db, conversion_id, current_user.id)
    output_path = conversion.output_path
    try:
        db.delete(conversion)
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.exception("Falha ao excluir a conversão no banco de dados.")
        raise HTTPException(status_code=500, detail="Não foi possível excluir a conversão.") from exc
    storage.delete(output_path)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/conversions/{conversion_id}/download")
def download_conversion(
    conversion_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    storage: FileStorage = Depends(get_file_storage),
) -> FileResponse:
    conversion = _owned_conversion(db, conversion_id, current_user.id)
    image = db.get(Image, conversion.image_id)
    if image is None:
        raise HTTPException(status_code=404, detail="Conversão não encontrada.")
    try:
        path = storage.resolve(conversion.output_path)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Arquivo convertido não encontrado.") from exc
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Arquivo convertido não encontrado.")
    return FileResponse(
        path,
        media_type=FORMAT_MIME_TYPES[conversion.output_format],
        filename=_download_name(image.original_filename, conversion.output_format),
    )