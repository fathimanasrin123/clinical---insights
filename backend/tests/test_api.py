from sqlalchemy import select
from app.db.session import SessionLocal
from app.models import ImagingStudy, Role, User
from tests.conftest import png_bytes


def test_login_and_me(client):
    assert client.post("/api/v1/auth/login", json={"email":"student@example.com","password":"wrong-password"}).status_code == 401
    response = client.post("/api/v1/auth/login", json={"email":"student@example.com","password":"SecurePass123!"})
    assert response.status_code == 200
    assert client.get("/api/v1/auth/me").json()["role"] == "student"


def test_admin_route_is_role_protected(student):
    assert student.get("/api/v1/admin/users").status_code == 403


def test_create_and_validate_upload(student):
    study = student.post("/api/v1/studies", json={"modality":"CR","notes":"de-identified demo"})
    assert study.status_code == 201
    sid = study.json()["id"]
    upload = student.post(f"/api/v1/studies/{sid}/images", files={"file":("xray.png", png_bytes(), "image/png")})
    assert upload.status_code == 201
    assert upload.json()["width"] == 256


def test_rejects_invalid_image(student):
    sid = student.post("/api/v1/studies", json={"modality":"DX"}).json()["id"]
    result = student.post(f"/api/v1/studies/{sid}/images", files={"file":("bad.png", b"not-an-image" * 200, "image/png")})
    assert result.status_code == 422


def test_student_cannot_access_another_students_study(student):
    own = student.post("/api/v1/studies", json={"modality":"CR"}).json()
    with SessionLocal() as db:
        row = db.get(ImagingStudy, own["id"])
        row.owner_id = db.scalar(select(User.id).where(User.role == Role.admin))
        db.commit()
    assert student.get(f"/api/v1/studies/{own['id']}").status_code == 404


def test_dashboard_uses_database_records(student):
    student.post("/api/v1/studies", json={"modality":"CR"})
    student.post("/api/v1/studies", json={"modality":"DX"})
    data = student.get("/api/v1/dashboard/statistics").json()
    assert data["totals"]["uploaded"] == 2
    assert data["totals"]["pending"] == 2

