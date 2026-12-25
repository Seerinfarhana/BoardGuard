# Start BoardGuard in 5 minutes (Windows)

1. Extract this ZIP completely.
2. Open the BoardGuard folder.
3. Double-click setup_windows.bat (Python 3.11 or 3.12 should already be installed).
4. After setup succeeds, double-click start_windows.bat.
5. Open http://127.0.0.1:8000.
6. Click Run inspection on Mixed defects. Expect FAIL, three colored bounding boxes and downloadable reports. Known-good board should PASS; Shifted board should REVIEW.

To enable the bundled **real YOLO synthetic-demo model**, see README.md section 2 (install optional AI dependencies). Choose YOLO object detection, select the Multiple trained classes sample and run.

The ZIP contains the project source, actual model checkpoint, 140 synthetic training/validation/test images and annotations, test evidence, and instructions for training with real data. The synthetic-only model is not a real manufacturing-defect classifier. DeepPCB training and actual production evaluation are separate next steps; see README.md section 4.

See docs/VALIDATION.md for scope and results. No API keys are needed.
