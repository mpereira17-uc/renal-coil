import os
import tempfile
from pathlib import Path

import pytest

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp) / 'prueba.db'}"

from fastapi.testclient import TestClient  # noqa: E402
from sqlmodel import SQLModel  # noqa: E402

from app import servicios  # noqa: E402
from app.db import engine  # noqa: E402
from app.main import app  # noqa: E402

PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")


@pytest.fixture()
def client(monkeypatch, tmp_path):
    """Base de datos nueva con la semilla para cada prueba; las imágenes van a una carpeta temporal."""
    SQLModel.metadata.drop_all(engine)
    monkeypatch.setattr(servicios, "UPLOADS", tmp_path)
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def png():
    return PNG
