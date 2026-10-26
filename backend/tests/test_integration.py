import numpy as np
from app.ml.inference import InferenceResult
from app.api import router as router_module
from app.ml.validation import AnatomyValidation
from app.services import storage as storage_module
from tests.conftest import png_bytes


def test_upload_analysis_report_review_pdf(client, monkeypatch):
    monkeypatch.setattr(storage_module.validator, "validate", lambda _image: AnatomyValidation("test-anatomy-validator", .16, .16, .39))
    assert client.post("/api/v1/auth/login", json={"email":"student@example.com","password":"SecurePass123!"}).status_code == 200
    study = client.post("/api/v1/studies", json={"modality":"CR"}).json()
    sid = study["id"]
    assert client.post(f"/api/v1/studies/{sid}/images", files={"file":("xray.png",png_bytes(),"image/png")}).status_code == 201
    visualization = np.zeros((256,256,3), dtype=np.uint8)
    fake_result = InferenceResult(
        predictions=[{"label":"Pneumonia","score":.82,"threshold":.4,"is_positive":True}],
        heatmap=visualization,
        overlay=visualization,
        target_label="Pneumonia",
    )
    monkeypatch.setattr(router_module.engine, "analyze", lambda _path: fake_result)
    analyzed = client.post(f"/api/v1/studies/{sid}/analyze")
    assert analyzed.status_code == 202
    job_id = analyzed.json()["job_id"]
    assert client.get(f"/api/v1/analysis/{job_id}").json()["status"] == "completed"
    report = client.get(f"/api/v1/studies/{sid}/report").json()
    assert report["specialty"] == "Pulmonology"
    assert "not confirmed" in report["observations"].lower()
    assert client.post("/api/v1/auth/login", json={"email":"doctor@example.com","password":"SecurePass123!"}).status_code == 200
    reviewed = client.post(f"/api/v1/studies/{sid}/reviews", json={"decision":"approved","comments":"Reviewed against source.","report_text":"Reviewed preliminary model signal; correlate clinically."})
    assert reviewed.status_code == 201
    assert reviewed.json()["version"] == 1
    pdf = client.get(f"/api/v1/studies/{sid}/report/pdf")
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")

