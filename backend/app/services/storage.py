import logging
import os
import uuid
from functools import lru_cache
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
from typing import BinaryIO

from app.services.image_processing import (
    FORMAT_EXTENSIONS,
    FORMAT_MIME_TYPES,
    ImageTooLargeError,
    open_image,
)

logger = logging.getLogger(__name__)
CHUNK_SIZE = 1024 * 1024


class UploadTooLargeError(Exception):
    pass


class UnsafeStoragePathError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class StoredImage:
    relative_path: str
    output_format: str
    mime_type: str
    width: int
    height: int
    size_bytes: int


class FileStorage:
    def __init__(self, base_dir: Path):
        self.base_dir = Path(base_dir).resolve()
        self.originals_dir = self.base_dir / "originals"
        self.converted_dir = self.base_dir / "converted"
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.originals_dir.mkdir(parents=True, exist_ok=True)
        self.converted_dir.mkdir(parents=True, exist_ok=True)

    def _new_path(self, folder: str, extension: str) -> tuple[str, Path]:
        normalized_extension = extension.lower().lstrip(".")
        if normalized_extension not in set(FORMAT_EXTENSIONS.values()):
            raise ValueError("Extensão de armazenamento inválida.")
        filename = f"{uuid.uuid4().hex}.{normalized_extension}"
        relative = f"{folder}/{filename}"
        return relative, self.resolve(relative)

    def new_original_path(self, extension: str) -> tuple[str, Path]:
        return self._new_path("originals", extension)

    def new_converted_path(self, extension: str) -> tuple[str, Path]:
        return self._new_path("converted", extension)

    def resolve(self, relative: str) -> Path:
        if not isinstance(relative, str) or not relative.strip():
            raise UnsafeStoragePathError("Caminho de armazenamento inválido.")
        candidate_text = relative.replace("\\", "/")
        windows_path = PureWindowsPath(relative)
        candidate = Path(candidate_text)
        if candidate.is_absolute() or windows_path.is_absolute() or windows_path.drive:
            raise UnsafeStoragePathError("O caminho deve ser relativo ao armazenamento.")
        if ".." in candidate.parts:
            raise UnsafeStoragePathError("O caminho solicitado está fora do armazenamento.")
        resolved = (self.base_dir / candidate).resolve()
        try:
            resolved.relative_to(self.base_dir)
        except ValueError as exc:
            raise UnsafeStoragePathError("O caminho solicitado está fora do armazenamento.") from exc
        return resolved

    def delete(self, relative: str) -> bool:
        path = self.resolve(relative)
        try:
            path.unlink(missing_ok=True)
            return True
        except OSError:
            logger.exception("Não foi possível remover um arquivo do armazenamento.")
            return False

    def save_original(self, stream: BinaryIO, max_bytes: int) -> StoredImage:
        temporary_path = self.base_dir / f".{uuid.uuid4().hex}.upload"
        total_bytes = 0
        try:
            with temporary_path.open("xb") as target:
                while True:
                    chunk = stream.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    total_bytes += len(chunk)
                    if total_bytes > max_bytes:
                        raise UploadTooLargeError("O arquivo excede o limite de upload configurado.")
                    target.write(chunk)
                target.flush()
                os.fsync(target.fileno())

            image = open_image(temporary_path)
            try:
                output_format = image.format.lower()
                width, height = image.size
            finally:
                image.close()

            extension = FORMAT_EXTENSIONS[output_format]
            relative_path, final_path = self.new_original_path(extension)
            os.replace(temporary_path, final_path)
            return StoredImage(
                relative_path=relative_path,
                output_format=output_format,
                mime_type=FORMAT_MIME_TYPES[output_format],
                width=width,
                height=height,
                size_bytes=total_bytes,
            )
        finally:
            temporary_path.unlink(missing_ok=True)


def get_file_storage() -> FileStorage:
    from app.core.config import settings

    return _cached_file_storage(settings.storage_path)


@lru_cache(maxsize=4)
def _cached_file_storage(base_dir: Path) -> FileStorage:
    return FileStorage(base_dir)