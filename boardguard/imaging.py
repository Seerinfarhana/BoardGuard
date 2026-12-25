"""Validated acquisition, alignment and annotation primitives."""
from __future__ import annotations
import io
from dataclasses import dataclass
import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError
from .config import MAX_PIXELS, MAX_SIDE, MAX_UPLOAD


def decode_image(data: bytes) -> np.ndarray:
    if not data or len(data) > MAX_UPLOAD:
        raise ValueError("Choose a non-empty image under 12 MB.")
    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.format not in {"JPEG", "PNG", "WEBP", "BMP", "TIFF"}:
                raise ValueError("Use a JPEG, PNG, WebP, BMP or TIFF image.")
            w, h = image.size
            if w * h > MAX_PIXELS or min(w, h) < 80:
                raise ValueError("Image must be at least 80 × 80 and at most 16 megapixels.")
            image = ImageOps.exif_transpose(image).convert("RGB")
            image.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
            return cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError("The selected file is not a readable image.") from exc


def gray(bgr: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)


def png(bgr: np.ndarray) -> bytes:
    ok, encoded = cv2.imencode(".png", bgr)
    if not ok:
        raise RuntimeError("Could not encode inspection image.")
    return encoded.tobytes()


@dataclass
class Alignment:
    board: np.ndarray
    valid: np.ndarray
    dx: float
    dy: float
    response: float
    warning: str | None = None


def align_board(ref: np.ndarray, test: np.ndarray, enabled: bool = True) -> Alignment:
    """Estimate translation using phase correlation; don't force bad registration.

    The resulting board and every reported coordinate are in reference space.
    Rotation or perspective changes require a controlled camera fixture.
    """
    h, w = ref.shape[:2]
    th, tw = test.shape[:2]
    if abs((w / h) / (tw / th) - 1) > .015:
        raise ValueError("Reference and test aspect ratios differ. Use the same board framing.")
    resized = (w, h) != (tw, th)
    if resized:
        test = cv2.resize(test, (w, h), interpolation=cv2.INTER_AREA if tw > w else cv2.INTER_LINEAR)
    valid = np.full((h, w), 255, np.uint8)
    note = "Test image resized to reference dimensions." if resized else None
    if not enabled:
        return Alignment(test, valid, 0., 0., 0., note)
    r = gray(ref).astype(np.float32)
    t = gray(test).astype(np.float32)
    win = cv2.createHanningWindow((w, h), cv2.CV_32F)
    (dx, dy), response = cv2.phaseCorrelate(r, t, win)
    if not np.isfinite([dx, dy, response]).all() or response < .12 or abs(dx) > .07*w or abs(dy) > .07*h:
        return Alignment(test, valid, 0., 0., float(response) if np.isfinite(response) else 0.,
                         "Registration uncertain; check board framing and alignment.")
    # Integer translations avoid interpolation-induced false boundaries.
    dx, dy = round(dx), round(dy)
    # Refine the integer shift using a small local search over overlapping pixels.
    def error(sx, sy):
        x0,x1=max(0,-sx),min(w,w-sx)
        y0,y1=max(0,-sy),min(h,h-sy)
        return float(cv2.absdiff(ref[y0:y1,x0:x1], test[y0+sy:y1+sy,x0+sx:x1+sx]).mean())
    dx,dy = min(((sx,sy) for sx in range(dx-2,dx+3) for sy in range(dy-2,dy+3)),
                key=lambda pair:error(*pair))
    if abs(dx) <= 1 and abs(dy) <= 1:
        return Alignment(test, valid, 0., 0., float(response), note)
    matrix = np.float32([[1, 0, -dx], [0, 1, -dy]])
    aligned = cv2.warpAffine(test, matrix, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    valid = cv2.warpAffine(valid, matrix, (w, h), flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT)
    if float(cv2.absdiff(ref, aligned)[valid > 0].mean()) >= float(cv2.absdiff(ref, test)[valid > 0].mean()):
        return Alignment(test, np.full((h,w),255,np.uint8), 0., 0., float(response), note)
    return Alignment(aligned, valid, float(dx), float(dy), float(response), note)


def exposure_correct(ref: np.ndarray, test: np.ndarray, valid: np.ndarray) -> tuple[np.ndarray, list[float]]:
    """Robust per-channel offset compensates modest global exposure changes."""
    difference = test.astype(np.int16) - ref.astype(np.int16)
    offsets = np.clip(np.median(difference[valid > 0], axis=0), -35, 35)
    corrected = np.clip(test.astype(np.float32) - offsets, 0, 255).astype(np.uint8)
    return corrected, [round(float(x), 1) for x in offsets]


def annotate(image: np.ndarray, defects: list[dict]) -> np.ndarray:
    out = image.copy()
    h, w = out.shape[:2]
    scale = max(.4, min(1., w/1100))
    thickness = max(2, round(w/500))
    for index, defect in enumerate(defects, 1):
        x, y, x2, y2 = defect["bbox"]
        color = (55, 80, 245) if defect["severity"] == "high" else (30, 180, 255)
        cv2.rectangle(out, (x,y), (x2-1,y2-1), color, thickness)
        label = f"{index:02d} {defect['label']}"
        (lw, lh), base = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, scale, 1)
        tx = max(0, min(x, w-lw-10))
        ty = max(lh+8, y-5)
        cv2.rectangle(out, (tx, ty-lh-7), (min(w-1, tx+lw+8), min(h-1,ty+3)), color, -1)
        cv2.putText(out, label, (tx+4,ty-3), cv2.FONT_HERSHEY_SIMPLEX, scale, (255,255,255), 1, cv2.LINE_AA)
    return out
