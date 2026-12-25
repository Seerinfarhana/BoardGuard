"""Local-first inspection service with documented REST endpoints."""
import csv
import io
import json
from fastapi import FastAPI, File, Form, UploadFile, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from .config import STATIC_DIR, DEMO_DIR, MAX_UPLOAD
from .imaging import decode_image
from .inspection import inspect, Settings
from .model import detector
from . import storage

app=FastAPI(title="BoardGuard Inspection API",version="1.0.0",description="Reference-based visual inspection and optional trained PCB object detection.")
app.mount("/static",StaticFiles(directory=STATIC_DIR),name="static")
app.mount("/demo",StaticFiles(directory=DEMO_DIR),name="demo")
SAMPLES={
    "healthy":("Known-good board","Clean reference match"),
    "missing":("Missing IC","U2 component removed"),
    "bridge":("Solder bridge candidate","Unexpected conductive material"),
    "open":("Open trace candidate","Interrupted copper path"),
    "mixed":("Mixed defects","Three independent visual faults"),
    "shifted":("Shifted board","Registration challenge"),
}
YOLO_SAMPLES = json.loads((DEMO_DIR/"yolo_samples.json").read_text()) if (DEMO_DIR/"yolo_samples.json").is_file() else {}

@app.get("/",include_in_schema=False)
def home():
    return FileResponse(STATIC_DIR/"index.html")

@app.get("/api/status")
def status():
    import cv2
    return {"version":"1.0.0","opencv":cv2.__version__,"model":detector.status(),"reference_available":True}

@app.get("/api/samples")
def samples():
    return [{"id":k,"name":v[0],"description":v[1],"image":f"/demo/{k}.png","modes":["reference","hybrid"]} for k,v in SAMPLES.items()] + [{"id":k,"name":v["name"],"description":v["description"],"image":f"/demo/{k}.png","modes":["yolo"]} for k,v in YOLO_SAMPLES.items()]

async def read_image(upload):
    data=await upload.read(MAX_UPLOAD+1)
    return await run_in_threadpool(decode_image,data)

@app.post("/api/inspect")
async def run_inspection(test: UploadFile | None=File(None), reference: UploadFile | None=File(None),
                         manifest: UploadFile | None=File(None), sample: str=Form(""),
                         mode:str=Form("reference"), threshold:int=Form(45), min_area:int=Form(28),
                         align:bool=Form(True), confidence:float=Form(.35)):
    try:
        settings=Settings(threshold,min_area,align,confidence)
        if sample:
            if sample in YOLO_SAMPLES:
                if mode != "yolo":
                    raise ValueError("Training-style demo samples require YOLO mode.")
                board=await run_in_threadpool(decode_image,(DEMO_DIR/f"{sample}.png").read_bytes())
                ref=None; regions=None; name=YOLO_SAMPLES[sample]["name"]; source="Held-out synthetic YOLO fixture"
            elif sample in SAMPLES:
                board=await run_in_threadpool(decode_image,(DEMO_DIR/f"{sample}.png").read_bytes())
                ref=await run_in_threadpool(decode_image,(DEMO_DIR/"reference.png").read_bytes())
                regions=json.loads((DEMO_DIR/"components.json").read_text())
                name=SAMPLES[sample][0];source="Synthetic demo"
            else:
                raise ValueError("Unknown demo sample.")
        else:
            if test is None:
                raise ValueError("Select a test image or built-in sample.")
            board=await read_image(test)
            ref=await read_image(reference) if reference else None
            regions=None
            if manifest:
                data=await manifest.read(120001)
                if len(data)>120000:
                    raise ValueError("Manifest is too large.")
                try:
                    regions=json.loads(data)
                except (UnicodeDecodeError,json.JSONDecodeError) as exc:
                    raise ValueError("Component manifest must be valid JSON.") from exc
            name=test.filename or "Uploaded board"
            source="User upload"
        result,images=await run_in_threadpool(inspect,board,ref,settings,mode,regions,
                                               detector if mode in {"yolo","hybrid"} and detector.status()["available"] else None)
        if mode in {"yolo","hybrid"}:
            result["model"] = detector.status()
            if result["model"]["scope"] == "synthetic_demo":
                result["warnings"].append("Synthetic-only model: not validated on manufactured PCBs.")
                if sample not in YOLO_SAMPLES:
                    result["status"]="REVIEW"
                    result["warnings"].append("Input is outside the bundled model's synthetic training domain.")
        return await run_in_threadpool(storage.save,result,images,name,source)
    except ValueError as exc:
        raise HTTPException(400,str(exc)) from exc
    finally:
        for upload in (test,reference,manifest):
            if upload:
                await upload.close()

@app.get("/api/inspections")
def history(limit:int=Query(50,ge=1,le=200)):
    return storage.history(limit)

@app.get("/api/inspections/{id}")
def inspection(id:str):
    item=storage.get(id)
    if not item:
        raise HTTPException(404,"Inspection not found.")
    return item

@app.get("/api/inspections/{id}/images/{key}")
def image(id:str,key:str):
    path=storage.artifact(id,key)
    if path is None:
        raise HTTPException(404,"Image not found.")
    return FileResponse(path,media_type="image/png")

@app.get("/api/inspections/{id}/report")
def report(id:str,format:str=Query("json",pattern="^(json|csv)$")):
    item=inspection(id)
    headers={"Content-Disposition":f'attachment; filename="boardguard-{id[:8]}.{format}"'}
    if format=="json":
        return StreamingResponse(iter([json.dumps(item,indent=2)]),media_type="application/json",headers=headers)
    buffer=io.StringIO()
    writer=csv.writer(buffer)
    def safe(value):
        if isinstance(value,str) and value.startswith(("=","+","-","@","\t","\r")):
            return "'"+value
        return value
    writer.writerow(["inspection_id","board","status","mode","defect_id","label","source","score","score_type","area_px","x1","y1","x2","y2"])
    for defect in item["defects"] or [None]:
        values=[id,item["board_name"],item["status"],item["mode"]]
        if defect:
            values += [defect["id"],defect["label"],defect["source"],defect["score"],defect["score_type"],defect["area"],*defect["bbox"]]
        writer.writerow([safe(v) for v in values])
    return StreamingResponse(iter([buffer.getvalue()]),media_type="text/csv",headers=headers)
