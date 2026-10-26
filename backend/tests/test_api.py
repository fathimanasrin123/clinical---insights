from sqlalchemy import select
import pytest
from app.db.session import SessionLocal
from app.models import BodyPart, ImagingStudy, Role, User
from app.ml.pan_anatomy import RegionAnatomyValidation, assess_region_masks, pan_validator
from app.ml.validation import AnatomyValidation, UnsupportedMedicalImage
from app.services import storage as storage_module
from tests.conftest import png_bytes


def accept_chest(_image):
    return AnatomyValidation("test-anatomy-validator", .16, .16, .39)


def test_login_and_me(client):
    assert client.post("/api/v1/auth/login", json={"email":"student@example.com","password":"wrong-password"}).status_code == 401
    response = client.post("/api/v1/auth/login", json={"email":"student@example.com","password":"SecurePass123!"})
    assert response.status_code == 200
    assert client.get("/api/v1/auth/me").json()["role"] == "student"


def test_admin_route_is_role_protected(student):
    assert student.get("/api/v1/admin/users").status_code == 403


def test_create_and_validate_upload(student, monkeypatch):
    monkeypatch.setattr(storage_module.validator, "validate", accept_chest)
    study = student.post("/api/v1/studies", json={"modality":"CR","notes":"de-identified demo"})
    assert study.status_code == 201
    sid = study.json()["id"]
    upload = student.post(f"/api/v1/studies/{sid}/images", files={"file":("xray.png", png_bytes(), "image/png")})
    assert upload.status_code == 201
    assert upload.json()["width"] == 256
    assert upload.json()["message"] == "Chest radiograph anatomy validated and stored"


def test_non_chest_upload_is_validated_but_not_sent_to_chest_model(student, monkeypatch):
    def accept_hand(_image, body_part):
        assert body_part == BodyPart.hand
        return RegionAnatomyValidation(
            model="test-pan-anatomy",
            model_revision="test",
            body_part="hand",
            recognized_structures=("carpals", "phalanges"),
            structure_fractions={"carpals": 0.04, "phalanges": 0.10},
            selected_anatomy_fraction=0.14,
            selected_foreground_share=0.91,
        )

    monkeypatch.setattr(pan_validator, "validate", accept_hand)
    study = student.post("/api/v1/studies", json={"modality": "DX", "body_part": "hand"})
    assert study.status_code == 201
    assert study.json()["body_part"] == "hand"
    sid = study.json()["id"]
    upload = student.post(
        f"/api/v1/studies/{sid}/images",
        files={"file": ("hand.png", png_bytes(), "image/png")},
    )
    assert upload.status_code == 201
    assert upload.json()["validation"]["body_part"] == "hand"
    assert "Hand radiograph anatomy validated" in upload.json()["message"]

    analysis = student.post(f"/api/v1/studies/{sid}/analyze")
    assert analysis.status_code == 409
    assert "no verified pathology model" in analysis.json()["detail"]


def test_model_registry_reports_regional_capabilities(student):
    rows = student.get("/api/v1/models/registry")
    assert rows.status_code == 200
    by_part = {row["body_part"]: row for row in rows.json()}
    assert by_part["chest"]["analysis_available"] is True
    assert by_part["knee"]["analysis_available"] is False
    assert by_part["knee"]["validation_model"] == "VictorButoi/flexray"
    assert by_part["knee"]["license"].startswith("CC-BY-NC-4.0")
    assert by_part["shoulder"]["selectable"] is True
    assert by_part["shoulder"]["pathology_model"] == "local/mura-densenet169-abnormality"


def test_pan_anatomy_mask_assessment_requires_selected_region():
    labels = ("background", "carpals", "metacarpals", "phalanges", "femurs")
    masks = __import__("numpy").zeros((1, len(labels), 256, 256), dtype="uint8")
    probabilities = __import__("numpy").zeros_like(masks, dtype="float32")
    for index in (1, 3):
        masks[0, index, 40:120, 40:120] = 1
        probabilities[0, index, 40:120, 40:120] = 0.9
    result = assess_region_masks(masks, probabilities, labels, BodyPart.hand)
    assert result.body_part == "hand"
    assert set(result.recognized_structures) == {"carpals", "phalanges"}
    with pytest.raises(UnsupportedMedicalImage):
        assess_region_masks(masks, probabilities, labels, BodyPart.femur)


def test_rejects_invalid_image(student):
    sid = student.post("/api/v1/studies", json={"modality":"DX"}).json()["id"]
    result = student.post(f"/api/v1/studies/{sid}/images", files={"file":("bad.png", b"not-an-image" * 200, "image/png")})
    assert result.status_code == 422


def test_rejects_image_when_chest_anatomy_is_not_recognized(student, monkeypatch):
    def reject(_image):
        raise UnsupportedMedicalImage("Chest radiograph rejected: recognizable lung fields were not found.")

    monkeypatch.setattr(storage_module.validator, "validate", reject)
    sid = student.post("/api/v1/studies", json={"modality":"CR"}).json()["id"]
    result = student.post(f"/api/v1/studies/{sid}/images", files={"file":("random.png", png_bytes(), "image/png")})
    assert result.status_code == 422
    assert "lung fields were not found" in result.json()["detail"]
    assert "CT/MRI" in result.json()["detail"]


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

