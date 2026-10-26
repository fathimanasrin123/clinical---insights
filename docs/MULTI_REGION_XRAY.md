# Multi-region X-ray architecture

## What is integrated

The application accepts a deliberately limited set of conventional `CR`/`DX` studies. The upload UI exposes chest, shoulder, elbow, and wrist. It validates that the selected anatomy is present before storage and consults a model-capability registry before allowing inference.

This is deliberately split into two capabilities:

1. **Anatomy validation and routing** answers “does this image plausibly contain the selected body part?”
2. **Pathology inference** answers a model-specific clinical question only when a reviewed model is registered for that region.

Chest supports its existing 18-label analysis. Shoulder, elbow, and wrist support a binary abnormality model when a validated local MURA checkpoint is installed. A non-chest image is never passed to the chest DenseNet. Missing regional weights leave the workflow validation-only and the API refuses diagnostic analysis.

## Supported routing regions

| Region | Anatomy model | Findings model | Output |
|---|---|---|---|
| Chest | ChestX-Det | TorchXRayVision DenseNet-121 | Existing 18-label signals |
| Shoulder | FleXray | Local MURA DenseNet-169 | Binary abnormality signal |
| Elbow | FleXray | Local MURA DenseNet-169 | Binary abnormality signal |
| Wrist | FleXray | Local MURA DenseNet-169 | Binary abnormality signal |

Dental radiography, mammography, CT, MRI, ultrasound, and photographs remain outside scope.

## Request flow

```mermaid
flowchart TD
  A[User selects body part and CR/DX file] --> B[Decode and basic quality checks]
  B --> C{DICOM metadata present?}
  C -->|yes| D[Verify modality and selected body part]
  C -->|no| E[Continue]
  D --> F{Selected region}
  E --> F
  F -->|Chest| G[ChestX-Det lung/thorax validation]
  F -->|Other conventional X-ray| H[FleXray pan-anatomy segmentation]
  G --> I[Model capability registry]
  H --> I
  I -->|Verified diagnostic adapter exists| J[Region-specific pathology inference]
  I -->|No verified adapter| K[Store validated study; no prediction/report]
  J --> L[Predictions, explanation, report, review]
```

## Models

### Active: chest input gate

- Model: TorchXRayVision ChestX-Det PSPNet.
- Use: requires bilateral lung fields and central thoracic anatomy for a frontal chest study.
- It does not diagnose disease.

### Active: pan-anatomy input gate

- Model: `VictorButoi/flexray`, package `flexray==1.0.2`.
- Revision: `6b63ddf09cfdff99aea494e3738cf243a4e22cdb` (pinned).
- Use: segments conventional radiographs into anatomical structures and checks those structures against the user-selected region.
- The routing check requires every configured anatomical group plus minimum mask coverage and dominance within the predicted foreground; these conservative heuristics still require validation on the target acquisition population.
- It does not classify fractures, disease, or normality.
- Scope: conventional non-dental, non-mammographic X-rays. The published weights carry a CC BY-NC 4.0 license; confirm that this is compatible with the deployment before use outside this academic prototype.

The first non-chest upload downloads the pinned FleXray bundle into `MODEL_CACHE`. A load or download failure returns HTTP 503 rather than bypassing validation.

### Active: chest pathology model

- Model: TorchXRayVision `densenet121-res224-all`.
- Use: the existing 18-label chest decision-support flow plus Grad-CAM.
- It is registered only for `body_part=chest`.

### Integrated adapter: selected upper-extremity abnormality model

MURA covers seven upper-extremity regions, but this release selects shoulder, elbow, and wrist. Its published task is **normal versus abnormal**, not a universal fracture or diagnosis classifier. The application includes the inference adapter and reproducible training/calibration script, but does not bundle an arbitrary community checkpoint. Findings become available only when `MURA_WEIGHTS` points to a locally governed checkpoint with the expected metadata.

Other upper-extremity regions, lower-extremity, spine, skull, rib, and abdominal pathology models remain outside the user-facing scope. “All body parts” cannot safely share one chest label space.

## Code boundaries

| Component | Responsibility |
|---|---|
| `models.entities.BodyPart` | Stable region identifiers persisted on each study |
| `ml.pan_anatomy` | FleXray loading, expected-structure rules, segmentation assessment |
| `ml.registry` | Declares validation model, pathology model, task, and availability by region |
| `services.storage` | Decode, quality checks, DICOM/body-part agreement, validation, protected storage |
| `api.router` | Enforces the registry before creating an analysis job |
| Upload page | Requires region selection and clearly distinguishes analysis from validation-only flows |

`GET /api/v1/models/registry` exposes the same capability information to authenticated clients.

## Adding a diagnostic model safely

For each new region/task:

1. Define the exact intended task and label meanings (for example, “upper-extremity normal/abnormal,” not “detect everything”).
2. Select a legally usable, version-pinned weight artifact and record its training cohort, projections, age range, preprocessing, and exclusions.
3. Implement a regional adapter returning the existing normalized prediction structure. Do not reuse chest thresholds.
4. Evaluate on a patient-separated, governed local/external dataset; calibrate thresholds and report per-label confidence intervals and subgroup results.
5. Add negative routing tests, wrong-body-part tests, projection checks, and failure tests.
6. Register the adapter in `ml.registry` only after review. Then enable the analysis action in the UI based on registry data.
7. Update report wording and specialty mapping for the new task, and require clinician review.

The model registry is the fail-closed control: if no verified adapter is registered, validation may succeed but diagnostic inference cannot run.

## References

- FleXray project and code: https://flexray.csail.mit.edu/ and https://github.com/VictorButoi/FleXray
- FleXray pinned model bundle: https://huggingface.co/VictorButoi/flexray
- Stanford MURA dataset/task: https://stanfordmlgroup.github.io/competitions/mura/
