from dataclasses import dataclass
from PIL import Image
import numpy as np

from app.core.config import settings


VALIDATOR_ID = "torchxrayvision/chestx-det-pspnet"
VALIDATOR_VERSION = "torchxrayvision-1.3.4"


class UnsupportedMedicalImage(ValueError):
    """Raised when the pixels do not contain plausible frontal chest anatomy."""


class ValidationModelUnavailable(RuntimeError):
    """Raised when the required pretrained anatomy model cannot be loaded."""


@dataclass(frozen=True)
class AnatomyValidation:
    model: str
    left_lung_fraction: float
    right_lung_fraction: float
    lung_centroid_separation: float


def assess_anatomy_masks(probabilities: np.ndarray) -> AnatomyValidation:
    """Validate plausible bilateral lung anatomy from ChestX-Det probabilities.

    ChestX-Det channels 4 and 5 are the left and right lung. These checks are
    deliberately conservative and validate input scope, not image normality.
    """
    if probabilities.shape != (14, 512, 512):
        raise UnsupportedMedicalImage("Chest anatomy validation returned an unexpected result.")

    lungs = []
    for index in (4, 5):
        probability = probabilities[index]
        mask = probability >= 0.5
        ys, xs = np.where(mask)
        area = float(mask.mean())
        if area < 0.025 or area > 0.40 or len(xs) == 0 or float(probability.max()) < 0.80:
            raise UnsupportedMedicalImage(
                "Chest radiograph rejected: recognizable left and right lung fields were not found."
            )
        width = float((xs.max() - xs.min() + 1) / 512)
        height = float((ys.max() - ys.min() + 1) / 512)
        if width < 0.10 or height < 0.25:
            raise UnsupportedMedicalImage(
                "Chest radiograph rejected: the detected lung fields are incomplete or implausible."
            )
        lungs.append({"area": area, "x": float(xs.mean() / 512), "y": float(ys.mean() / 512)})

    total_lung_area = lungs[0]["area"] + lungs[1]["area"]
    separation = abs(lungs[0]["x"] - lungs[1]["x"])
    vertical_difference = abs(lungs[0]["y"] - lungs[1]["y"])
    if total_lung_area < 0.12 or total_lung_area > 0.70 or separation < 0.14 or vertical_difference > 0.22:
        raise UnsupportedMedicalImage(
            "Chest radiograph rejected: plausible bilateral frontal chest anatomy was not recognized."
        )

    # At least one central thoracic structure should also be confidently present.
    central_structure_area = max(float((probabilities[index] >= 0.5).mean()) for index in (8, 11, 13))
    if central_structure_area < 0.005:
        raise UnsupportedMedicalImage(
            "Chest radiograph rejected: central thoracic anatomy was not recognized."
        )

    return AnatomyValidation(
        model=VALIDATOR_ID,
        left_lung_fraction=round(lungs[0]["area"], 4),
        right_lung_fraction=round(lungs[1]["area"], 4),
        lung_centroid_separation=round(separation, 4),
    )


class ChestRadiographValidator:
    def __init__(self):
        self.model = None
        self.xrv = None
        self.error: str | None = None

    def load(self) -> None:
        if self.model is not None:
            return
        try:
            import torchxrayvision as xrv

            settings.model_cache.mkdir(parents=True, exist_ok=True)
            self.model = xrv.baseline_models.chestx_det.PSPNet(cache_dir=str(settings.model_cache))
            self.model.eval()
            self.xrv = xrv
            self.error = None
        except Exception as exc:
            self.error = str(exc)
            raise ValidationModelUnavailable(
                f"Chest X-ray validation model is unavailable: {exc}"
            ) from exc

    def validate(self, image: Image.Image) -> AnatomyValidation:
        import torch

        self.load()
        pixels = np.asarray(image.convert("L"), dtype=np.float32)
        pixels = self.xrv.datasets.normalize(pixels, 255)[None, ...]
        pixels = self.xrv.datasets.XRayCenterCrop()(pixels)
        pixels = self.xrv.datasets.XRayResizer(512)(pixels)
        tensor = torch.from_numpy(pixels).unsqueeze(0).float()
        with torch.inference_mode():
            probabilities = torch.sigmoid(self.model(tensor))[0].cpu().numpy()
        return assess_anatomy_masks(probabilities)


validator = ChestRadiographValidator()

