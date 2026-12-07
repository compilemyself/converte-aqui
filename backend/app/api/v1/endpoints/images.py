import logging
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.processing_limit import acquire_processing_slot
from app.core.rate_limit import rate_limiter
from app.db.session import get_db
from app.models import Conversion, Image, User
from app.schemas.conversion import ConversionRead
from app.schemas.image import ImageDetail, ImageRead, ImageUpdate
from app.services.image_processing import ImageTooLargeError, InvalidImageError, UnsupportedFormatError
from app.services.storage import (
    InvalidStoragePathError,
    StorageOperationError,
    SupabaseStorage,
    UploadTooLargeError,
    get_storage,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/images", tags=["Imagens"])


def _download_name(filename: str, image_format: str) -> str:
    stem = Path(filename.replace("\\", "/")).name.rsplit(".", 1)[0].strip()
    if not stem or stem in {".", ".."}:
        stem = "imagem"
    extension = {"jpeg": "jpg", "png": "png", "webp": "webp"}[image_format]
    return f"{stem}.{extension}"


def _attachment_response(content: bytes, mime_type: str, filename: str) -> Response:
    return Response(
        content=content,
        media_type=mime_type,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )


def _image_read(image: Image) -> ImageRead:
    return ImageRead.model_validate(image).model_copy(
        update={"download_url": f"/api/v1/images/{image.id}/download"}
    )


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


# centraliza a consulta por imagem e usuário; conhecer um ID não é suficiente para acessar um arquivo de outra conta.
def _owned_image(db: Session, image_id: int, user_id: int, with_conversions: bool = False) -> Image:
    statement = select(Image).where(Image.id == image_id, Image.user_id == user_id)
    if with_conversions:
        statement = statement.options(selectinload(Image.conversions))
    image = db.scalar(statement)
    if image is None:
        raise HTTPException(status_code=404, detail="Imagem não encontrada.")
    return image


# tenta recuperar os objetos remotos caso a exclusão não seja confirmada também no banco de dados.
def _restore_after_failed_delete(storage: SupabaseStorage, backups: dict[str, Path], user_id: int) -> None:
    try:
        storage.restore_objects(backups, user_id)
    except Exception:
        logger.critical(
            "Não foi possível restaurar todos os objetos após uma falha na exclusão; verifique o Supabase Storage.",
            exc_info=True,
        )


# primeiro validamos e armazenamos o arquivo; depois registramos seus metadados. se o commit falhar, removemos o objeto remoto para evitar um upload sem referência.
@router.post("", response_model=ImageRead, status_code=status.HTTP_201_CREATED)
def upload_image(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    storage: SupabaseStorage = Depends(get_storage),
    processing_slot: None = Depends(acquire_processing_slot),
) -> ImageRead:
    rate_limiter.check("image-upload", str(current_user.id), limit=10, window_seconds=600)
    max_bytes = settings.max_upload_mb * 1024 * 1024
    try:
        stored = storage.save_original(file.file, max_bytes=max_bytes, user_id=current_user.id)
    except UploadTooLargeError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except ImageTooLargeError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except UnsupportedFormatError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    except InvalidImageError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except StorageOperationError as exc:
        raise HTTPException(status_code=503, detail="O armazenamento de arquivos está indisponível.") from exc
    except Exception as exc:
        logger.exception("Falha ao armazenar o upload.")
        raise HTTPException(status_code=500, detail="Não foi possível armazenar a imagem.") from exc
    finally:
        file.file.close()

    filename = Path((file.filename or "imagem").replace("\\", "/")).name[:255] or "imagem"
    image = Image(
        user_id=current_user.id,
        original_filename=filename,
        storage_path=stored.relative_path,
        mime_type=stored.mime_type,
        format=stored.output_format,
        size_bytes=stored.size_bytes,
        width=stored.width,
        height=stored.height,
    )
    try:
        db.add(image)
        db.commit()
        db.refresh(image)
    except Exception as exc:
        db.rollback()
        try:
            storage.delete(stored.relative_path, current_user.id)
        except Exception:
            logger.critical("Falha ao remover o upload remoto após erro no PostgreSQL.", exc_info=True)
        logger.exception("Falha ao registrar o upload no banco de dados.")
        raise HTTPException(status_code=500, detail="Não foi possível registrar a imagem.") from exc
    return _image_read(image)


# o histórico retorna somente os arquivos associados ao usuário autenticado.
@router.get("", response_model=list[ImageRead])
def list_images(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ImageRead]:
    images = db.scalars(
        select(Image).where(Image.user_id == current_user.id).order_by(Image.id)
    ).all()
    return [_image_read(image) for image in images]


@router.get("/{image_id}", response_model=ImageDetail)
def get_image(
    image_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ImageDetail:
    image = _owned_image(db, image_id, current_user.id, with_conversions=True)
    return ImageDetail(
        **_image_read(image).model_dump(),
        conversions=[_conversion_read(item) for item in image.conversions],
    )


@router.put("/{image_id}", response_model=ImageRead)
def rename_image(
    image_id: int,
    payload: ImageUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ImageRead:
    image = _owned_image(db, image_id, current_user.id)
    image.original_filename = payload.name
    try:
        db.commit()
        db.refresh(image)
    except Exception as exc:
        db.rollback()
        logger.exception("Falha ao renomear a imagem.")
        raise HTTPException(status_code=500, detail="Não foi possível renomear a imagem.") from exc
    return _image_read(image)


# a imagem e suas conversões formam uma única operação lógica; guardamos cópias temporárias para reduzir o risco de divergência entre Storage e PostgreSQL.
@router.delete("/{image_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_image(
    image_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    storage: SupabaseStorage = Depends(get_storage),
) -> Response:
    image = _owned_image(db, image_id, current_user.id, with_conversions=True)
    paths = [image.storage_path, *(item.output_path for item in image.conversions)]
    try:
        with TemporaryDirectory(prefix="converteaqui-delete-") as temporary_directory:
            backups = storage.backup_objects(paths, current_user.id, Path(temporary_directory))
            try:
                for conversion in image.conversions:
                    db.delete(conversion)
                db.delete(image)
                storage.delete_many(paths, current_user.id)
                db.commit()
            except Exception:
                db.rollback()
                _restore_after_failed_delete(storage, backups, current_user.id)
                raise
    except InvalidStoragePathError as exc:
        raise HTTPException(
            status_code=409,
            detail="A imagem possui referências de armazenamento antigas ou inválidas; é necessária uma migração dos arquivos.",
        ) from exc
    except StorageOperationError as exc:
        logger.exception("Falha na exclusão dos arquivos da imagem.")
        raise HTTPException(status_code=503, detail="Não foi possível concluir a exclusão no armazenamento.") from exc
    except Exception as exc:
        logger.exception("Falha ao excluir a imagem e seus registros.")
        raise HTTPException(status_code=500, detail="Não foi possível excluir a imagem.") from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# recuperamos o arquivo original somente depois de confirmar que ele pertence ao usuário autenticado.
@router.get("/{image_id}/download")
def download_image(
    image_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    storage: SupabaseStorage = Depends(get_storage),
) -> Response:
    image = _owned_image(db, image_id, current_user.id)
    try:
        content = storage.download_bytes(image.storage_path, current_user.id)
    except InvalidStoragePathError as exc:
        raise HTTPException(status_code=404, detail="Arquivo original não encontrado.") from exc
    except StorageOperationError as exc:
        raise HTTPException(status_code=503, detail="Não foi possível recuperar o arquivo original.") from exc
    return _attachment_response(content, image.mime_type, _download_name(image.original_filename, image.format))