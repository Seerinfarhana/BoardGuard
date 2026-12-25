"""Evaluate a trained model with held-out data and export actual metrics."""
import argparse
import json
from pathlib import Path

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data",type=Path,required=True)
    ap.add_argument("--weights",type=Path,required=True)
    ap.add_argument("--split",choices=["val","test"],default="test")
    ap.add_argument("--device",default="cpu")
    ap.add_argument("--imgsz",type=int,default=640)
    ap.add_argument("--batch",type=int,default=8)
    ap.add_argument("--output",type=Path,default=Path("runs/evaluation.json"))
    args=ap.parse_args()
    if not args.data.is_file() or not args.weights.is_file():
        ap.error("Dataset YAML or checkpoint does not exist.")
    from ultralytics import YOLO
    model=YOLO(str(args.weights))
    m=model.val(data=str(args.data.resolve()),split=args.split,imgsz=args.imgsz,batch=args.batch,device=args.device,
                workers=0,plots=True,project=str(Path("runs/pcb").resolve()),name="evaluation")
    out={"dataset":str(args.data),"split":args.split,"checkpoint":args.weights.name,
         "precision":float(m.box.mp),"recall":float(m.box.mr),"mAP50":float(m.box.map50),"mAP50_95":float(m.box.map),
         "classes":[{"id":i,"name":model.names[i],"mAP50_95":float(v)} for i,v in enumerate(m.box.maps)],
         "note":"Metrics describe the supplied dataset split only; not production accuracy."}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
if __name__=="__main__":
    main()
