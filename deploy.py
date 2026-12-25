"""Render entry point for BoardGuard; supports private or anonymous public mode.

Public mode isolates ephemeral inspection histories by an unguessable browser
cookie. It is a portfolio demo, not a production multi-tenant service.
Run with one Uvicorn worker.
"""
import asyncio
import base64
import json
import os
import secrets
import shutil
import tempfile
from collections import OrderedDict

from fastapi import Request
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool

PUBLIC = os.environ.get("BOARDGUARD_PUBLIC_DEMO", "").strip().lower() in {"1", "true", "yes"}
if PUBLIC:
    # Never expose the old password-protected workspace to public visitors.
    os.environ["BOARDGUARD_DATA_DIR"] = tempfile.mkdtemp(prefix="boardguard-public-")
    expected = b""
else:
    password = os.environ.get("BOARDGUARD_DEMO_PASSWORD", "")
    username = os.environ.get("BOARDGUARD_DEMO_USERNAME", "boardguard")
    if len(password) < 16:
        raise RuntimeError("Set BOARDGUARD_DEMO_PASSWORD or explicitly enable BOARDGUARD_PUBLIC_DEMO=1.")
    if not username or ":" in username:
        raise RuntimeError("Invalid BOARDGUARD_DEMO_USERNAME.")
    expected = b"Basic " + base64.b64encode(f"{username}:{password}".encode())
    os.environ.setdefault("BOARDGUARD_DATA_DIR", "/tmp/boardguard-hosted")
os.environ.setdefault("YOLO_CONFIG_DIR", "/tmp/boardguard-ultralytics")

from boardguard.app import app, storage
from boardguard.config import RUN_DIR

inspection_lock = asyncio.Lock()
MAX_REQUEST_BYTES = 26 * 1024 * 1024
MAX_PUBLIC_RESULTS = 40
COOKIE = "boardguard_visitor"
# Only completed inspections receive an owner. No client-supplied identity is trusted.
owners = OrderedDict()


def error(detail, code, headers=None):
    return JSONResponse({"detail": detail}, status_code=code,
                        headers={"Cache-Control": "no-store", **(headers or {})})


def purge_result(inspection_id):
    with storage.db() as con:
        con.execute("DELETE FROM inspections WHERE id=?", (inspection_id,))
    shutil.rmtree(RUN_DIR / inspection_id, ignore_errors=True)


@app.get("/healthz", include_in_schema=False)
def health():
    return {"status": "ok"}


@app.middleware("http")
async def hosted_preview_guard(request: Request, call_next):
    path = request.url.path.rstrip("/")
    if path == "/healthz" and request.method == "GET":
        return await call_next(request)

    if not PUBLIC:
        supplied = request.headers.get("authorization", "").encode()
        parts = supplied.split(b" ", 1)
        if len(parts) == 2 and parts[0].lower() == b"basic":
            supplied = b"Basic " + parts[1]
        if not secrets.compare_digest(supplied, expected):
            return error("BoardGuard preview requires sign-in.", 401,
                         {"WWW-Authenticate": 'Basic realm="BoardGuard", charset="UTF-8"'})

    token = request.cookies.get(COOKIE, "") if PUBLIC else ""
    # The current process is the source of truth, not arbitrary cookie values.
    valid_visitor = bool(token) and token in owners.values()
    if PUBLIC and path == "/api/inspections" and request.method == "GET":
        try:
            limit = int(request.query_params.get("limit", "50"))
            if not 1 <= limit <= 200:
                raise ValueError
        except ValueError:
            return error("History limit must be between 1 and 200.", 422)
        history = await run_in_threadpool(storage.history, MAX_PUBLIC_RESULTS)
        items = [item for item in history["items"]
                 if valid_visitor and owners.get(item["id"]) == token]
        counts = {}
        for item in items:
            counts[item["status"]] = counts.get(item["status"], 0) + 1
        return JSONResponse({"items": items[:limit], "counts": counts, "total": len(items)},
                            headers={"Cache-Control": "no-store"})
    if PUBLIC and path.startswith("/api/inspections/"):
        inspection_id = path.split("/")[3]
        if not valid_visitor or owners.get(inspection_id) != token:
            return error("Inspection not found.", 404)

    if path == "/api/inspect" and request.method == "POST":
        # Limit normal browser uploads and serialize costly CPU inspections.
        try:
            length = int(request.headers.get("content-length", ""))
        except ValueError:
            return error("A valid Content-Length is required.", 411)
        if not 0 <= length <= MAX_REQUEST_BYTES:
            return error("Inspection request is too large.", 413)
        if inspection_lock.locked():
            return error("An inspection is already running. Try again shortly.", 429)
        async with inspection_lock:
            response = await call_next(request)
            if PUBLIC and response.status_code == 200:
                body = b"".join([chunk async for chunk in response.body_iterator])
                result = json.loads(body)
                if not valid_visitor:
                    token = secrets.token_urlsafe(32)
                owners[result["id"]] = token
                # Bound the storage footprint on a small demo instance.
                while len(owners) > MAX_PUBLIC_RESULTS:
                    old_id, _ = owners.popitem(last=False)
                    await run_in_threadpool(purge_result, old_id)
                response = Response(body, status_code=200, headers=dict(response.headers))
                response.set_cookie(COOKIE, token, httponly=True, secure=True,
                                    samesite="strict", path="/", max_age=86400)
    else:
        response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response
