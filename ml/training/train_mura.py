"""Train the reviewed MURA abnormality adapter used by the API.

This intentionally supports only shoulder, elbow, and wrist. The deployed app
accepts one image, so thresholds are calibrated per image using the MURA study
label inherited by that image. These metrics are not the official study-level
MURA benchmark and must not be compared to it. It does not create fracture labels.
"""

import argparse
import hashlib
import json
import random
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from PIL import Image
from sklearn.metrics import roc_auc_score, roc_curve
from torch import nn
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms
from torchvision.models import DenseNet169_Weights, densenet169


BODY_PARTS = ("shoulder", "elbow", "wrist")
ARCHITECTURE = "torchvision-densenet169"
MODEL_VERSION = "mura-densenet169-v1"


def seed_everything(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def body_part_from_path(relative_path: str) -> str:
    upper = relative_path.upper()
    for part in BODY_PARTS:
        if f"XR_{part.upper()}" in upper:
            return part
    return ""


def rows_from_mura_csv(data_root: Path, split: str) -> pd.DataFrame:
    csv_path = data_root / f"{split}_image_paths.csv"
    if not csv_path.is_file():
        raise FileNotFoundError(f"Expected official MURA manifest: {csv_path}")
    paths = pd.read_csv(csv_path, header=None, names=["relative_path"])
    paths["body_part"] = paths.relative_path.map(body_part_from_path)
    paths = paths[paths.body_part.isin(BODY_PARTS)].copy()
    paths["target"] = paths.relative_path.str.contains("_positive/").astype(int)
    paths["study_id"] = paths.relative_path.map(lambda value: str(Path(value).parent))

    def resolve(value: str) -> str:
        candidate = data_root.parent / value
        if candidate.is_file():
            return str(candidate)
        candidate = data_root / value
        if candidate.is_file():
            return str(candidate)
        raise FileNotFoundError(f"MURA image listed in the manifest was not found: {value}")

    paths["path"] = paths.relative_path.map(resolve)
    return paths[["path", "study_id", "body_part", "target"]].reset_index(drop=True)


class MuraDataset(Dataset):
    def __init__(self, frame: pd.DataFrame, training: bool) -> None:
        self.frame = frame
        operations = [transforms.Resize((320, 320))]
        if training:
            operations += [transforms.RandomHorizontalFlip(), transforms.RandomRotation(30)]
        operations += [
            transforms.ToTensor(),
            transforms.Normalize(
                mean=(0.485, 0.456, 0.406),
                std=(0.229, 0.224, 0.225),
            ),
        ]
        self.transform = transforms.Compose(operations)

    def __len__(self) -> int:
        return len(self.frame)

    def __getitem__(self, index: int):
        row = self.frame.iloc[index]
        image = Image.open(row.path).convert("RGB")
        return {
            "image": self.transform(image),
            "target": torch.tensor(float(row.target), dtype=torch.float32),
            "body_part": row.body_part,
            "study_id": row.study_id,
        }


def class_weights(frame: pd.DataFrame) -> dict[tuple[str, int], float]:
    counts = Counter(zip(frame.body_part, frame.target))
    result = {}
    for part in BODY_PARTS:
        normal = counts[(part, 0)]
        abnormal = counts[(part, 1)]
        total = normal + abnormal
        if not normal or not abnormal:
            raise ValueError(f"Both classes are required for {part}.")
        result[(part, 0)] = abnormal / total
        result[(part, 1)] = normal / total
    return result


def train_epoch(model, loader, optimizer, device, weights) -> float:
    model.train()
    losses = []
    criterion = nn.BCEWithLogitsLoss(reduction="none")
    for batch in loader:
        images = batch["image"].to(device)
        targets = batch["target"].to(device)
        sample_weights = torch.tensor(
            [weights[(part, int(target))] for part, target in zip(batch["body_part"], targets.tolist())],
            device=device,
        )
        optimizer.zero_grad(set_to_none=True)
        logits = model(images)[:, 0]
        loss = (criterion(logits, targets) * sample_weights).mean()
        loss.backward()
        optimizer.step()
        losses.append(float(loss.detach()))
    return float(np.mean(losses))


@torch.inference_mode()
def validate(model, loader, device) -> tuple[dict, dict[str, float]]:
    model.eval()
    rows = []
    for batch in loader:
        scores = torch.sigmoid(model(batch["image"].to(device))[:, 0]).cpu().numpy()
        for study_id, part, target, score in zip(
            batch["study_id"], batch["body_part"], batch["target"].numpy(), scores
        ):
            rows.append(
                {
                    "study_id": study_id,
                    "body_part": part,
                    "target": int(target),
                    "score": float(score),
                }
            )
    images = pd.DataFrame(rows)
    metrics = {}
    thresholds = {}
    for part in BODY_PARTS:
        subset = images[images.body_part == part]
        auc = roc_auc_score(subset.target, subset.score)
        false_positive_rate, true_positive_rate, candidates = roc_curve(subset.target, subset.score)
        best = int(np.argmax(true_positive_rate - false_positive_rate))
        threshold = float(candidates[best])
        predicted = subset.score.to_numpy() >= threshold
        target = subset.target.to_numpy().astype(bool)
        sensitivity = float((predicted & target).sum() / max(target.sum(), 1))
        specificity = float(((~predicted) & (~target)).sum() / max((~target).sum(), 1))
        thresholds[part] = threshold
        metrics[part] = {
            "image_count": int(len(subset)),
            "auroc": float(auc),
            "threshold": threshold,
            "sensitivity": sensitivity,
            "specificity": specificity,
        }
    metrics["macro_auroc"] = float(np.mean([metrics[part]["auroc"] for part in BODY_PARTS]))
    return metrics, thresholds


def save_checkpoint(path: Path, model, thresholds: dict, metrics: dict, epoch: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    state_dict = {name: tensor.detach().cpu() for name, tensor in model.state_dict().items()}
    torch.save(
        {
            "architecture": ARCHITECTURE,
            "version": MODEL_VERSION,
            "body_parts": list(BODY_PARTS),
            "task": "MURA per-image abnormality signal using inherited study labels",
            "input_size": 320,
            "thresholds": thresholds,
            "validation_metrics": metrics,
            "epoch": epoch,
            "state_dict": state_dict,
        },
        path,
    )
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    path.with_suffix(".metrics.json").write_text(
        json.dumps({"sha256": digest, "metrics": metrics}, indent=2),
        encoding="utf-8",
    )
    print(f"saved={path} sha256={digest}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("data_root", type=Path, help="Path to the extracted MURA-v1.1 directory")
    parser.add_argument("--output", type=Path, default=Path("model-cache/mura-densenet169.pt"))
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--learning-rate", type=float, default=1e-4)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    seed_everything(args.seed)
    train_frame = rows_from_mura_csv(args.data_root, "train")
    valid_frame = rows_from_mura_csv(args.data_root, "valid")
    print(f"train_images={len(train_frame)} valid_images={len(valid_frame)} parts={BODY_PARTS}")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = densenet169(weights=DenseNet169_Weights.DEFAULT)
    model.classifier = nn.Linear(model.classifier.in_features, 1)
    model.to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=args.learning_rate)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode="max", factor=0.1, patience=1
    )
    train_loader = DataLoader(
        MuraDataset(train_frame, training=True),
        batch_size=args.batch_size,
        shuffle=True,
        num_workers=args.workers,
        pin_memory=device.type == "cuda",
    )
    valid_loader = DataLoader(
        MuraDataset(valid_frame, training=False),
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=args.workers,
        pin_memory=device.type == "cuda",
    )
    weights = class_weights(train_frame)
    best_auc = -1.0
    for epoch in range(1, args.epochs + 1):
        loss = train_epoch(model, train_loader, optimizer, device, weights)
        metrics, thresholds = validate(model, valid_loader, device)
        macro_auc = metrics["macro_auroc"]
        scheduler.step(macro_auc)
        print(f"epoch={epoch} loss={loss:.5f} macro_auroc={macro_auc:.5f}")
        if macro_auc > best_auc:
            best_auc = macro_auc
            save_checkpoint(args.output, model, thresholds, metrics, epoch)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"training failed: {exc}", file=sys.stderr)
        raise
