<div align="center">

# BoardGuard

### Visual quality control for printed circuit boards

**From a PCB image to actionable inspection evidence.**

`Computer Vision` · `Object Detection` · `Electronics Manufacturing` · `Quality Inspection`

[Overview](#the-problem) · [Inspection modes](#three-inspection-modes) · [Architecture](#how-it-works) · [Results](#validation) · [Run locally](#run-locally)

<img src="docs/reference_dashboard.png" alt="BoardGuard inspection dashboard showing a reference-based inspection with three localized visual findings on a synthetic PCB fixture" width="100%">

<sub>Actual application interface · OpenCV reference comparison · Synthetic PCB fixture</sub>

</div>

---

## The problem

Manual PCB inspection can be slow, repetitive and inconsistent, especially when defects are small or boards contain many components. Missing components, damaged copper traces and unexpected conductive material can compromise product quality.

**BoardGuard** is a local-first computer vision prototype that turns an image or a pair of PCB images into localized visual findings, a reviewable inspection decision and downloadable evidence. It explores two complementary approaches to automated optical inspection (AOI): golden-reference comparison and trained object detection.

> **Research status:** Functional student prototype. The bundled YOLO model is trained on synthetic PCB patterns, not manufactured PCB photographs. Production validation, electrical testing and industrial integration remain outside the implemented scope.

## Three inspection modes

<table>
<tr>
<td width="33%" valign="top">

### 01 · Reference

**Golden board vs. test board**

OpenCV aligns the images, compensates for exposure differences, computes a change mask and localizes anomalous regions.

Works without a trained neural network.

</td>
<td width="33%" valign="top">

### 02 · YOLO

**One test image**

YOLOv8 predicts the defect classes learned by the configured model, including confidence scores and bounding boxes.

A trained checkpoint is required.

</td>
<td width="33%" valign="top">

### 03 · Hybrid

**Two complementary signals**

Runs both methods and retains their independent evidence and score meanings.

Overlapping findings may describe the same defect.

</td>
</tr>
</table>

<table>
<tr>
<td width="50%" align="center">
<img src="data/demo/reference.png" alt="Known-good synthetic reference PCB" width="100%">
<br><b>Golden reference</b>
</td>
<td width="50%" align="center">
<img src="data/demo/mixed.png" alt="Synthetic test PCB with changed component and trace regions" width="100%">
<br><b>Test board with mixed anomalies</b>
</td>
</tr>
</table>

### Detection in action

<p align="center">
<img src="docs/yolo_dashboard.png" alt="YOLO identifying open trace, copper bridge and missing component on a held-out synthetic fixture" width="88%">
<br><sub>Actual YOLO inference on a held-out synthetic fixture: three learned classes localized in the same image.</sub>
</p>

## How it works

```mermaid
flowchart TD
    A["PCB image acquisition"] --> B["FastAPI validation and Pillow decoding"]
    B --> C{"Select inspection mode"}
    C -->|Reference or hybrid| D["OpenCV: translation registration"]
    D --> E["Exposure compensation and Gaussian smoothing"]
    E --> F["Difference mask and morphological closing"]
    F --> G["Component ROI checks and connected components"]
    C -->|YOLO or hybrid| H["YOLOv8: PyTorch inference"]
    H --> I["Confidence filtering and NMS"]
    G --> J["Inspection decision and evidence"]
    I --> J
    J --> K["PASS / FAIL / REVIEW"]
    K --> L["Annotated image and evidence views"]
    K --> M["SQLite inspection history"]
    K --> N["PNG / CSV / JSON exports"]
    classDef input fill:#155e75,color:#ffffff,stroke:#67e8f9;
    classDef cv fill:#115e59,color:#ffffff,stroke:#5eead4;
    classDef ai fill:#4338ca,color:#ffffff,stroke:#a5b4fc;
    classDef result fill:#166534,color:#ffffff,stroke:#86efac;
    class A,B,C input;
    class D,E,F,G cv;
    class H,I ai;
    class J,K,L,M,N result;
```

In hybrid mode, YOLO processes the aligned test image when available. The reference pipeline presently compensates for modest translation, not arbitrary rotation or camera perspective.

### Inspection decision

| Status | Meaning |
| --- | --- |
| 🟢 **PASS** | No findings at the configured thresholds, without an active review condition. |
| 🔴 **FAIL** | At least one visual finding, without an active review condition. |
| 🟠 **REVIEW** | Acquisition uncertainty, partial coverage, substantial mismatch or synthetic YOLO operating outside its demo domain. |

A PASS is not proof that the board is electrically functional.

## What makes BoardGuard more than a detector?

- **Interactive component ROI editor** — draw named inspection regions on a golden image; import or export their normalized bounding boxes.
- **Visual evidence** — examine annotated images, original images, aligned test images, difference heatmaps and binary masks when available.
- **Adjustable inspection parameters** — control change threshold, minimum region area, automatic translation alignment and detector confidence.
- **Traceability** — store inspection metadata and image evidence locally using SQLite and per-inspection PNG files.
- **Report generation** — download finding-level CSV, JSON records and the annotated image.
- **Reproducibility** — dataset-generation, DeepPCB conversion, training, evaluation and API verification scripts.

## Validation

<p align="center"><img src="docs/model_evaluation.png" alt="Actual model and dataset view showing synthetic held-out evaluation metrics and training workflow" width="90%"></p>

<table>
<tr>
<td align="center" width="25%"><b>97.57%</b><br>Precision</td>
<td align="center" width="25%"><b>100.00%</b><br>Recall</td>
<td align="center" width="25%"><b>100.00%</b><br>mAP@0.50</td>
<td align="center" width="25%"><b>86.46%</b><br>mAP@0.50:0.95</td>
</tr>
</table>

**Evaluation scope:** 20 held-out synthetic test images containing 29 annotated objects. These metrics describe a small artificial dataset and must **not** be interpreted as accuracy on real PCB photography or a production line.

### Dataset and model

| Training data | Model |
| --- | --- |
| 100 training images | YOLOv8n object detector |
| 20 validation images | Actual learned checkpoint: `models/demo.pt` |
| 20 held-out test images | 12 warm-up epochs + 65 training epochs |
| Three synthetic defect classes | Open trace, copper bridge, missing component |

<table>
<tr>
<td width="50%" align="center">
<img src="docs/yolo_evaluation/training_curves.svg" alt="Recorded YOLO training and validation curves" width="100%">
<br>Training history
</td>
<td width="50%" align="center">
<img src="docs/yolo_evaluation/test_confusion_matrix.svg" alt="Confusion matrix from held-out synthetic YOLO evaluation" width="100%">
<br>Held-out confusion matrix
</td>
</tr>
</table>

**Additional validation:** 17 automated Python tests passed; the reference benchmark correctly matched the expected decisions on six synthetic fixtures; actual YOLO inference was exercised on five held-out demo fixtures. An exploratory user-supplied PCB pair also produced reproducible reference findings, but some visual regions may be false positives and labels can overlap.

See [validation record](docs/VALIDATION.md), [YOLO metrics](models/demo.metrics.json), [reference benchmark](data/demo/benchmark.json) and [test log](docs/automated_test_results.txt).

## Technology stack

| Layer | Technology |
| --- | --- |
| Vision | OpenCV · NumPy · Pillow |
| Deep learning | YOLOv8 · Ultralytics · PyTorch |
| API | Python · FastAPI · Uvicorn |
| Interface | HTML5 · CSS3 · JavaScript |
| Persistence | SQLite · local image artifacts |
| Dataset tooling | YOLO bounding-box format · DeepPCB conversion · optional Roboflow export |

## Run locally

**Prerequisites:** 64-bit Python 3.11 or 3.12, Git if cloning, and a modern browser. Reference mode does not require a GPU or an API key.

### Windows

Open PowerShell in the repository folder:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

Open **[http://127.0.0.1:8000](http://127.0.0.1:8000)**.

Alternatively, run `setup_windows.bat` once and then `start_windows.bat`.

<details>
<summary><b>Enable YOLO inference (optional)</b></summary>

Stop the server, install the CPU AI dependencies, then restart:

```powershell
.\.venv\Scripts\python.exe -m pip install torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements-ai.txt
.\.venv\Scripts\python.exe run.py
```

Choose **YOLO object detection → Multiple trained classes → Run inspection**. The bundled checkpoint is trained on synthetic patterns only. For platform-specific or GPU installation, consult [PyTorch installation](https://pytorch.org/get-started/locally/).

</details>

<details>
<summary><b>macOS / Linux</b></summary>

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py
```

</details>

### Try these inspections

| Input | Mode | Expected demo behavior |
| --- | --- | --- |
| Known-good board | Reference | PASS |
| Missing IC | Reference | FAIL; component mismatch |
| Shifted board | Reference | REVIEW |
| Mixed defects | Reference | FAIL; three localized changes |
| Multiple trained classes | YOLO | FAIL; open trace, copper bridge, missing component |
| Actual PCB pair | Reference | Comparison findings; inspect and verify manually |

For real images, capture the same board design using consistent framing, focus, lighting and orientation. Reference scores measure change, not calibrated model confidence.

### Verify the implementation

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts/benchmark_reference.py
```

With AI dependencies installed, run `scripts/verify_yolo.py` using the virtual environment's Python to verify the bundled model.

## Repository structure

```text
BoardGuard/
├── boardguard/
│   ├── app.py              # FastAPI endpoints and validation
│   ├── imaging.py          # Decoding, registration and annotation
│   ├── inspection.py       # OpenCV detection and decision logic
│   ├── model.py            # YOLO inference
│   ├── storage.py          # SQLite persistence and image artifacts
│   ├── config.py
│   └── static/             # Responsive web dashboard
├── scripts/                # Dataset generation, conversion and training
├── models/                 # Synthetic checkpoint and validation metrics
├── data/
│   ├── demo/               # Built-in inspection examples
│   └── synthetic_yolo/     # Reproducible generated dataset + annotations
├── tests/                  # Unit and API integration tests
├── docs/                   # Dashboard screenshots and validation evidence
├── run.py
├── requirements.txt
└── requirements-ai.txt
```

Interactive API documentation: `http://127.0.0.1:8000/docs` while the local server is running. Inspections persist in `data/runs/`, which is excluded from Git.

## Development roadmap

- [x] Local PCB inspection dashboard and two-image acquisition
- [x] OpenCV reference comparison and component-region inspection
- [x] Synthetic YOLO training, inference and evaluation
- [x] SQLite traceability and CSV / JSON / image export
- [ ] Improve reference alignment for real PCB photography
- [ ] Reduce false positives and improve label placement
- [ ] Train and validate on real PCB defect data
- [ ] Validate on independent manufactured board lots under controlled lighting
- [ ] Evaluate camera calibration, production throughput and PLC/MES integration

### Next milestone: real PCB training

[DeepPCB](https://github.com/tangsanli5201/DeepPCB) is a research dataset for bare-board patterns, including open, short, mousebite, spur, spurious copper and pin-hole defects. It does not label missing assembled components. BoardGuard includes a converter and YOLO training scripts; the DeepPCB data was not downloaded or used to train the bundled model. For assembled-board inspection, a separately annotated dataset is needed.

See the [technical guide](TECHNICAL_GUIDE.md) for full data preparation, training, tuning, setup and troubleshooting.

## Acknowledgments and responsible use

Built as a computer vision research and portfolio project exploring visual quality control in electronics manufacturing.

- [OpenCV](https://opencv.org/) · [PyTorch](https://pytorch.org/) · [Ultralytics](https://docs.ultralytics.com/) · [FastAPI](https://fastapi.tiangolo.com/)
- [DeepPCB research dataset](https://github.com/tangsanli5201/DeepPCB)
- The included fixtures and demo training images are generated synthetic patterns.
- Ultralytics YOLO is subject to its [licensing terms](https://www.ultralytics.com/license); review the applicable license before public distribution or commercial use. Keep company-owned PCB images, inspection histories and untrusted model files out of public repositories.

<div align="center">

**BoardGuard · Making visual inspection evidence easier to understand.**

Developed by Seerin Farhana S M

</div>
