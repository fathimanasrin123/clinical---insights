# AI model, data, and evaluation

## Selected model

`densenet121-res224-all` from TorchXRayVision was selected because its weights are public, the 18 outputs and operating points are explicit, preprocessing is documented, and the main library is Apache-2.0. Upstream training/evaluation methodology is described in the cited model card and paper. Dataset licenses and access terms remain independent; no dataset is bundled here.

The preprocessing chain converts accepted pixels to grayscale, normalizes the 8-bit range according to TorchXRayVision, center-crops, and resizes to 224×224. Inference uses raw sigmoid scores. Each score is compared with the corresponding upstream operating threshold.

## Input-scope validation

Before storage and pathology inference, the application runs TorchXRayVision's pretrained ChestX-Det PSPNet at 512×512. The validator requires plausible, separated left and right lung masks plus at least one central thoracic structure (heart, mediastinum, or spine). Blank/near-blank images, strongly chromatic photographs or screenshots, implausible dimensions, noise, and inputs without recognizable frontal chest anatomy return HTTP 422 and never reach the pathology classifier. DICOM metadata is also checked for CR/DX modality, chest body part when present, and frontal AP/PA view when present.

This is an input-scope safety gate, not proof that an image is diagnostically adequate. Unusual positioning, severe disease, cropped radiographs, pediatric anatomy, or domain shift can cause false rejection or acceptance; qualified review remains required.

Grad-CAM uses gradients at DenseNet’s fourth dense block for the maximum-scoring output. It is resized to the stored source image dimensions. It communicates model influence—not exact pathology location, segmentation, causality, or diagnostic certainty. The anatomical PSPNet masks are used only for input validation and are not presented as disease localization.

## Supported labels

Atelectasis, Consolidation, Infiltration, Pneumothorax, Edema, Emphysema, Fibrosis, Effusion, Pneumonia, Pleural Thickening, Cardiomegaly, Nodule, Mass, Hernia, Lung Lesion, Fracture, Lung Opacity, and Enlarged Cardiomediastinum.

## Evaluation protocol

No project-specific accuracy number is claimed without a governed evaluation set. For a legitimate evaluation:

1. Acquire an appropriately licensed and de-identified chest-radiograph dataset.
2. Split by patient—not image—using `ml/training/patient_split.py` (70/15/15 by default).
3. Freeze the model/version, preprocessing, label mapping, and thresholds.
4. Save per-image targets and scores; run `ml/evaluation/evaluate.py`.
5. Report per-class confusion matrices, precision, recall/sensitivity, specificity, F1, and ROC-AUC with confidence intervals and cohort details.
6. Test demographic/site/device subgroups and external-domain shift.

## Limitations

Dataset shift, label noise, view position, embedded text, acquisition artifacts, pediatric studies, support devices, disease prevalence, and threshold calibration can materially change performance. A below-threshold score does not exclude disease. The anatomy gate reduces unsupported inputs but cannot guarantee correct modality, body part, projection, or diagnostic quality in every case; production use needs site-specific validation and clinical governance.

