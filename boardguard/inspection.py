"""Golden-board visual comparison and optional YOLO inference."""
from __future__ import annotations
from dataclasses import dataclass
from time import perf_counter
import cv2
import numpy as np
from .imaging import align_board, exposure_correct, gray, annotate


@dataclass(frozen=True)
class Settings:
    threshold: int = 45
    min_area: int = 28
    align: bool = True
    confidence: float = .35

    def __post_init__(self):
        if not 15 <= self.threshold <= 120 or not 8 <= self.min_area <= 5000:
            raise ValueError("Threshold must be 15–120 and region area 8–5000 pixels.")
        if not .1 <= self.confidence <= .95:
            raise ValueError("Model confidence must be 0.10–0.95.")


def validate_manifest(manifest: object, w: int, h: int) -> list[dict]:
    if not isinstance(manifest, list) or len(manifest) > 150:
        raise ValueError("Component manifest must be a JSON array of up to 150 regions.")
    results = []
    for region in manifest:
        if not isinstance(region, dict) or not isinstance(region.get("name"), str) or not region["name"].strip():
            raise ValueError("Each component region needs a name and a normalized bbox.")
        box = region.get("bbox")
        if not isinstance(box, list) or len(box) != 4 or not all(type(n) in (int,float) and np.isfinite(n) and 0 <= n <= 1 for n in box):
            raise ValueError("Each bbox must contain four normalized x1,y1,x2,y2 coordinates (0–1).")
        x,y,x2,y2 = [int(round(n*m)) for n,m in zip(box,(w,h,w,h))]
        if x2-x < 5 or y2-y < 5:
            raise ValueError("Component region is too small or reversed.")
        results.append({"name": region["name"][:60], "bbox": [x,y,x2,y2]})
    return results


def comparison(ref: np.ndarray, test: np.ndarray, settings: Settings, manifest: object = None):
    al = align_board(ref, test, settings.align)
    h,w = ref.shape[:2]
    corrected, offsets = exposure_correct(ref, al.board, al.valid)
    # Gaussian smoothing limits pixel noise while retaining multi-pixel defects.
    a = cv2.GaussianBlur(ref, (3,3), 0)
    b = cv2.GaussianBlur(corrected, (3,3), 0)
    diff = np.max(cv2.absdiff(a,b), axis=2)
    mask = np.where((diff >= settings.threshold) & (al.valid > 0), 255, 0).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3,3), np.uint8))
    mask[al.valid == 0] = 0
    # Ignore a 3-pixel perimeter, where small crop artifacts are common.
    mask[:3] = mask[-3:] = 0
    mask[:,:3] = mask[:,-3:] = 0
    defects, warnings = [], []
    if al.warning:
        warnings.append(al.warning)
    review = bool(al.warning and "uncertain" in al.warning.lower())
    change_percent = float(np.count_nonzero(mask) / max(1,np.count_nonzero(al.valid))*100)
    blur = float(cv2.Laplacian(gray(al.board), cv2.CV_64F).var())
    if blur < 12:
        warnings.append("The test image has very low texture/sharpness. Retake it under controlled lighting.")
        review = True
    if change_percent > 25:
        warnings.append("Large-area mismatch: check board type, lighting, rotation and framing.")
        review = True
    if settings.align and (abs(al.dx)>0 or abs(al.dy)>0):
        review = True
        warnings.append("Registration corrected a translation; cropped edge areas were not inspected. Review before acceptance.")
    raw_mask = mask.copy()
    regions = validate_manifest(manifest, w, h) if manifest is not None else []
    for region in regions:
        x,y,x2,y2 = region["bbox"]
        roi = mask[y:y2,x:x2]
        valid_roi = al.valid[y:y2,x:x2]
        coverage = float(np.count_nonzero(valid_roi)/valid_roi.size)
        if coverage < .95:
            review = True
            warnings.append(f"{region['name']}: incomplete component coverage.")
            continue
        count = int(np.count_nonzero(roi))
        ratio = count/roi.size
        if ratio >= .20 and count >= settings.min_area:
            defects.append(dict(label="Component mismatch", detail=region["name"]+" · possible missing, shifted or incorrect part",
                                bbox=region["bbox"], area=count, score=round(ratio,3), score_type="ROI change fraction",
                                source="Reference", severity="high"))
            roi[:] = 0
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    signed = gray(corrected).astype(np.int16)-gray(ref).astype(np.int16)
    for i in range(1,count):
        x,y,bw,bh,area = (int(v) for v in stats[i])
        if area < settings.min_area:
            continue
        part = labels[y:y+bh,x:x+bw] == i
        delta = signed[y:y+bh,x:x+bw][part]
        mean_delta = float(delta.mean())
        label = "Darker region" if mean_delta < -12 else "Brighter region" if mean_delta > 12 else "Surface change"
        score = float(diff[y:y+bh,x:x+bw][part].mean()/255)
        defects.append(dict(label=label, detail="Visual difference; trace/component defect requires confirmation.",
                            bbox=[x,y,x+bw,y+bh], area=area, score=round(score,3), score_type="Normalized difference",
                            source="Reference", severity="high" if area>=max(100,settings.min_area*3) else "medium"))
    defects.sort(key=lambda d: d["area"], reverse=True)
    if len(defects) > 100:
        warnings.append("More than 100 regions found; likely acquisition or board mismatch. Showing the largest 100.")
        defects=defects[:100]
        review=True
    heat = cv2.applyColorMap(diff, cv2.COLORMAP_TURBO)
    heat = cv2.addWeighted(al.board, .58, heat, .42, 0)
    heat[raw_mask == 0] = (al.board[raw_mask == 0]*.32).astype(np.uint8)
    return al.board, defects, raw_mask, heat, review, warnings, dict(
        changed_percent=round(change_percent,3), sharpness=round(blur,1),
        shift_x=al.dx, shift_y=al.dy, registration_response=round(al.response,3),
        coverage_percent=round(float(np.count_nonzero(al.valid)/al.valid.size*100),2),
        exposure_offset_bgr=offsets, component_regions=len(regions))


def inspect(test: np.ndarray, reference: np.ndarray | None, settings: Settings, mode: str, manifest=None, detector=None):
    start = perf_counter()
    if mode not in {"reference", "yolo", "hybrid"}:
        raise ValueError("Unknown inspection mode.")
    if mode in {"reference","hybrid"} and reference is None:
        raise ValueError("Select a golden/reference image for reference or hybrid inspection.")
    if mode in {"yolo","hybrid"} and detector is None:
        raise ValueError("YOLO unavailable. Configure a trained PCB detection checkpoint first.")
    board = test
    defects = []
    warnings = []
    review = False
    metrics = {}
    images = {}
    if mode in {"reference","hybrid"}:
        board, defects, mask, heat, review, warnings, metrics = comparison(reference, test, settings, manifest)
        images.update(reference=reference, mask=mask, heatmap=heat)
    if mode in {"yolo","hybrid"}:
        detections = detector.predict(board, settings.confidence)
        defects.extend(detections)
        metrics["model_detections"] = len(detections)
        if float(cv2.Laplacian(gray(board),cv2.CV_64F).var()) < 12:
            review = True
            warnings.append("Low image sharpness; model output requires review.")
        if mode == "hybrid":
            warnings.append("Hybrid mode lists both independent detectors; overlapping evidence may refer to the same physical defect.")
    status = "REVIEW" if review else ("FAIL" if defects else "PASS")
    for index,d in enumerate(defects,1):
        d["id"] = index
    images.update(test=board, original=test, annotated=annotate(board,defects))
    metrics.update(width=board.shape[1], height=board.shape[0],
                   processing_ms=round((perf_counter()-start)*1000,1), detections=len(defects))
    return dict(status=status, mode=mode, defects=defects, warnings=warnings, metrics=metrics,
                settings=dict(threshold=settings.threshold,min_area=settings.min_area,align=settings.align,confidence=settings.confidence)), images
