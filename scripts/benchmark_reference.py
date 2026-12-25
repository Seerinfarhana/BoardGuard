"""Evaluate synthetic fixtures with class-agnostic bounding box IoU; not real-world accuracy."""
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cv2
from boardguard.config import DEMO_DIR
from boardguard.inspection import Settings,inspect

def iou(a,b):
    x1,y1=max(a[0],b[0]),max(a[1],b[1]);x2,y2=min(a[2],b[2]),min(a[3],b[3])
    inter=max(0,x2-x1)*max(0,y2-y1)
    return inter/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-inter)

def main():
    truth=json.loads((DEMO_DIR/"truth.json").read_text())
    manifest=json.loads((DEMO_DIR/"components.json").read_text())
    ref=cv2.imread(str(DEMO_DIR/"reference.png"))
    records=[]
    for key,boxes in truth.items():
        result,_=inspect(cv2.imread(str(DEMO_DIR/f"{key}.png")),ref,Settings(),"reference",manifest)
        records.append({"sample":key,"expected_status":"REVIEW" if key=="shifted" else "FAIL" if boxes else "PASS",
                        "status":result["status"],"predictions":[d["bbox"] for d in result["defects"]],
                        "truth":boxes,"processing_ms":result["metrics"]["processing_ms"]})
    metrics={}
    for cutoff in (.33,.5):
        tp=fp=fn=0
        for row in records:
            preds=row["predictions"]; targets=row["truth"]
            pairs=sorted([(iou(p,t),i,j) for i,p in enumerate(preds) for j,t in enumerate(targets)],reverse=True)
            pp=set();tt=set()
            for overlap,i,j in pairs:
                if overlap>=cutoff and i not in pp and j not in tt:pp.add(i);tt.add(j)
            tp+=len(pp);fp+=len(preds)-len(pp);fn+=len(targets)-len(tt)
        p=tp/max(1,tp+fp);r=tp/max(1,tp+fn)
        metrics[str(cutoff)]={"tp":tp,"fp":fp,"fn":fn,"precision":p,"recall":r,"f1":2*p*r/max(1e-10,p+r)}
    output={"scope":"Six deterministic synthetic test fixtures; not production or model validation.",
            "board_status_matches":sum(r["status"]==r["expected_status"] for r in records),"boards":len(records),
            "class_agnostic_localization":metrics,"samples":records}
    print(json.dumps(output,indent=2))
if __name__=="__main__": main()
