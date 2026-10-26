# Shoulder, elbow, and wrist findings model

## Scope

The regional findings workflow intentionally supports only:

- shoulder;
- elbow;
- wrist.

The output is one binary **musculoskeletal abnormality signal**. It is not a fracture classifier and cannot distinguish fracture, fixation hardware, degenerative disease, lesion, or subluxation. The MURA labels contain all of those categories under the single “abnormal” label.

Chest retains its existing 18-label model. No other body part is shown in the upload UI.

## Why a local checkpoint is required

Stanford published the MURA dataset, task, baseline architecture, and evaluation, but not an authoritative production checkpoint for this application. Community checkpoints commonly relabel MURA’s broad abnormal category as “fracture,” which is not supported by the dataset labels. The application therefore refuses to enable regional findings until a checkpoint with the expected architecture, body-part set, calibrated thresholds, and model state is installed.

## Training data

Download MURA through the Stanford AIMI data portal and accept its data-use terms. Extract it so the official manifests are present:

```text
MURA-v1.1/
├── train_image_paths.csv
├── valid_image_paths.csv
├── train/
└── valid/
```

The training script uses the official patient-separated train and validation partitions and filters to shoulder, elbow, and wrist.

## Train and calibrate

Run from the repository root in a Python 3.11 environment. A CUDA GPU is strongly recommended.

```bash
python ml/training/train_mura.py /path/to/MURA-v1.1 \
  --output model-cache/mura-densenet169.pt \
  --epochs 20 \
  --batch-size 8
```

The script:

1. initializes TorchVision DenseNet-169 with ImageNet weights;
2. replaces the classifier with a single abnormality logit;
3. resizes images to 320×320 and applies ImageNet normalization;
4. applies training flips and rotations following the published baseline;
5. uses body-part/class-weighted binary cross entropy;
6. evaluates at image level to match the current single-image upload contract;
7. calculates a separate image-level validation threshold for each body part;
8. saves only the best macro-AUROC checkpoint and a metrics/sha256 sidecar.

Do not promote a checkpoint based only on the same validation partition used to choose thresholds. Before real use, freeze the checkpoint and evaluate it on a separate governed test/external cohort, including projection, device, age, and site subgroups.

## Configure the API

Copy the SHA-256 value printed after training into `.env`:

```dotenv
MURA_WEIGHTS=/app/model-cache/mura-densenet169.pt
MURA_WEIGHTS_SHA256=<sha256-from-training-output>
```

For local development when starting Uvicorn from `backend/`, set `MURA_WEIGHTS=../model-cache/mura-densenet169.pt` and `MODEL_CACHE=../model-cache`. Docker Compose bind-mounts the repository's ignored `model-cache/` directory at `/app/model-cache`, so the same trained file is available inside the backend container. Restart the backend. `GET /api/v1/models/registry` will then report `analysis_available: true` for shoulder, elbow, and wrist.

## Inference and reporting

```mermaid
flowchart LR
  I[Shoulder / elbow / wrist X-ray] --> V[FleXray anatomy validation]
  V --> D[DenseNet-169 abnormality model]
  D --> P[Calibrated regional threshold]
  D --> G[Grad-CAM influence map]
  P --> R[Preliminary orthopedic report]
  G --> R
  R --> C[Clinician review]
```

The report uses careful language:

- threshold-positive: “musculoskeletal abnormality signal”;
- below threshold: no supported signal exceeded the threshold, which does not exclude disease;
- never automatically states “fracture,” “normal,” or a named diagnosis.

## Current limitation

The application accepts one image per study, while the published MURA benchmark averages predictions across all views in a study. The training script therefore calibrates per-image thresholds to match deployment, but each image inherits its study label. These results are not directly comparable to official MURA study-level performance. Deployed results must be described as per-image preliminary signals until multi-view upload and aggregation are implemented.

## References

- Stanford MURA portal: https://aimi.stanford.edu/datasets/mura-msk-xrays
- Published MURA model/task: https://arxiv.org/abs/1712.06957
