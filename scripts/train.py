"""Train a PCB-specific Ultralytics YOLO detector, not a generic COCO inference model."""
import argparse
import json
import shutil
from pathlib import Path

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data",type=Path,required=True)
    ap.add_argument("--base",default="yolov8n.pt",help="Trusted pretrained weights or model YAML for training from scratch")
    ap.add_argument("--epochs",type=int,default=50)
    ap.add_argument("--imgsz",type=int,default=640)
    ap.add_argument("--batch",type=int,default=8)
    ap.add_argument("--device",default="cpu")
    ap.add_argument("--workers",type=int,default=0,help="0 is safe on Windows")
    ap.add_argument("--project",default="runs/pcb")
    ap.add_argument("--output",type=Path,default=Path("models/best.pt"))
    args=ap.parse_args()
    if not args.data.is_file():
        ap.error("Dataset YAML missing. Convert DeepPCB or export a custom YOLO dataset first.")
    from ultralytics import YOLO
    model=YOLO(args.base)
    if model.task!="detect":
        ap.error("Use an object detection checkpoint or YAML.")
    model.train(data=str(args.data.resolve()),epochs=args.epochs,imgsz=args.imgsz,batch=args.batch,
                device=args.device,workers=args.workers,project=str(Path(args.project).resolve()),name="train",seed=42,
                plots=True,amp=False,patience=15,close_mosaic=5)
    best=Path(model.trainer.best)
    if not best.is_file():
        raise RuntimeError("Training completed without a best checkpoint.")
    args.output.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(best,args.output)
    print(f"Checkpoint: {args.output.resolve()}")
    print(f"Training logs: {model.trainer.save_dir}")
    metadata={"dataset":str(args.data),"base":args.base,"epochs":args.epochs,"imgsz":args.imgsz,"checkpoint":args.output.name}
    args.output.with_suffix(".json").write_text(json.dumps(metadata,indent=2))
if __name__=="__main__":
    main()
