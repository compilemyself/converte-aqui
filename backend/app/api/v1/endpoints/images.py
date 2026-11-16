from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import Image
from app.schemas.common import ErrorMessage
from app.schemas.image import ImageRead

router = APIRouter(
    prefix="/images",
    tags=["Imagens"],
    responses={503: {"model": ErrorMessage, "description": "Banco de dados indisponível"}},
)


@router.get("", response_model=list[ImageRead])
def list_images(db: Session = Depends(get_db)):
    """Lista as imagens cadastradas no banco.

    Ainda sem autenticação: retorna todas as imagens (uso apenas em desenvolvimento).
    """
    return db.scalars(select(Image).order_by(Image.id)).all()


@router.get(
    "/{image_id}",
    response_model=ImageRead,
    responses={404: {"model": ErrorMessage, "description": "Imagem não encontrada"}},
)
def get_image(image_id: int, db: Session = Depends(get_db)):
    """Consulta uma imagem pelo id."""
    image = db.get(Image, image_id)
    if image is None:
        raise HTTPException(status_code=404, detail="Imagem não encontrada")
    return image
