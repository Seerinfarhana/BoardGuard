# BoardGuard
### AI-Based PCB Defect Detection and Component Inspection

A local-first visual inspection workstation for electronics manufacturing research and portfolio demonstrations. Implements a working reference-based OpenCV pipeline and optional YOLO object detection using a real, trained synthetic demonstration model. The full interface is implemented in HTML, CSS and JavaScript, with a FastAPI / Python backend and SQLite storage.

> **Read first:** This is a functional student/research prototype, not a certified automated optical inspection (AOI) machine. It does not guarantee 100% defect detection. It does not test electrical continuity, hidden solder joints, internal layers, or component values. The bundled PCB images are artificial test fixtures. The bundled YOLO checkpoint is trained on synthetic patterns, **not on actual DeepPCB images or manufacturing samples**; it is included so inference can be demonstrated rather than simulated. Real-world model training and validation remain necessary.

## 1. Quick start (Windows / VS Code)

Recommended: Python 3.11 or 3.12 (64 bit), 8 GB RAM and a modern browser. No GPU or API key is needed for reference comparison.

1. Extract the ZIP completely. Open the BoardGuard folder in Visual Studio Code.
2. In the VS Code terminal (PowerShell), confirm you have Python:
   ```powershell
   python --version
   ```
3. Create an isolated environment and install the core packages:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install --upgrade pip
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
4. Start the server:
   ```powershell
   .\.venv\Scripts\python.exe run.py
   ```
5. Open **http://127.0.0.1:8000** in Chrome or Edge. Select **Mixed defects** and click **Run inspection**. You should see three visual findings, FAIL, a heatmap and annotated bounding boxes. Try Known-good board for PASS and Shifted board for REVIEW.
6. Stop the server with Ctrl+C.

Alternatively, double-click setup_windows.bat once, then start_windows.bat whenever you want to run the application.

macOS/Linux:
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py
```

## 2. AI mode (optional installation; CPU works)

The core app works without installing a deep learning framework. For YOLO inference, stop the server, then use:

```powershell
.\.venv\Scripts\python.exe -m pip install torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements-ai.txt
.\.venv\Scripts\python.exe run.py
```

Use the official PyTorch installation instructions (https://pytorch.org/get-started/locally/) if your platform or GPU requires another wheel. The AI dependencies are much larger than the core dependencies. In the **Model & dataset** page, confirm that demo.pt is configured. Switch Detection method to **YOLO object detection** and choose a held-out synthetic sample. It uses actual model weights and inference. Synthetic model scores are confidence estimates; do not treat them as accuracy guarantees.

For reference + detector evidence choose **Hybrid**. The bundled model is not validated on the larger reference fixtures or real uploaded boards, so model-containing inspections outside its training-style demo domain are deliberately marked REVIEW. Hybrid mode reports independent evidence and does not merge overlapping physical findings.

## 3. Inspection workflow

- **Reference comparison:** photograph a known-good golden PCB and the target PCB using the same fixture, face, focus, lighting, scale and framing. Upload both. The system applies constrained translation registration, robust exposure compensation, Gaussian smoothing, pixelwise difference thresholding, morphological closing, connected component analysis and bounding boxes.
- **Component inspection:** the visual region editor allows drawing named rectangles around components on the reference. Select *Upload images*, choose a golden reference, choose *Draw component regions*, drag rectangles, give each a unique name, and use the regions. If a sufficient fraction of a region changes, the engine reports a component mismatch (a possible missing, misaligned or wrong component). You can also import/export JSON. Regions use normalized [x1,y1,x2,y2] coordinates from 0 to 1 and are evaluated in aligned reference coordinates.
- **YOLO detection:** takes a single image and detects classes learned by the configured checkpoint. Ultralytics applies resizing, inference, confidence filtering and NMS. A generic COCO model is not a PCB defect detector.
- **Hybrid:** runs both methods on the aligned test image, preserving source and score meaning.
- **Review:** click a finding row to highlight the bounding box. Switch among annotated, reference, test, original, heatmap and binary mask images when available.
- **Reports:** download the annotated image, JSON inspection record or per-finding CSV. Reopen prior inspections from Inspection history.

### Tuning
Difference threshold (15 to 120): lower is more sensitive and may increase false positives. Minimum area (8 to 5000 pixels): filters isolated small regions. Auto-align: corrects modest translation; does not handle rotation/perspective or arbitrary board pose. Confidence (.10 to .95): model detection threshold. In production, use a validation dataset to select settings based on the cost of missed defects and false rejects.

### Decisions
- PASS: no findings at the active thresholds, with no triggered review gate.
- FAIL: one or more findings with no review gate.
- REVIEW: an uncertain acquisition, partial alignment coverage, large-area mismatch, low texture, or synthetic model applied outside its demo domain. A REVIEW may still contain findings.

Reference scores are change ratios or normalized color difference, **not statistical confidence**. Brighter/darker changes are localized anomalies, not proof of an electrical short/open. ROI "component mismatch" is not proof of absence. YOLO scores come from the trained detector.

## 4. Train your own real PCB detector

### A. Bare-board trace defects: DeepPCB (research use)

DeepPCB contains paired defect-free templates and test images with annotations for six visible copper-pattern defect types. Its class order is 1=open, 2=short, 3=mousebite, 4=spur, 5=spurious copper, 6=pin hole. It does **not** label missing ICs on populated assemblies. See https://github.com/tangsanli5201/DeepPCB for data access, citation and research-use conditions.

Download or clone the official repository on your computer and put it in datasets/DeepPCB:
```powershell
git clone https://github.com/tangsanli5201/DeepPCB.git datasets/DeepPCB
.\.venv\Scripts\python.exe scripts/prepare_deeppcb.py --source datasets/DeepPCB --output datasets/pcb_yolo
```
If Git is unavailable, use the repository's Download ZIP option and extract it. The converter expects PCBData/trainval.txt and PCBData/test.txt. It uses the official test list unchanged, chooses train/validation from trainval (holding out board groups when possible), validates annotations, converts bounding boxes to normalized YOLO coordinates and writes data.yaml plus conversion_report.json. It does not download the dataset itself. DeepPCB's test list can share board families with training; for industrial deployment hold out entirely independent boards/lots.

```powershell
.\.venv\Scripts\python.exe scripts/train.py --data datasets/pcb_yolo/data.yaml --epochs 50 --imgsz 640 --batch 8 --device cpu
.\.venv\Scripts\python.exe scripts/evaluate.py --data datasets/pcb_yolo/data.yaml --weights models/best.pt --split test --output models/best.metrics.json
```

The first training run may download generic YOLOv8n starting weights for transfer learning. Use --base yolov8n.yaml to train from scratch without downloading a checkpoint. CPU training can take hours for 50 epochs; on Colab / suitable NVIDIA GPU set --device 0. Reduce batch size if memory errors occur. Copy the resulting best.pt and metrics file to models/ if training elsewhere. Restart the app to activate it.

### B. Assembled component defects: custom Roboflow dataset

Collect controlled top-view PCB photographs and include defect-free boards as negative samples. Annotate missing component, wrong orientation, shifted component, solder bridge and other verified visible defect classes. Split by physical board / manufacturing lot so near-duplicate frames never leak into validation or test. Export **YOLO object detection** format in Roboflow; place the export in datasets/assembled_pcb. Check data.yaml paths and class names before running:
```powershell
.\.venv\Scripts\python.exe scripts/train.py --data datasets/assembled_pcb/data.yaml --epochs 50 --device cpu
.\.venv\Scripts\python.exe scripts/evaluate.py --data datasets/assembled_pcb/data.yaml --weights models/best.pt --output models/best.metrics.json
```
Use an appropriate data license and obtain permission to capture real company boards. Do not claim that using the dataset alone proves industrial feasibility. Roboflow is an optional annotation/export tool, not a required runtime cloud API; it is not called automatically.

### C. Reproduce bundled synthetic training

```powershell
.\.venv\Scripts\python.exe scripts/make_training_demo.py --output datasets/synthetic --count 100
.\.venv\Scripts\python.exe scripts/train.py --data datasets/synthetic/data.yaml --base yolov8n.yaml --epochs 12 --imgsz 256 --batch 16 --project runs/synthetic_warmup --output models/warmup.pt
.\.venv\Scripts\python.exe scripts/train.py --data datasets/synthetic/data.yaml --base runs/synthetic_warmup/train/weights/last.pt --epochs 65 --imgsz 320 --batch 16 --project runs/synthetic_final --output models/demo.pt
.\.venv\Scripts\python.exe scripts/evaluate.py --data datasets/synthetic/data.yaml --weights models/demo.pt --imgsz 320 --output models/demo.metrics.json
```
The exact generated 140-image dataset is also included in data/synthetic_yolo/ with a portable data.yaml. To re-evaluate the bundled model directly, run:

```powershell
.\.venv\Scripts\python.exe scripts/evaluate.py --data data/synthetic_yolo/data.yaml --weights models/demo.pt --imgsz 320 --output models/demo.metrics.json
.\.venv\Scripts\python.exe scripts/verify_yolo.py
```

The generator uses deterministic seeds with randomized trace positions, defect placement and orientation. The 100 training images, 20 validation images, and 20 held-out test images are generated independently. The distributions are artificial and very similar by construction. Metrics will vary with software version, environment and training hardware. Run in new project/output paths if repeating training. The bundled checkpoint was produced with CPU PyTorch and Ultralytics, and the build's actual metrics are included.

## 5. Architecture

```text
Browser (responsive HTML / CSS / JS)
        | multipart POST /api/inspect
        v
FastAPI validation / image decoding (Pillow)
        |
        +-- Reference: phase correlation -> translation refinement
        |              -> exposure correction -> Gaussian smoothing
        |              -> difference mask -> morphological close
        |              -> component ROIs + connected components
        |
        +-- YOLO: Ultralytics / PyTorch -> confidence filter + NMS
        |
        v
Decision logic (PASS / FAIL / REVIEW)
        |
        +-- Annotated PNG, heatmap, mask
        +-- SQLite metadata + image artifacts
        +-- JSON / CSV report endpoints
```

| Path | Responsibility |
| --- | --- |
| boardguard/app.py | REST service, input validation and export endpoints |
| boardguard/inspection.py | Reference inspection, ROI analysis, decision logic |
| boardguard/imaging.py | Secure decoding, registration, exposure correction and annotation |
| boardguard/model.py | Lazy loading and thread-safe YOLO inference |
| boardguard/storage.py | SQLite persistence and per-inspection PNG evidence |
| boardguard/static/ | Dashboard and region editor |
| scripts/ | Fixture generation, DeepPCB conversion, training, evaluation and benchmark |
| data/demo/ | Synthetic reference/test fixtures, manifest, expected locations and reference benchmark |
| data/synthetic_yolo/ | Exact generated training, validation and test dataset with annotations |
| docs/ | Screenshots, validation evidence and build environment |
| models/ | Synthetic checkpoint, training histories and evaluation; space for custom checkpoint |
| tests/ | Automated unit, converter and API integration tests |

API: http://127.0.0.1:8000/docs (interactive OpenAPI). POST /api/inspect accepts multipart test/reference/manifest or sample, mode, threshold, min_area, align, confidence. GET /api/inspections lists history. GET /api/inspections/{id}/report?format=csv (or json) downloads reports.

Local inspections are persisted in data/runs/ (SQLite file + per-inspection PNG folders). For custom storage set BOARDGUARD_DATA_DIR before starting. To delete all histories, stop the server and delete **data/runs/** only. Keep uploads local; the app runs at 127.0.0.1 by default. It has no authentication, TLS, multi-user authorization or server-grade request throttling: do not expose it to the public internet without implementing them. Never use a client-uploaded or untrusted .pt checkpoint.

## 6. Tests and evaluation

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts/benchmark_reference.py
```

The tests exercise healthy and mixed boards, component ROI checks, translations, lighting change, blur/mismatch handling, dataset annotation conversion, malformed inputs, API, persistence and downloads. The supplied reference benchmark evaluates 6 synthetic fixtures (including a translated board). It treats matching as class-agnostic bounding box localization at two IoU thresholds and reports TP, FP, FN, precision, recall and F1. It is separate from trained model evaluation. Reference benchmark: data/demo/benchmark.json.

YOLO evaluation script reports precision, recall, mAP@0.50, mAP@0.50:0.95 and per-class AP across thresholds using the requested held-out split. Synthetic metrics are documented in models/demo.metrics.json. No real DeepPCB performance claim is made: the actual dataset could not be retrieved in the build environment, so conversion was tested on a local fixture and the real-data training path is provided for your machine.

For manufacturing readiness: test real PCB images captured with calibrated industrial camera and controlled illumination; measure per-class false negatives, false alarms on good boards, repeatability, processing latency, drift and held-out lot performance; lock down camera geometry; use reference-specific threshold calibration; integrate PLC, MES and reject-station handshake only after validation. Add X-ray or electrical testing where visual inspection cannot verify a failure.

## 7. Troubleshooting

- **python not recognized:** install 64-bit Python from https://www.python.org/downloads/ and select Add Python to PATH.
- **Port 8000 in use:** stop the old server, or run `.\.venv\Scripts\python.exe -m uvicorn boardguard.app:app --host 127.0.0.1 --port 8001` and open http://127.0.0.1:8001.
- **ModuleNotFoundError:** install with the same virtual environment interpreter used to run the app.
- **YOLO not configured:** install requirements-ai.txt; verify models/demo.pt or models/best.pt exists and restart. If custom model breaks, rename best.pt and restart to use the bundled synthetic model.
- **Slow CPU inference:** first YOLO inference includes model loading. Use smaller input images, a lightweight checkpoint, or GPU for real deployment.
- **Lots of false differences:** retake images using the same viewpoint and light, ensure the golden image is actually good, increase threshold, tune minimum area. Translation correction does not fix perspective.
- **No detection:** confirm model classes match the actual defect types; inspect image quality and validation errors. Do not lower confidence blindly to make an output appear correct.
- **Windows PowerShell execution policy:** the provided commands call the environment's Python directly; no activation script is needed.

References: original DeepPCB repository, https://github.com/tangsanli5201/DeepPCB; Ultralytics YOLO dataset format, https://docs.ultralytics.com/datasets/detect/; Ultralytics license, https://www.ultralytics.com/license. All demo images and code generated for this project are original synthetic artifacts. Third-party packages and architecture remain subject to their respective terms.
