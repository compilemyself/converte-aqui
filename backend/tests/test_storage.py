import io

import pytest
from PIL import Image

from app.services.image_processing import ImageTooLargeError, InvalidImageError
from app.services.storage import FileStorage, UnsafeStoragePathError, UploadTooLargeError


def image_bytes(image_format="PNG", size=(80, 60)):
    stream = io.BytesIO()
    Image.new("RGB", size, (20, 40, 60)).save(stream, format=image_format)
    return stream.getvalue()


def test_internal_name_does_not_use_client_filename(tmp_path):
    storage = FileStorage(tmp_path / "storage")
    stored = storage.save_original(io.BytesIO(image_bytes()), max_bytes=1024 * 1024)
    assert "/" not in stored.relative_path.removeprefix("originals/")
    assert stored.relative_path.startswith("originals/")
    assert len(stored.relative_path.split("/")[-1].split(".")[0]) == 32


def test_paths_are_relative_and_resolve_inside_root(tmp_path):
    storage = FileStorage(tmp_path / "storage")
    relative, absolute = storage.new_original_path("png")
    assert relative.startswith("originals/")
    assert absolute.is_relative_to(storage.base_dir)


@pytest.mark.parametrize("path", ["../../etc/passwd", "/etc/passwd", "C:\\Windows\\win.ini"])
def test_path_traversal_is_rejected(tmp_path, path):
    storage = FileStorage(tmp_path / "storage")
    with pytest.raises(UnsafeStoragePathError):
        storage.resolve(path)


def test_upload_over_limit_is_rejected_without_residual_file(tmp_path):
    storage = FileStorage(tmp_path / "storage")
    with pytest.raises(UploadTooLargeError):
        storage.save_original(io.BytesIO(image_bytes()), max_bytes=10)
    assert not list(storage.base_dir.glob(".*.upload"))
    assert not list(storage.originals_dir.iterdir())


def test_content_not_extension_determines_format_and_extension(tmp_path):
    storage = FileStorage(tmp_path / "storage")
    uploaded = storage.save_original(io.BytesIO(image_bytes("JPEG")), max_bytes=1024 * 1024)
    assert uploaded.output_format == "jpeg"
    assert uploaded.mime_type == "image/jpeg"
    assert uploaded.relative_path.endswith(".jpg")


def test_invalid_content_is_rejected_without_residual_file(tmp_path):
    storage = FileStorage(tmp_path / "storage")
    with pytest.raises(InvalidImageError):
        storage.save_original(io.BytesIO(b"not an image"), max_bytes=1024)
    assert not list(storage.base_dir.glob(".*.upload"))
    assert not list(storage.originals_dir.iterdir())


def test_delete_missing_file_is_safe(tmp_path):
    storage = FileStorage(tmp_path / "storage")
    assert storage.delete("originals/does-not-exist.png") is True


def test_delete_removes_existing_file(tmp_path):
    storage = FileStorage(tmp_path / "storage")
    stored = storage.save_original(io.BytesIO(image_bytes()), max_bytes=1024 * 1024)
    path = storage.resolve(stored.relative_path)
    assert path.exists()
    assert storage.delete(stored.relative_path) is True
    assert not path.exists()
