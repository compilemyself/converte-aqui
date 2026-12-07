import logging
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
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
from app.services.storage import (
    InvalidStoragePathError,
    StorageOperationError,
    SupabaseStorage,
    get_storage,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Conversões"])


def _conversion_read(conversion: Conversion) -> ConversionRead:
    params = conversion.params or {}
    return ConversionRead(
        id=conversion.id,
        image_id=conversion.image_id,
        output_format=conversion.output_format,
        quality=conversion.quality,
        quality_mode=params.get("quality_mode", "manual"),
        psnr_db=params.get("psnr_db"),
        psnr_exact_match=params.get("psnr_exact_match"),
        psnr_target_db=params.get("psnr_target_db"),
        psnr_target_met=params.get("psnr_target_met"),
        target_width=conversion.target_width,
        target_height=conversion.target_height,
        resize_mode=conversion.resize_mode,
        output_size_bytes=conversion.output_size_bytes,
        created_at=conversion.created_at,
        download_url=f"/api/v1/conversions/{conversion.id}/download",
    )


# vincula a conversão à imagem e ao usuário autenticado na mesma consulta, evitando acesso a registros de outras contas.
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


def _attachment_response(content: bytes, mime_type: str, filename: str) -> Response:
    return Response(
        content=content,
        media_type=mime_type,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )


# tenta restaurar os arquivos remotos quando a exclusão não consegue ser concluída também no banco de dados.
def _restore_after_failed_delete(storage: SupabaseStorage, backups: dict[str, Path], user_id: int) -> None:
    try:
        storage.restore_objects(backups, user_id)
    except Exception:
        logger.critical(
            "Não foi possível restaurar um objeto após uma falha na exclusão; verifique o Supabase Storage.",
            exc_info=True,
        )


# mantém o arquivo convertido no Storage e seus metadados no PostgreSQL; se o registro falhar, removemos o objeto remoto para evitar órfãos.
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
    storage: SupabaseStorage = Depends(get_storage),
    processing_slot: None = Depends(acquire_processing_slot),
) -> ConversionRead:
    rate_limiter.check("image-conversion", str(current_user.id), limit=20, window_seconds=600)
    image = db.scalar(
        select(Image).where(Image.id == image_id, Image.user_id == current_user.id)
    )
    if image is None:
        raise HTTPException(status_code=404, detail="Imagem não encontrada.")

    extension = FORMAT_EXTENSIONS[params.output_format]
    mime_type = FORMAT_MIME_TYPES[params.output_format]
    uploaded_path = None
    try:
        with TemporaryDirectory(prefix="converteaqui-conversion-") as temporary_directory:
            temporary_root = Path(temporary_directory)
            source_path = temporary_root / "original.bin"
            destination_path = temporary_root / f"converted.{extension}"
            storage.download_to_file(image.storage_path, current_user.id, source_path)
            result = process_image(source_path, destination_path, params)
            uploaded_path, output_size = storage.upload_converted(
                destination_path,
                current_user.id,
                extension,
                mime_type,
            )
    except InvalidStoragePathError as exc:
        raise HTTPException(status_code=404, detail="Arquivo original não encontrado.") from exc
    except StorageOperationError as exc:
        raise HTTPException(status_code=503, detail="O armazenamento de arquivos está indisponível.") from exc
    except ImageTooLargeError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except UnsupportedFormatError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    except InvalidImageError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Falha inesperada durante o processamento da imagem.")
        raise HTTPException(status_code=500, detail="Não foi possível processar a imagem.") from exc

    resize_mode = params.fit if params.width is not None and params.height is not None else (
        "cover" if params.aspect_ratio is not None else None
    )
    stored_params = params.model_dump(mode="json")
    stored_params["quality"] = result.quality
    stored_params.update(
        {
            "psnr_db": result.psnr_db,
            "psnr_exact_match": result.psnr_exact_match,
            "psnr_target_met": result.psnr_target_met,
        }
    )
    conversion = Conversion(
        image_id=image.id,
        output_path=uploaded_path,
        output_format=params.output_format,
        quality=result.quality,
        target_width=result.width,
        target_height=result.height,
        resize_mode=resize_mode,
        output_size_bytes=output_size,
        params=stored_params,
    )
    try:
        db.add(conversion)
        db.commit()
        db.refresh(conversion)
    except Exception as exc:
        db.rollback()
        try:
            storage.delete(uploaded_path, current_user.id)
        except Exception:
            logger.critical("Falha ao remover a conversão remota após erro no PostgreSQL.", exc_info=True)
        logger.exception("Falha ao registrar a conversão no banco de dados.")
        raise HTTPException(status_code=500, detail="Não foi possível registrar a conversão.") from exc
    return _conversion_read(conversion)


# o histórico é consultado pelas imagens pertencentes ao usuário autenticado, e não apenas pelo identificador da conversão.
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


# fazemos uma cópia temporária do objeto antes da exclusão para poder restaurá-lo caso a transação no PostgreSQL falhe.
@router.delete("/conversions/{conversion_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversion(
    conversion_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    storage: SupabaseStorage = Depends(get_storage),
) -> Response:
    conversion = _owned_conversion(db, conversion_id, current_user.id)
    image = db.get(Image, conversion.image_id)
    if image is None:
        raise HTTPException(status_code=404, detail="Conversão não encontrada.")
    try:
        with TemporaryDirectory(prefix="converteaqui-delete-") as temporary_directory:
            backups = storage.backup_objects([conversion.output_path], current_user.id, Path(temporary_directory))
            try:
                db.delete(conversion)
                storage.delete(conversion.output_path, current_user.id)
                db.commit()
            except Exception:
                db.rollback()
                _restore_after_failed_delete(storage, backups, current_user.id)
                raise
    except InvalidStoragePathError as exc:
        raise HTTPException(
            status_code=409,
            detail="A conversão possui uma referência de armazenamento antiga ou inválida; é necessária uma migração do arquivo.",
        ) from exc
    except StorageOperationError as exc:
        logger.exception("Falha na exclusão do arquivo da conversão.")
        raise HTTPException(status_code=503, detail="Não foi possível concluir a exclusão no armazenamento.") from exc
    except Exception as exc:
        logger.exception("Falha ao excluir a conversão e seu registro.")
        raise HTTPException(status_code=500, detail="Não foi possível excluir a conversão.") from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# a verificação de propriedade acontece antes de buscar o arquivo privado no Storage.
@router.get("/conversions/{conversion_id}/download")
def download_conversion(
    conversion_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    storage: SupabaseStorage = Depends(get_storage),
) -> Response:
    conversion = _owned_conversion(db, conversion_id, current_user.id)
    image = db.get(Image, conversion.image_id)
    if image is None:
        raise HTTPException(status_code=404, detail="Conversão não encontrada.")
    try:
        content = storage.download_bytes(conversion.output_path, current_user.id)
    except InvalidStoragePathError as exc:
        raise HTTPException(status_code=404, detail="Arquivo convertido não encontrado.") from exc
    except StorageOperationError as exc:
        raise HTTPException(status_code=503, detail="Não foi possível recuperar o arquivo convertido.") from exc
    return _attachment_response(
        content,
        FORMAT_MIME_TYPES[conversion.output_format],
        _download_name(image.original_filename, conversion.output_format),
    )