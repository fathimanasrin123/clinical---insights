import os
from dataclasses import dataclass

import numpy as np
from PIL import Image

from app.core.config import settings
from app.ml.registry import PAN_ANATOMY_MODEL_ID, PAN_ANATOMY_MODEL_REVISION
from app.ml.validation import UnsupportedMedicalImage, ValidationModelUnavailable
from app.models.entities import BodyPart


# Each tuple is a required anatomical group. At least one alternative in every
# group must be present. These are input-routing checks, not pathology checks.
EXPECTED_GROUPS: dict[BodyPart, tuple[tuple[str, ...], ...]] = {
    BodyPart.ribs: (tuple(f"rib_{index}" for index in range(1, 13)),),
    BodyPart.shoulder: (("scapulae",), ("clavicles", "humeri")),
    BodyPart.clavicle: (("clavicles",),),
    BodyPart.humerus: (("humeri",),),
    BodyPart.elbow: (("humeri",), ("radii", "ulnae")),
    BodyPart.forearm: (("radii", "ulnae"),),
    BodyPart.wrist: (("carpals",), ("radii", "ulnae")),
    BodyPart.hand: (("carpals", "metacarpals"), ("phalanges",)),
    BodyPart.finger: (("phalanges",),),
    BodyPart.pelvis_hip: (("hips", "sacrum"), ("femurs",)),
    BodyPart.femur: (("femurs",),),
    BodyPart.knee: (("femurs",), ("tibiae", "patellae")),
    BodyPart.lower_leg: (("tibiae", "fibulae"),),
    BodyPart.ankle: (("tibiae", "fibulae"), ("tarsals",)),
    BodyPart.foot: (("tarsals", "metatarsals"), ("toes",)),
    BodyPart.cervical_spine: (tuple(f"vertebra_c{index}" for index in range(1, 8)),),
    BodyPart.thoracic_spine: (
        tuple(f"vertebra_t{index}" for index in range(1, 13)),
    ),
    BodyPart.lumbar_spine: (
        tuple(f"vertebra_l{index}" for index in range(1, 6)),
    ),
    BodyPart.skull: (("skull",),),
    BodyPart.abdomen: (
        ("vertebra_l3", "vertebra_l4", "vertebra_l5"),
        ("hips", "sacrum", "kidneys", "liver", "spleen"),
    ),
}


@dataclass(frozen=True)
class RegionAnatomyValidation:
    model: str
    model_revision: str
    body_part: str
    recognized_structures: tuple[str, ...]
    structure_fractions: dict[str, float]
    selected_anatomy_fraction: float
    selected_foreground_share: float


def assess_region_masks(
    masks: np.ndarray,
    probabilities: np.ndarray,
    label_names: tuple[str, ...],
    body_part: BodyPart,
) -> RegionAnatomyValidation:
    if body_part == BodyPart.chest:
        raise ValueError("Chest validation must use the dedicated chest validator")
    if masks.ndim == 4:
        masks = masks[0]
    if probabilities.ndim == 4:
        probabilities = probabilities[0]
    if masks.ndim != 3 or probabilities.shape != masks.shape or masks.shape[0] != len(label_names):
        raise UnsupportedMedicalImage("Anatomy validation returned an unexpected result.")

    normalized_names = tuple(
        name.strip().lower().replace("-", "_").replace(" ", "_") for name in label_names
    )
    areas = {name: float(masks[index].mean()) for index, name in enumerate(normalized_names)}
    peaks = {name: float(probabilities[index].max()) for index, name in enumerate(normalized_names)}
    groups = EXPECTED_GROUPS[body_part]
    recognized: set[str] = set()

    # A small threshold is intentional: tightly-cropped finger and spine films
    # can contain small masks. Requiring both mask area and peak confidence
    # prevents isolated probability noise from passing the check.
    for alternatives in groups:
        matches = [
            label
            for label in alternatives
            if label in areas and areas[label] >= 0.0005 and peaks[label] >= 0.65
        ]
        if not matches:
            expected = ", ".join(item.replace("_", " ") for item in alternatives[:4])
            raise UnsupportedMedicalImage(
                f"Radiograph rejected: expected {body_part.value.replace('_', ' ')} anatomy "
                f"was not recognized ({expected})."
            )
        recognized.update(matches)

    ordered = tuple(sorted(recognized))
    selected_indices = [normalized_names.index(label) for label in ordered]
    foreground_indices = [index for index, label in enumerate(normalized_names) if label != "background"]
    selected_union = np.any(masks[selected_indices] > 0, axis=0)
    foreground_union = np.any(masks[foreground_indices] > 0, axis=0)
    selected_fraction = float(selected_union.mean())
    foreground_fraction = float(foreground_union.mean())
    selected_share = selected_fraction / max(foreground_fraction, 1e-8)
    if selected_fraction < 0.003 or selected_share < 0.08:
        raise UnsupportedMedicalImage(
            f"Radiograph rejected: detected {body_part.value.replace('_', ' ')} anatomy is too limited "
            "for the selected region."
        )

    return RegionAnatomyValidation(
        model=PAN_ANATOMY_MODEL_ID,
        model_revision=PAN_ANATOMY_MODEL_REVISION,
        body_part=body_part.value,
        recognized_structures=ordered,
        structure_fractions={label: round(areas[label], 5) for label in ordered},
        selected_anatomy_fraction=round(selected_fraction, 5),
        selected_foreground_share=round(selected_share, 4),
    )


class PanAnatomyValidator:
    def __init__(self) -> None:
        self.segmenter = None
        self.error: str | None = None

    def load(self) -> None:
        if self.segmenter is not None:
            return
        try:
            cache = settings.model_cache / "huggingface"
            cache.mkdir(parents=True, exist_ok=True)
            os.environ.setdefault("HF_HOME", str(cache))
            from fxr.inference import FleXraySegmenter

            self.segmenter = FleXraySegmenter.from_pretrained(
                repo_id=settings.flexray_model_id,
                revision=settings.flexray_revision,
                device="cpu",
            )
            if not self.segmenter.label_names:
                raise RuntimeError("FleXray bundle does not declare its label schema")
            self.error = None
        except Exception as exc:
            self.error = str(exc)
            raise ValidationModelUnavailable(
                f"Multi-region X-ray anatomy model is unavailable: {exc}"
            ) from exc

    def validate(self, image: Image.Image, body_part: BodyPart) -> RegionAnatomyValidation:
        self.load()
        try:
            prediction = self.segmenter.predict(image, threshold=0.5, tta_samples=1)
            masks = prediction.masks.detach().cpu().numpy()
            probabilities = prediction.probabilities.detach().cpu().numpy()
            return assess_region_masks(masks, probabilities, tuple(self.segmenter.label_names), body_part)
        except UnsupportedMedicalImage:
            raise
        except Exception as exc:
            raise ValidationModelUnavailable(
                f"Multi-region X-ray anatomy validation failed: {exc}"
            ) from exc


pan_validator = PanAnatomyValidator()
