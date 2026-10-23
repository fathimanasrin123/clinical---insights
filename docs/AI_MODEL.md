# AI model, data, and evaluation

## Selected model

`densenet121-res224-all` from TorchXRayVision was selected because its weights are public, the 18 outputs and operating points are explicit, preprocessing is documented, and the main library is Apache-2.0. Upstream training/evaluation methodology is described in the cited model card and paper. Dataset licenses and access terms remain independent; no dataset is bundled here.

The preprocessing chain converts accepted pixels to grayscale, normalizes the 8-bit range according to TorchXRayVision, center-crops, and resizes to 224×224. Inference uses raw sigmoid scores. Each score is compared with the corresponding upstream operating threshold.

Grad-CAM uses gradients at DenseNet’s fourth dense block for the maximum-scoring output. It is resized to the stored source image dimensions. It communicates model influence—not exact pathology location, segmentation, causality, or diagnostic certainty.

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

Dataset shift, label noise, view position, embedded text, acquisition artifacts, pediatric studies, support devices, disease prevalence, and threshold calibration can materially change performance. A below-threshold score does not exclude disease. The application does not validate whether a visually plausible radiograph is anatomically a chest image; production work needs a dedicated input-scope classifier and clinical governance.

