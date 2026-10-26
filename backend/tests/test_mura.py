import pytest

from app.ml.inference import ModelUnavailable
from app.ml.mura_inference import MODEL_ARCHITECTURE, validate_checkpoint_metadata
from app.services.reports import observation_text, specialty_for


class Prediction:
    label = "Musculoskeletal abnormality"
    score = 0.82
    threshold = 0.55
    is_positive = True


def checkpoint(**overrides):
    value = {
        "architecture": MODEL_ARCHITECTURE,
        "version": "test-v1",
        "body_parts": ["shoulder", "elbow", "wrist"],
        "thresholds": {"shoulder": 0.5, "elbow": 0.55, "wrist": 0.6},
        "state_dict": {"features.conv0.weight": object()},
    }
    value.update(overrides)
    return value


def test_mura_checkpoint_requires_all_regions_and_calibrated_thresholds():
    thresholds, version = validate_checkpoint_metadata(checkpoint())
    assert thresholds["wrist"] == 0.6
    assert version == "test-v1"

    with pytest.raises(ModelUnavailable, match="body parts"):
        validate_checkpoint_metadata(checkpoint(body_parts=["wrist"]))
    with pytest.raises(ModelUnavailable, match="threshold"):
        validate_checkpoint_metadata(
            checkpoint(thresholds={"shoulder": 0.5, "elbow": 0.5, "wrist": 1.2})
        )


def test_mura_report_does_not_call_abnormality_a_fracture():
    text = observation_text([Prediction()])
    assert "musculoskeletal abnormality signal" in text
    assert "cannot distinguish fracture" in text
    assert specialty_for([Prediction.label]) == "Orthopedics"
