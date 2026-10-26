# AI model, data, and evaluation

## Selected chest pathology model

`densenet121-res224-all` from TorchXRayVision was selected because its weights are public, the 18 outputs and operating points are explicit, preprocessing is documented, and the main library is Apache-2.0. Upstream training/evaluation methodology is described in the cited model card and paper. Dataset licenses and access terms remain independent; no dataset is bundled here.

The preprocessing chain converts accepted pixels to grayscale, normalizes the 8-bit range according to TorchXRayVision, center-crops, and resizes to 224×224. Inference uses raw sigmoid scores. Each score is compared with the corresponding upstream operating threshold.

## Input-scope validation

For chest studies, the application runs TorchXRayVision's pretrained ChestX-Det PSPNet at 512×512 before storage and pathology inference. The validator requires plausible, separated left and right lung masks plus at least one central thoracic structure (heart, mediastinum, or spine).

For shoulder, elbow, and wrist radiographs, the application runs the pinned `VictorButoi/flexray` pan-anatomy segmentation bundle and checks region-specific structures. This model is used only to validate and route input; its anatomical masks are not pathology findings.

Blank/near-blank images, strongly chromatic photographs or screenshots, implausible dimensions, noise, and inputs without the selected anatomy return HTTP 422. DICOM metadata is checked for CR/DX modality and agreement with the selected body part when present; chest studies additionally require frontal AP/PA view metadata when present.

This is an input-scope safety gate, not proof that an image is diagnostically adequate. Unusual positioning, severe disease, cropped radiographs, pediatric anatomy, or domain shift can cause false rejection or acceptance; qualified review remains required.

Grad-CAM uses gradients at DenseNet’s fourth dense block for the maximum-scoring output. It is resized to the stored source image dimensions. It communicates model influence—not exact pathology location, segmentation, causality, or diagnostic certainty. The ChestX-Det and FleXray masks are used only for input validation and routing and are not presented as disease localization.

The FleXray package is pinned to `1.0.2` and its model weights to commit `6b63ddf09cfdff99aea494e3738cf243a4e22cdb`. The published model weights are CC BY-NC 4.0, so deployment licensing must be reviewed independently from the Python package license. See [the multi-region architecture](MULTI_REGION_XRAY.md) for the complete capability matrix and model-onboarding process.

## Selected upper-extremity findings model

The application contains a separate TorchVision DenseNet-169 adapter for shoulder, elbow, and wrist. It follows the MURA binary abnormality task and 320×320/ImageNet preprocessing described by the dataset authors. Each region has a separately calibrated validation threshold. The model emits one label: `Musculoskeletal abnormality`.

The application does not bundle an unofficial checkpoint. The adapter becomes available only when `MURA_WEIGHTS` references a checkpoint created by [the governed training pipeline](MURA_MODEL.md). A missing, malformed, wrong-region, or checksum-mismatched checkpoint fails closed.

MURA’s abnormal label may represent fracture, hardware, degenerative joint disease, lesion, subluxation, or another abnormality. Therefore this output must never be renamed “fracture probability.”

## Supported chest labels

Atelectasis, Consolidation, Infiltration, Pneumothorax, Edema, Emphysema, Fibrosis, Effusion, Pneumonia, Pleural Thickening, Cardiomegaly, Nodule, Mass, Hernia, Lung Lesion, Fracture, Lung Opacity, and Enlarged Cardiomediastinum.

## Evaluation protocol

No project-specific accuracy number is claimed without a governed evaluation set. For a legitimate evaluation:

1. Acquire an appropriately licensed and de-identified dataset for the exact model task.
2. Split by patient—not image—using `ml/training/patient_split.py` (70/15/15 by default).
3. Freeze the model/version, preprocessing, label mapping, and thresholds.
4. Save per-image targets and scores; run `ml/evaluation/evaluate.py`.
5. Report per-class confusion matrices, precision, recall/sensitivity, specificity, F1, and ROC-AUC with confidence intervals and cohort details.
6. Test demographic/site/device/subregion subgroups and external-domain shift.

## Limitations

Dataset shift, label noise, view position, embedded text, acquisition artifacts, pediatric studies, support devices, disease prevalence, and threshold calibration can materially change performance. A below-threshold score does not exclude disease. Anatomy gates reduce unsupported inputs but cannot guarantee correct modality, body part, projection, or diagnostic quality in every case. FleXray structure presence is not evidence of a normal study. Production use needs site-specific validation and clinical governance.

