import numpy as np
import pytest
from fastapi import HTTPException
from PIL import Image

from app.ml.validation import UnsupportedMedicalImage, assess_anatomy_masks
from app.services.storage import _basic_quality_checks


def test_rejects_blank_image_before_anatomy_model():
    with pytest.raises(HTTPException, match="blank") as exc:
        _basic_quality_checks(Image.new("L", (512, 512), 255), is_dicom=False)
    assert exc.value.status_code == 422


def test_rejects_color_photograph_before_anatomy_model():
    pixels = np.zeros((256, 256, 3), dtype=np.uint8)
    pixels[:, :128] = [220, 30, 30]
    pixels[:, 128:] = [20, 190, 80]
    with pytest.raises(HTTPException, match="color photographs") as exc:
        _basic_quality_checks(Image.fromarray(pixels), is_dicom=False)
    assert exc.value.status_code == 422


def test_anatomy_masks_require_bilateral_lungs_and_central_structure():
    probabilities = np.zeros((14, 512, 512), dtype=np.float32)
    probabilities[4, 90:430, 285:455] = .99
    probabilities[5, 90:430, 55:225] = .99
    probabilities[13, 40:490, 235:275] = .99
    result = assess_anatomy_masks(probabilities)
    assert result.left_lung_fraction > .10
    assert result.right_lung_fraction > .10
    assert result.lung_centroid_separation > .30


def test_anatomy_masks_reject_noise_or_non_chest_output():
    with pytest.raises(UnsupportedMedicalImage, match="lung fields"):
        assess_anatomy_masks(np.zeros((14, 512, 512), dtype=np.float32))

