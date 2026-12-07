import io
import logging
import os
import re
import tempfile
import uuid
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path, PurePosixPath
from typing import BinaryIO

from app.services.image_processing import (
    FORMAT_EXTENSIONS,
    FORMAT_MIME_TYPES,
    ImageTooLargeError,
    open_image,
)

logger = logging.getLogger(__name__)
CHUNK_SIZE = 1024 * 1024
_STORAGE_PATH_PATTERN = re.compile(r"^users/(\d+)/(originals|converted)/([0-9a-f]{32})\.(jpg|png|webp)$")
_EXTENSION_FORMATS = {"jpg": "jpeg", "png": "png", "webp": "webp"}


class UploadTooLargeError(Exception):
    pass


class InvalidStoragePathError(ValueError):
    pass


class StorageOperationError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class StoredImage:
    relative_path: str
    output_format: str
    mime_type: str
    width: int
    height: int
    size_bytes: int


# concentra o acesso ao bucket privado para que os endpoints não dependam diretamente do cliente Supabase.
class SupabaseStorage:
    def __init__(self, bucket_name: str, client=None, bucket_client=None):
        if not bucket_name or not bucket_name.strip():
            raise ValueError("O nome do bucket do Supabase não foi configurado.")
        if bucket_client is None:
            if client is None:
                raise ValueError("É necessário fornecer um cliente Supabase.")
            bucket_client = client.storage.from_(bucket_name)
        self.bucket_name = bucket_name
        self._bucket = bucket_client

    # validamos formato, traversal e identificador do usuário antes de qualquer operação; o caminho salvo no banco não funciona como autorização por si só.
    @staticmethod
    def _validate_path(relative_path: str, user_id: int) -> str:
        if not isinstance(relative_path, str) or not relative_path or "\\" in relative_path:
            raise InvalidStoragePathError("Referência de armazenamento inválida.")
        candidate = PurePosixPath(relative_path)
        if candidate.is_absolute() or ".." in candidate.parts or "." in candidate.parts:
            raise InvalidStoragePathError("Referência de armazenamento inválida.")
        match = _STORAGE_PATH_PATTERN.fullmatch(relative_path)
        if match is None or match.group(1) != str(user_id):
            raise InvalidStoragePathError("A referência não pertence ao usuário autenticado.")
        return relative_path

    # gera caminhos aleatórios e separa originais de conversões, sem usar o nome enviado pelo usuário como caminho remoto.
    @staticmethod
    def _new_path(user_id: int, category: str, extension: str) -> str:
        normalized_extension = extension.lower().lstrip(".")
        if category not in {"originals", "converted"}:
            raise ValueError("Categoria de armazenamento inválida.")
        if normalized_extension not in _EXTENSION_FORMATS:
            raise ValueError("Extensão de armazenamento inválida.")
        return f"users/{int(user_id)}/{category}/{uuid.uuid4().hex}.{normalized_extension}"

    # concentra o envio de arquivos locais e tenta limpar o objeto quando o upload reporta uma falha.
    def _upload_file(self, source: Path, relative_path: str, mime_type: str, upsert: bool = False) -> None:
        try:
            with Path(source).open("rb") as file:
                self._bucket.upload(
                    path=relative_path,
                    file=file,
                    file_options={"content-type": mime_type, "upsert": "true" if upsert else "false"},
                )
        except Exception as exc:
            try:
                self._bucket.remove([relative_path])
            except Exception:
                logger.critical("Falha ao limpar um objeto após erro de upload; verifique o Supabase Storage.", exc_info=True)
            logger.exception("Falha no envio de um objeto ao Supabase Storage.")
            raise StorageOperationError("Não foi possível enviar o arquivo ao armazenamento.") from exc

    # é utilizado na restauração de backups, mantendo o mesmo caminho remoto e o tipo MIME correspondente.
    def _upload_bytes(self, content: bytes, relative_path: str, mime_type: str) -> None:
        try:
            self._bucket.upload(
                path=relative_path,
                file=io.BytesIO(content),
                file_options={"content-type": mime_type, "upsert": "true"},
            )
        except Exception as exc:
            logger.exception("Falha ao restaurar um objeto no Supabase Storage.")
            raise StorageOperationError("Não foi possível restaurar o arquivo no armazenamento.") from exc

    # recebe o upload em blocos, aplica o limite de bytes e valida a imagem antes de enviá-la ao bucket.
    def save_original(self, stream: BinaryIO, max_bytes: int, user_id: int) -> StoredImage:
        temporary_path = None
        total_bytes = 0
        try:
            with tempfile.NamedTemporaryFile(prefix="converteaqui-upload-", suffix=".tmp", delete=False) as target:
                temporary_path = Path(target.name)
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
                output_format = (image.format or "").lower()
                width, height = image.size
            finally:
                image.close()

            if output_format not in FORMAT_EXTENSIONS:
                raise ValueError("Formato de imagem não reconhecido.")
            extension = FORMAT_EXTENSIONS[output_format]
            relative_path = self._new_path(user_id, "originals", extension)
            self._upload_file(temporary_path, relative_path, FORMAT_MIME_TYPES[output_format])
            return StoredImage(
                relative_path=relative_path,
                output_format=output_format,
                mime_type=FORMAT_MIME_TYPES[output_format],
                width=width,
                height=height,
                size_bytes=total_bytes,
            )
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)

    # armazena o resultado do processamento em uma área separada e devolve o caminho e o tamanho usados no registro relacional.
    def upload_converted(
        self,
        source_path: Path,
        user_id: int,
        extension: str,
        mime_type: str,
    ) -> tuple[str, int]:
        relative_path = self._new_path(user_id, "converted", extension)
        file_path = Path(source_path)
        self._upload_file(file_path, relative_path, mime_type)
        return relative_path, file_path.stat().st_size

    # todo download passa primeiro pela validação do caminho e da propriedade do usuário.
    def download_bytes(self, relative_path: str, user_id: int) -> bytes:
        path = self._validate_path(relative_path, user_id)
        try:
            result = self._bucket.download(path)
            if isinstance(result, bytes):
                return result
            if isinstance(result, (bytearray, memoryview)):
                return bytes(result)
            raise TypeError("Resposta de download inválida.")
        except Exception as exc:
            logger.exception("Falha no download de um objeto do Supabase Storage.")
            raise StorageOperationError("Não foi possível recuperar o arquivo do armazenamento.") from exc

    # prepara uma cópia local temporária para o Pillow sem expor detalhes do cliente Supabase ao serviço de processamento.
    def download_to_file(self, relative_path: str, user_id: int, destination: Path) -> Path:
        data = self.download_bytes(relative_path, user_id)
        target = Path(destination)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            return target
        except OSError as exc:
            logger.exception("Falha ao gravar temporariamente um objeto baixado.")
            raise StorageOperationError("Não foi possível preparar o arquivo para processamento.") from exc

    # valida cada caminho e remove em lotes aceitos pelo Storage; a deduplicação evita repetir operações sobre o mesmo objeto.
    def delete_many(self, relative_paths: list[str], user_id: int) -> None:
        paths = list(dict.fromkeys(self._validate_path(path, user_id) for path in relative_paths))
        if not paths:
            return
        try:
            for offset in range(0, len(paths), 1000):
                self._bucket.remove(paths[offset:offset + 1000])
        except Exception as exc:
            logger.exception("Falha na exclusão de objetos do Supabase Storage.")
            raise StorageOperationError("Não foi possível excluir os arquivos do armazenamento.") from exc

    def delete(self, relative_path: str, user_id: int) -> None:
        self.delete_many([relative_path], user_id)

    # cria cópias temporárias dos objetos antes de exclusões que também alteram registros no PostgreSQL.
    def backup_objects(self, relative_paths: list[str], user_id: int, directory: Path) -> dict[str, Path]:
        backup_directory = Path(directory)
        backup_directory.mkdir(parents=True, exist_ok=True)
        backups = {}
        for index, relative_path in enumerate(dict.fromkeys(relative_paths)):
            self._validate_path(relative_path, user_id)
            backup_path = backup_directory / f"object-{index}.backup"
            backup_path.write_bytes(self.download_bytes(relative_path, user_id))
            backups[relative_path] = backup_path
        return backups

    # reenvia os backups aos caminhos originais quando uma operação entre Storage e banco precisa ser revertida.
    def restore_objects(self, backups: dict[str, Path], user_id: int) -> None:
        for relative_path, backup_path in backups.items():
            self._validate_path(relative_path, user_id)
            extension = PurePosixPath(relative_path).suffix.lower().lstrip(".")
            image_format = _EXTENSION_FORMATS[extension]
            try:
                content = Path(backup_path).read_bytes()
            except OSError as exc:
                raise StorageOperationError("Não foi possível ler a cópia temporária de recuperação.") from exc
            self._upload_bytes(content, relative_path, FORMAT_MIME_TYPES[image_format])


# reutiliza o cliente remoto para evitar recriá-lo a cada requisição; a chave de cache considera as configurações de conexão.
@lru_cache(maxsize=4)
def _cached_storage(url: str, service_role_key: str, bucket_name: str) -> SupabaseStorage:
    try:
        from supabase import create_client

        client = create_client(url, service_role_key)
        return SupabaseStorage(bucket_name=bucket_name, client=client)
    except Exception as exc:
        logger.exception("Não foi possível inicializar o cliente do Supabase Storage.")
        raise StorageOperationError("Não foi possível inicializar o armazenamento remoto.") from exc


# valida a configuração do servidor e converte falhas de inicialização em uma resposta de indisponibilidade da API.
def get_storage() -> SupabaseStorage:
    from fastapi import HTTPException

    from app.core.config import settings

    if not settings.supabase_url or not settings.supabase_service_role_key:
        raise HTTPException(
            status_code=503,
            detail="O armazenamento de arquivos não está configurado no servidor.",
        )
    try:
        return _cached_storage(
            settings.supabase_url,
            settings.supabase_service_role_key,
            settings.supabase_storage_bucket,
        )
    except StorageOperationError as exc:
        raise HTTPException(
            status_code=503,
            detail="Não foi possível inicializar o armazenamento remoto.",
        ) from exc