import io
import os
import pytest

os.environ["DATABASE_URL"] = "sqlite:///./test_clinical.db"
os.environ["STORAGE_ROOT"] = "./test_storage"
os.environ["JWT_SECRET"] = "test-secret-that-is-long-enough-for-tests"

from fastapi.testclient import TestClient
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import Role, User


@pytest.fixture(autouse=True)
def clean_db(tmp_path):
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    from app.core.config import settings
    settings.storage_root = tmp_path / "storage"
    with SessionLocal() as db:
        db.add_all([
            User(email="admin@example.com", full_name="Admin", role=Role.admin, password_hash=hash_password("SecurePass123!")),
            User(email="doctor@example.com", full_name="Doctor", role=Role.doctor, password_hash=hash_password("SecurePass123!")),
            User(email="student@example.com", full_name="Student", role=Role.student, password_hash=hash_password("SecurePass123!")),
        ])
        db.commit()
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def student(client):
    res = client.post("/api/v1/auth/login", json={"email":"student@example.com","password":"SecurePass123!"})
    assert res.status_code == 200
    return client


def png_bytes():
    from PIL import Image
    import numpy as np
    arr = np.random.default_rng(42).integers(0, 256, size=(256, 256), dtype=np.uint8)
    buf = io.BytesIO(); Image.fromarray(arr).save(buf, format="PNG")
    return buf.getvalue()

