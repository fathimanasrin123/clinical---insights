# Model card: TorchXRayVision DenseNet121 (all datasets)

- Registry ID: `densenet121-res224-all`
- Architecture: DenseNet-121, single-channel 224×224 input
- Source: https://github.com/mlmed/torchxrayvision
- Published methodology: https://arxiv.org/abs/2002.02497
- Library license: Apache-2.0; source-dataset terms remain applicable
- Training collection identifier from upstream: NIH, PadChest, CheXpert, MIMIC-CXR, Google/OpenI, and RSNA combinations
- Outputs: the 18 labels returned by the upstream model object
- Thresholds: upstream per-label operating thresholds; raw sigmoid scores are retained

The repository does not claim local accuracy until `ml/evaluation/evaluate.py` is run on a held-out, patient-separated, appropriately governed dataset. This model is for research/education and is not a certified diagnostic device.

