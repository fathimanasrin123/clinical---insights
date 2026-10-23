from types import SimpleNamespace
from app.services.reports import observation_text, specialty_for


def test_specialty_mapping_uses_supported_labels():
    assert specialty_for(["Pneumonia"]) == "Pulmonology"
    assert specialty_for(["Cardiomegaly"]) == "Cardiology"
    assert "unavailable" in specialty_for([])


def test_observations_do_not_claim_diagnosis():
    text = observation_text([SimpleNamespace(label="Pneumonia", score=.8, is_positive=True)])
    assert "model outputs" in text.lower()
    assert "confirmed" in text.lower()

