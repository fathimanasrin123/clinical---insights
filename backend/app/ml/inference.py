from dataclasses import dataclass
from pathlib import Path
import numpy as np
from PIL import Image
from app.core.config import settings

MODEL_ID = "torchxrayvision/densenet121-res224-all"
MODEL_VERSION = "torchxrayvision-1.3.4"
FALLBACK_THRESHOLD = 0.5


class ModelUnavailable(RuntimeError):
    pass


@dataclass
class InferenceResult:
    predictions: list[dict]
    heatmap: np.ndarray
    overlay: np.ndarray
    target_label: str


class ChestXrayEngine:
    def __init__(self):
        self.model = None
        self.xrv = None
        self.error: str | None = None
        self.thresholds = None

    def load(self):
        if self.model is not None:
            return
        try:
            import torchxrayvision as xrv
            settings.model_cache.mkdir(parents=True, exist_ok=True)
            self.model = xrv.models.DenseNet(weights=settings.model_weights, cache_dir=str(settings.model_cache), apply_sigmoid=True)
            # Preserve upstream operating points, then request raw sigmoid scores.
            # TorchXRayVision otherwise normalizes every operating point to 0.5.
            self.thresholds = np.asarray(self.model.op_threshs, dtype=float).copy()
            self.model.op_threshs = None
            self.model.apply_sigmoid = True
            self.model.eval()
            self.xrv = xrv
        except Exception as exc:
            self.error = str(exc)
            raise ModelUnavailable(f"Verified model weights are unavailable: {exc}") from exc

    def preprocess(self, path: Path):
        import torch
        self.load()
        image = np.asarray(Image.open(path).convert("L"), dtype=np.float32)
        source = image.astype(np.uint8)
        image = self.xrv.datasets.normalize(image, 255)
        image = image[None, ...]
        transform = self.xrv.datasets.XRayCenterCrop()
        resize = self.xrv.datasets.XRayResizer(224)
        image = resize(transform(image))
        return torch.from_numpy(image).unsqueeze(0).float(), source

    def analyze(self, path: Path) -> InferenceResult:
        import cv2
        import torch
        tensor, source = self.preprocess(path)
        activations: list[torch.Tensor] = []
        gradients: list[torch.Tensor] = []
        layer = self.model.features.denseblock4
        h1 = layer.register_forward_hook(lambda _m, _i, output: activations.append(output))
        h2 = layer.register_full_backward_hook(lambda _m, _gi, go: gradients.append(go[0]))
        try:
            output = self.model(tensor)[0]
            thresholds = self.thresholds
            rows = []
            for idx, label in enumerate(self.model.pathologies):
                if not label:
                    continue
                threshold = float(thresholds[idx]) if thresholds is not None and np.isfinite(thresholds[idx]) else FALLBACK_THRESHOLD
                score = float(output[idx].detach())
                rows.append({"label": label.replace("_", " "), "score": score, "threshold": threshold, "is_positive": score >= threshold})
            target_idx = int(torch.argmax(output).item())
            self.model.zero_grad(set_to_none=True)
            output[target_idx].backward()
            grads = gradients[-1][0]
            acts = activations[-1][0]
            weights = grads.mean(dim=(1, 2), keepdim=True)
            cam = torch.relu((weights * acts).sum(dim=0)).detach().cpu().numpy()
            cam -= cam.min()
            cam /= cam.max() + 1e-8
            cam = cv2.resize(cam, (source.shape[1], source.shape[0]))
            heat = cv2.applyColorMap(np.uint8(cam * 255), cv2.COLORMAP_TURBO)
            base = cv2.cvtColor(source, cv2.COLOR_GRAY2BGR)
            overlay = cv2.addWeighted(base, 0.55, heat, 0.45, 0)
            return InferenceResult(rows, heat, overlay, self.model.pathologies[target_idx].replace("_", " "))
        finally:
            h1.remove()
            h2.remove()


engine = ChestXrayEngine()

