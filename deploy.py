"""Password-protected hosted preview of BoardGuard (single trusted workspace).

Use python -m uvicorn deploy:app --host 0.0.0.0 --port $PORT --workers 1.
This is not multi-tenant authentication or production security.
"""
import asyncio
import base64
import os
import secrets
from fastapi import Request
from fastapi.responses import JSONResponse

# Fail closed rather than exposing an unauthenticated inspection workspace.
password = os.environ.get("BOARDGUARD_DEMO_PASSWORD", "")
if len(password) < 16:
    raise RuntimeError("Set BOARDGUARD_DEMO_PASSWORD to a strong password (at least 16 characters).")
username = os.environ.get("BOARDGUARD_DEMO_USERNAME", "boardguard")
if ":" in username or not username:
    raise RuntimeError("BOARDGUARD_DEMO_USERNAME must be nonempty and contain no colon.")

# Use a fresh hosted data folder, separate from existing local data/runs.
os.environ.setdefault("BOARDGUARD_DATA_DIR", "/tmp/boardguard-hosted")
os.environ.setdefault("YOLO_CONFIG_DIR", "/tmp/boardguard-ultralytics")

from boardguard.app import app

expected = b"Basic " + base64.b64encode(f"{username}:{password}".encode("utf-8"))
inspection_lock = asyncio.Lock()
MAX_REQUEST_BYTES = 26 * 1024 * 1024


@app.get("/healthz", include_in_schema=False)
def health():
    return {"status": "ok"}


@app.middleware("http")
async def hosted_preview_guard(request: Request, call_next):
    if request.url.path == "/healthz" and request.method == "GET":
        return await call_next(request)

    supplied = request.headers.get("authorization", "").encode("utf-8")
    # Case-insensitive authentication scheme, case-sensitive credentials.
    parts = supplied.split(b" ", 1)
    if len(parts) == 2 and parts[0].lower() == b"basic":
        supplied = b"Basic " + parts[1]
    if not secrets.compare_digest(supplied, expected):
        return JSONResponse(
            {"detail": "BoardGuard preview requires sign-in."},
            status_code=401,
            headers={"WWW-Authenticate": 'Basic realm="BoardGuard", charset="UTF-8"',
                     "Cache-Control": "no-store"},
        )

    if request.url.path.rstrip("/") == "/api/inspect" and request.method == "POST":
        # Browser-generated multipart requests carry Content-Length.
        try:
            length = int(request.headers.get("content-length", ""))
        except ValueError:
            return JSONResponse({"detail": "A valid Content-Length is required."}, status_code=411)
        if length < 0 or length > MAX_REQUEST_BYTES:
            return JSONResponse({"detail": "Inspection request is too large."}, status_code=413)
        # One costly inspection at a time for the small CPU instance.
        if inspection_lock.locked():
            return JSONResponse({"detail": "An inspection is already running. Try again shortly."}, status_code=429)
        async with inspection_lock:
            response = await call_next(request)
    else:
        response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response
