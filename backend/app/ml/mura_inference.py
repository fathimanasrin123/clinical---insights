import hashlib
from pathlib import Path

import numpy as np
from PIL import Image

from app.core.config import settings
from app.ml.inference import InferenceResult, ModelUnavailable
from app.models.entities import BodyPart


MODEL_ID = "local/mura-densenet169-abnormality"
MODEL_ARCHITECTURE = "torchvision-densenet169"
SUPPORTED_BODY_PARTS = frozenset({BodyPart.shoulder, BodyPart.elbow, BodyPart.wrist})
FINDING_LABEL = "Musculoskeletal abnormality"


def validate_checkpoint_metadata(checkpoint: dict) -> tuple[dict[str, float], str]:
    if checkpoint.get("architecture") != MODEL_ARCHITECTURE:
        raise ModelUnavailable(
            f"MURA checkpoint architecture must be '{MODEL_ARCHITECTURE}'."
        )
    body_parts = set(checkpoint.get("body_parts", []))
    expected = {part.value for part in SUPPORTED_BODY_PARTS}
    if body_parts != expected:
        raise ModelUnavailable(
            f"MURA checkpoint body parts must be exactly {sorted(expected)}."
        )
    thresholds = checkpoint.get("thresholds")
    if not isinstance(thresholds, dict):
        raise ModelUnavailable("MURA checkpoint does not contain calibrated thresholds.")
    parsed = {}
    for part in expected:
        try:
            value = float(thresholds[part])
        except (KeyError, TypeError, ValueError) as exc:
            raise ModelUnavailable(f"MURA checkpoint is missing a threshold for {part}.") from exc
        if not 0 < value < 1:
            raise ModelUnavailable(f"MURA threshold for {part} must be between 0 and 1.")
        parsed[part] = value
    version = str(checkpoint.get("version", "unversioned"))
    if not checkpoint.get("state_dict"):
        raise ModelUnavailable("MURA checkpoint does not contain model weights.")
    return parsed, version


class MuraAbnormalityEngine:
    def __init__(self) -> None:
        self.model = None
        self.thresholds: dict[str, float] = {}
        self.version = "not_loaded"
        self.error: str | None = None

    def weights_available(self) -> bool:
        return settings.mura_weights.is_file()

    def _verify_checksum(self, path: Path) -> None:
        expected = settings.mura_weights_sha256.strip().lower()
        if not expected:
            return
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != expected:
            raise ModelUnavailable("MURA checkpoint checksum does not match MURA_WEIGHTS_SHA256.")

    def load(self) -> None:
        if self.model is not None:
            return
        try:
            import torch
            from torch import nn
            from torchvision.models import densenet169

            path = settings.mura_weights
            if not path.is_file():
                raise ModelUnavailable(
                    f"MURA weights are not configured at {path}. Train and validate the regional model first."
                )
            self._verify_checksum(path)
            checkpoint = torch.load(path, map_location="cpu", weights_only=True)
            self.thresholds, self.version = validate_checkpoint_metadata(checkpoint)
            model = densenet169(weights=None)
            model.classifier = nn.Linear(model.classifier.in_features, 1)
            model.load_state_dict(checkpoint["state_dict"], strict=True)
            model.eval()
            self.model = model
            self.error = None
        except ModelUnavailable:
            raise
        except Exception as exc:
            self.error = str(exc)
            raise ModelUnavailable(f"Verified MURA abnormality model is unavailable: {exc}") from exc

    def preprocess(self, path: Path):
        from torchvision import transforms

        self.load()
        source = np.asarray(Image.open(path).convert("L"), dtype=np.uint8)
        image = Image.fromarray(source).convert("RGB")
        transform = transforms.Compose(
            [
                transforms.Resize((320, 320)),
                transforms.ToTensor(),
                transforms.Normalize(
                    mean=(0.485, 0.456, 0.406),
                    std=(0.229, 0.224, 0.225),
                ),
            ]
        )
        return transform(image).unsqueeze(0), source

    def analyze(self, path: Path, body_part: BodyPart) -> InferenceResult:
        if body_part not in SUPPORTED_BODY_PARTS:
            raise ModelUnavailable(f"No MURA abnormality adapter is configured for {body_part.value}.")

        import cv2
        import torch

        tensor, source = self.preprocess(path)
        activations: list[torch.Tensor] = []
        gradients: list[torch.Tensor] = []
        layer = self.model.features.denseblock4
        forward_hook = layer.register_forward_hook(
            lambda _module, _inputs, output: activations.append(output)
        )
        backward_hook = layer.register_full_backward_hook(
            lambda _module, _grad_inputs, grad_outputs: gradients.append(grad_outputs[0])
        )
        try:
            logit = self.model(tensor)[0, 0]
            score_tensor = torch.sigmoid(logit)
            score = float(score_tensor.detach())
            threshold = self.thresholds[body_part.value]
            self.model.zero_grad(set_to_none=True)
            score_tensor.backward()
            weights = gradients[-1][0].mean(dim=(1, 2), keepdim=True)
            heatmap = torch.relu((weights * activations[-1][0]).sum(dim=0)).detach().cpu().numpy()
            heatmap -= heatmap.min()
            heatmap /= heatmap.max() + 1e-8
            heatmap = cv2.resize(heatmap, (source.shape[1], source.shape[0]))
            heat = cv2.applyColorMap(np.uint8(heatmap * 255), cv2.COLORMAP_TURBO)
            base = cv2.cvtColor(source, cv2.COLOR_GRAY2BGR)
            overlay = cv2.addWeighted(base, 0.55, heat, 0.45, 0)
            return InferenceResult(
                predictions=[
                    {
                        "label": FINDING_LABEL,
                        "score": score,
                        "threshold": threshold,
                        "is_positive": score >= threshold,
                    }
                ],
                heatmap=heat,
                overlay=overlay,
                target_label=FINDING_LABEL,
            )
        finally:
            forward_hook.remove()
            backward_hook.remove()


mura_engine = MuraAbnormalityEngine()
