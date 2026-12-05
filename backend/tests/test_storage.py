import io
from pathlib import Path

import pytest
from PIL import Image

from app.services.image_processing import InvalidImageError
from app.services.storage import (
    InvalidStoragePathError,
    SupabaseStorage,
    UploadTooLargeError,
)


class MemoryBucket:
    def __init__(self):
        self.objects = {}

    def upload(self, path, file, file_options):
        content = file.read()
        if path in self.objects and file_options.get("upsert") != "true":
            raise FileExistsError(path)
        self.objects[path] = content
        return {"path": path}

    def download(self, path):
        if path not in self.objects:
            raise FileNotFoundError(path)
        return self.objects[path]

    def remove(self, paths):
        for path in paths:
            self.objects.pop(path, None)
        return [{"name": path} for path in paths]


def image_bytes(image_format="PNG", size=(80, 60)):
    stream = io.BytesIO()
    Image.new("RGB", size, (20, 40, 60)).save(stream, format=image_format)
    return stream.getvalue()


@pytest.fixture
def storage():
    bucket = MemoryBucket()
    return SupabaseStorage(bucket_name="converte-aqui", bucket_client=bucket)


def test_upload_uses_private_user_scoped_random_path_and_detected_format(storage):
    stored = storage.save_original(io.BytesIO(image_bytes("JPEG")), max_bytes=1024 * 1024, user_id=17)

    assert stored.relative_path.startswith("users/17/originals/")
    assert stored.relative_path.endswith(".jpg")
    assert len(Path(stored.relative_path).stem) == 32
    assert stored.output_format == "jpeg"
    assert stored.mime_type == "image/jpeg"
    assert stored.width == 80
    assert stored.height == 60
    assert storage.download_bytes(stored.relative_path, 17) == image_bytes("JPEG")


def test_upload_over_limit_is_rejected_without_creating_remote_object(storage):
    with pytest.raises(UploadTooLargeError):
        storage.save_original(io.BytesIO(image_bytes()), max_bytes=10, user_id=17)

    assert storage._bucket.objects == {}


def test_invalid_image_is_rejected_without_creating_remote_object(storage):
    with pytest.raises(InvalidImageError):
        storage.save_original(io.BytesIO(b"not an image"), max_bytes=1024, user_id=17)

    assert storage._bucket.objects == {}


def test_user_cannot_download_or_delete_another_users_object(storage):
    stored = storage.save_original(io.BytesIO(image_bytes()), max_bytes=1024 * 1024, user_id=17)

    with pytest.raises(InvalidStoragePathError):
        storage.download_bytes(stored.relative_path, 18)
    with pytest.raises(InvalidStoragePathError):
        storage.delete(stored.relative_path, 18)

    assert stored.relative_path in storage._bucket.objects


@pytest.mark.parametrize("path", [
    "../../etc/passwd",
    "/users/17/originals/0123456789abcdef0123456789abcdef.png",
    "users/18/originals/0123456789abcdef0123456789abcdef.png",
    "users/17/originals/../0123456789abcdef0123456789abcdef.png",
    "originals/17/image.png",
])
def test_invalid_object_paths_are_rejected(storage, path):
    with pytest.raises(InvalidStoragePathError):
        storage.download_bytes(path, 17)


def test_download_to_file_writes_temporary_copy(storage, tmp_path):
    stored = storage.save_original(io.BytesIO(image_bytes()), max_bytes=1024 * 1024, user_id=17)
    target = tmp_path / "work" / "original.png"

    result = storage.download_to_file(stored.relative_path, 17, target)

    assert result == target
    assert target.read_bytes() == image_bytes()


def test_backup_restore_and_delete_many(storage, tmp_path):
    first = storage.save_original(io.BytesIO(image_bytes("PNG")), max_bytes=1024 * 1024, user_id=17)
    second = storage.save_original(io.BytesIO(image_bytes("WEBP")), max_bytes=1024 * 1024, user_id=17)
    backups = storage.backup_objects([first.relative_path, second.relative_path], 17, tmp_path)

    storage.delete_many([first.relative_path, second.relative_path], 17)
    assert storage._bucket.objects == {}

    storage.restore_objects(backups, 17)
    assert storage.download_bytes(first.relative_path, 17) == backups[first.relative_path].read_bytes()
    assert storage.download_bytes(second.relative_path, 17) == backups[second.relative_path].read_bytes()

    storage.delete(first.relative_path, 17)
    assert first.relative_path not in storage._bucket.objects
    assert second.relative_path in storage._bucket.objects