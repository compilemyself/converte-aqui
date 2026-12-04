from io import BytesIO

import pytest
from PIL import Image as PILImage


@pytest.fixture
def api_environment(tmp_path, monkeypatch):
    import sqlalchemy
    from fastapi.testclient import TestClient
    from sqlalchemy import BigInteger, event
    from sqlalchemy.ext.compiler import compiles
    from sqlalchemy.pool import StaticPool

    real_create_engine = sqlalchemy.create_engine

    def create_sqlite_engine(url, **kwargs):
        return real_create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

    monkeypatch.setattr(sqlalchemy, "create_engine", create_sqlite_engine)
    pytest.importorskip("app.db.session")

    from app.core.config import settings
    from app.db.session import Base, SessionLocal, engine
    from app.main import app
    from app.services.storage import FileStorage, get_file_storage

    @compiles(BigInteger, "sqlite")
    def compile_big_integer(element, compiler, **kwargs):
        return "INTEGER"

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    session_factory = SessionLocal
    storage = FileStorage(tmp_path / "storage")
    monkeypatch.setattr(settings, "secret_key", "api-test-secret-key-with-at-least-32-characters")

    app.dependency_overrides[get_file_storage] = lambda: storage

    try:
        with TestClient(app) as client:
            yield client, session_factory, storage
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_authenticated_image_lifecycle(api_environment):
    from app.core.security import create_access_token
    from app.models import User

    client, session_factory, storage = api_environment
    with session_factory() as db:
        owner = User(name="Owner", email="owner@example.com", password_hash="not-used")
        other = User(name="Other", email="other@example.com", password_hash="not-used")
        db.add_all([owner, other])
        db.commit()
        db.refresh(owner)
        db.refresh(other)
        owner_id = owner.id
        other_id = other.id

    headers = {"Authorization": f"Bearer {create_access_token(owner_id)}"}
    other_headers = {"Authorization": f"Bearer {create_access_token(other_id)}"}
    assert client.get("/api/v1/images").status_code == 401

    source = BytesIO()
    PILImage.new("RGB", (320, 240), (100, 120, 140)).save(source, format="PNG")
    upload = client.post(
        "/api/v1/images",
        headers=headers,
        files={"file": ("original.png", source.getvalue(), "image/png")},
    )
    assert upload.status_code == 201, upload.text
    image_id = upload.json()["id"]
    stored_path = upload.json()["download_url"]
    assert stored_path == f"/api/v1/images/{image_id}/download"
    assert client.get(f"/api/v1/images/{image_id}", headers=other_headers).status_code == 404

    conversion = client.post(
        f"/api/v1/images/{image_id}/conversions",
        headers=headers,
        json={
            "output_format": "webp",
            "quality": 75,
            "width": 160,
            "height": 120,
            "fit": "contain",
        },
    )
    assert conversion.status_code == 201, conversion.text
    conversion_id = conversion.json()["id"]
    downloaded = client.get(
        f"/api/v1/conversions/{conversion_id}/download",
        headers=headers,
    )
    assert downloaded.status_code == 200
    assert downloaded.headers["content-type"].startswith("image/webp")
    with PILImage.open(BytesIO(downloaded.content)) as result:
        assert result.size == (160, 120)

    renamed = client.put(
        f"/api/v1/images/{image_id}",
        headers=headers,
        json={"name": "renomeada.png"},
    )
    assert renamed.status_code == 200
    assert renamed.json()["original_filename"] == "renomeada.png"
    assert client.get("/api/v1/conversions", headers=headers).status_code == 200

    assert client.delete(
        f"/api/v1/conversions/{conversion_id}",
        headers=headers,
    ).status_code == 204
    assert client.delete(f"/api/v1/images/{image_id}", headers=headers).status_code == 204
    assert client.get(f"/api/v1/images/{image_id}", headers=headers).status_code == 404
    assert not list(storage.originals_dir.iterdir())
    assert not list(storage.converted_dir.iterdir())
