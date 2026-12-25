# BoardGuard validation record

## What was executed

- 17 automated Python unit / API integration tests: all passed. See automated_test_results.txt.
- Reference fixtures: all six expected decisions matched (one PASS, four FAIL, one REVIEW). At IoU >= 0.33, 6 matched locations, 0 false positives and 0 false negatives. At the stricter IoU >= 0.50, 4 matches, 2 false positives and 2 false negatives, yielding 66.7% precision and recall. These are deterministic synthetic fixtures with very limited variety, not generalization statistics.
- Real PyTorch/Ultralytics training: 12 warm-up epochs from scratch at 256 pixels, followed by 65 epochs initialized with the final warm-up weights at 320 pixels. Best validation checkpoint selected by underlying trainer; model artifacts and CSV training histories included.
- Held-out model evaluation at 320 pixels (20 independent synthetic images, 29 objects):
  - Precision: 97.57%
  - Recall: 100.00%
  - mAP@0.50: 100.00%
  - mAP@0.50:0.95: 86.46%
- Actual YOLO API smoke test: five synthetic fixtures, detected clean, open trace, bridge, missing component and mixed; all expected class checks passed. Outside-domain user upload returned REVIEW. See yolo_smoke_test.txt.
- Browser end-to-end: reference inspection, annotated/test/reference/mask/heatmap tabs, CSV download, history reopening, result highlight, real YOLO inference and metrics display, drawn ROI upload, responsive width of 390px. No JavaScript page errors observed. Screenshots are from actual running application.

## Important scope

All provided accuracy-like metrics relate only to artificial fixtures, including the small 20-image held-out test split. They are deliberately **not** described as commercial PCB accuracy. The synthetic model has not been validated on DeepPCB, actual PCB photography or industrial equipment. The DeepPCB download failed in the build environment; the converter's expected official layout and label mapping were tested with local artificial files, and the real-data workflow is available in the README. Windows installation and industrial camera / PLC integration were not tested here. The tested environment is Linux with Python 3.12 and CPU PyTorch; see build_environment.json. Training and inference results can vary across environments.

Use the exact bundled synthetic dataset or generate new splits using scripts/make_training_demo.py, but for evidence of real-world performance gather approved production-like data, split by physical board and lot, and report per-class precision, recall, mAP and board-level false-reject / miss rates.
