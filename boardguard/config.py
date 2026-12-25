"""Configuration is read once at process startup."""
from pathlib import Path
import os

ROOT = Path(__file__).resolve().parents[1]
STATIC_DIR = ROOT / "boardguard" / "static"
DEMO_DIR = ROOT / "data" / "demo"
RUN_DIR = Path(os.environ.get("BOARDGUARD_DATA_DIR", ROOT / "data" / "runs")).resolve()
BEST_MODEL = ROOT / "models" / "best.pt"
DEMO_MODEL = ROOT / "models" / "demo.pt"
MODEL_PATH = Path(os.environ.get("BOARDGUARD_MODEL", BEST_MODEL if BEST_MODEL.is_file() else DEMO_MODEL)).resolve()
MODEL_IS_DEMO = MODEL_PATH == DEMO_MODEL.resolve()
MAX_UPLOAD = 12 * 1024 * 1024
MAX_PIXELS = 16_000_000
MAX_SIDE = 1600
