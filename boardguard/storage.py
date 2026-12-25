"""SQLite result index and immutable per-inspection image artifacts."""
import json
from contextlib import contextmanager
import sqlite3
from pathlib import Path
from datetime import datetime, timezone
from uuid import uuid4, UUID
from .config import RUN_DIR
from .imaging import png


@contextmanager
def db():
    RUN_DIR.mkdir(parents=True,exist_ok=True)
    con=sqlite3.connect(RUN_DIR/"inspections.sqlite3",timeout=15)
    con.row_factory=sqlite3.Row
    try:
        con.execute("CREATE TABLE IF NOT EXISTS inspections (id TEXT PRIMARY KEY, created_at TEXT NOT NULL, status TEXT NOT NULL, result TEXT NOT NULL)")
        with con:
            yield con
    finally:
        con.close()

def save(result, images, name, source):
    id=uuid4().hex
    folder=RUN_DIR/id
    folder.mkdir(parents=True)
    result.update(id=id, created_at=datetime.now(timezone.utc).isoformat(), board_name=name[:100], source=source,
                  images={k:f"/api/inspections/{id}/images/{k}" for k in images})
    try:
        for key,image in images.items():
            (folder/(key+".png")).write_bytes(png(image))
        with db() as con:
            con.execute("INSERT INTO inspections VALUES (?,?,?,?)",(id,result["created_at"],result["status"],json.dumps(result)))
    except Exception:
        import shutil
        shutil.rmtree(folder,ignore_errors=True)
        raise
    return result

def get(id):
    try:
        if UUID(id).hex != id:
            return None
    except ValueError:
        return None
    with db() as con:
        row=con.execute("SELECT result FROM inspections WHERE id=?",(id,)).fetchone()
    return json.loads(row["result"]) if row else None

def history(limit=50):
    with db() as con:
        rows=con.execute("SELECT result FROM inspections ORDER BY created_at DESC LIMIT ?",(limit,)).fetchall()
        counts={r["status"]:r["n"] for r in con.execute("SELECT status, COUNT(*) AS n FROM inspections GROUP BY status")}
    out=[]
    for row in rows:
        item=json.loads(row["result"])
        out.append({key:item[key] for key in ("id","created_at","status","board_name","source","mode","metrics")})
    return {"items":out,"counts":counts,"total":sum(counts.values())}

def artifact(id,key):
    item=get(id)
    if item and key in item["images"]:
        path=RUN_DIR/id/(key+".png")
        if path.is_file():
            return path
    return None
