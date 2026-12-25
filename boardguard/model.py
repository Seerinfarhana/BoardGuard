"""Optional Ultralytics detector; no generic COCO model is treated as PCB-trained."""
from threading import Lock
import importlib.util
import json
from .config import MODEL_PATH, MODEL_IS_DEMO

class Detector:
    def __init__(self):
        self.model = None
        self.lock = Lock()

    def status(self):
        installed = importlib.util.find_spec("ultralytics") is not None
        exists = MODEL_PATH.is_file()
        evaluation=None
        evaluation_path=MODEL_PATH.with_suffix(".metrics.json")
        if exists and evaluation_path.is_file():
            try:
                values=json.loads(evaluation_path.read_text())
                evaluation={k:values[k] for k in ("split","precision","recall","mAP50","mAP50_95") if k in values}
            except (ValueError,OSError,TypeError):
                pass
        return {"evaluation":evaluation,"available": installed and exists, "installed": installed, "checkpoint": MODEL_PATH.name if exists else None,
                "loaded": self.model is not None, "scope": "synthetic_demo" if MODEL_IS_DEMO else "user_checkpoint",
                "image_size": 320 if MODEL_IS_DEMO else 640,
                "message": ("Bundled YOLO trained on synthetic fixtures only. Use training-style demo samples; real uploads are marked REVIEW." if MODEL_IS_DEMO else "Local checkpoint configured; ensure it is PCB-trained.") if installed and exists else "Install AI dependencies to run the bundled synthetic demo or configure a trained PCB checkpoint."}

    def predict(self, board, confidence):
        if not self.status()["available"]:
            raise ValueError(self.status()["message"])
        with self.lock:
            try:
                from ultralytics import YOLO
                if self.model is None:
                    self.model = YOLO(str(MODEL_PATH))
                    if self.model.task != "detect":
                        self.model = None
                        raise ValueError("Checkpoint must be an object detection model.")
                results = self.model.predict(board, conf=confidence, imgsz=320 if MODEL_IS_DEMO else 640, max_det=100, verbose=False)[0]
            except Exception as exc:
                raise ValueError(f"Model inference could not run ({type(exc).__name__}). Check local model and AI installation.") from exc
        h,w = board.shape[:2]
        defects = []
        for box in results.boxes:
            x,y,x2,y2=map(int,box.xyxy[0].tolist())
            x,y=max(0,x),max(0,y); x2,y2=min(w,x2),min(h,y2)
            if x2<=x or y2<=y:
                continue
            score=float(box.conf[0])
            defects.append(dict(label=str(results.names[int(box.cls[0])]).replace("_"," ").title(),
                                bbox=[x,y,x2,y2], area=(x2-x)*(y2-y), score=round(score,3),
                                score_type="Model confidence", source="YOLO", severity="high" if score>=.65 else "medium",
                                detail="Detection predicted by the configured trained model."))
        return defects

detector = Detector()
