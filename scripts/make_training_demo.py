"""Synthetic-only dataset for checking the training and validation pipeline."""
from pathlib import Path
import argparse
import json
import cv2
import numpy as np


def generate(output: Path, count: int=120, seed: int=2026):
    if output.exists() and any(output.iterdir()):
        raise ValueError("Choose a new or empty output directory.")
    output.mkdir(parents=True,exist_ok=True)
    rng=np.random.default_rng(seed)
    labels=["open_trace","copper_bridge","missing_component"]
    for split, n in (("train",count),("val",max(12,count//5)),("test",max(12,count//5))):
        for kind in ("images","labels"):
            (output/kind/split).mkdir(parents=True,exist_ok=True)
        for i in range(n):
            s=320
            board=np.zeros((s,s,3),np.uint8)
            color=np.array([rng.integers(30,65),rng.integers(78,130),rng.integers(25,60)],np.uint8)
            board[:]=color
            copper=(int(rng.integers(75,105)),int(rng.integers(162,205)),int(rng.integers(170,225)))
            defects=[]
            # Three separate inspection zones with varied coordinates.
            start=int(rng.integers(26,61)); step=int(rng.integers(21,29)); line=int(rng.integers(7,11))
            for j in range(5):
                yy=start+j*step
                cv2.line(board,(15,yy),(304,yy),copper,line,cv2.LINE_AA)
                for x in (17,301):
                    cv2.circle(board,(x,yy),7,copper,-1,cv2.LINE_AA)
            if rng.random()<.55:
                j=int(rng.integers(0,5)); yy=start+j*step; x=int(rng.integers(60,240)); gap=int(rng.integers(18,30))
                cv2.rectangle(board,(x,yy-8),(x+gap,yy+8),tuple(map(int,color)),-1)
                defects.append((0,[x-4,yy-10,x+gap+5,yy+11]))
            if rng.random()<.55:
                j=int(rng.integers(0,4)); yy=start+j*step; x=int(rng.integers(40,265)); wid=int(rng.integers(12,20))
                # Avoid overlapping the opening.
                if all(abs(x-d[1][0])>45 for d in defects):
                    cv2.rectangle(board,(x,yy),(x+wid,yy+step),copper,-1)
                    defects.append((1,[x-4,yy-5,x+wid+5,yy+step+6]))
            x=int(rng.integers(50,210)); y=int(rng.integers(208,235)); w=int(rng.integers(44,68)); h=int(rng.integers(43,55))
            for xx in [x-12,x+w]:
                for j in range(5):
                    yy=y+5+j*(h-10)//4
                    cv2.rectangle(board,(xx,yy),(xx+11,yy+6),copper,-1)
            cv2.rectangle(board,(x-2,y-2),(x+w+2,y+h+2),(170,195,165),1)
            if rng.random()<.50:
                defects.append((2,[x-13,y-3,x+w+13,y+h+3]))
            else:
                cv2.rectangle(board,(x,y),(x+w,y+h),(25,30,30),-1)
                cv2.circle(board,(x+7,y+8),3,(200,200,200),-1)
            # Normal passive components + acquisition noise, randomized orientation.
            for _ in range(3):
                px=int(rng.integers(12,285));py=int(rng.integers(170,185))
                cv2.rectangle(board,(px,py),(px+15,py+8),(60,90,130),-1)
            board=np.clip(board.astype(np.float32)+rng.normal(0,1.7,board.shape),0,255).astype(np.uint8)
            turns=int(rng.integers(0,4))
            for _ in range(turns):
                board=cv2.rotate(board,cv2.ROTATE_90_CLOCKWISE)
                defects=[(c,[s-y2,x1,s-y1,x2]) for c,(x1,y1,x2,y2) in defects]
            name=f"{split}_{i:04d}"
            cv2.imwrite(str(output/"images"/split/(name+".png")),board)
            (output/"labels"/split/(name+".txt")).write_text("".join(
                f"{c} {(x1+x2)/(2*s):.6f} {(y1+y2)/(2*s):.6f} {(x2-x1)/s:.6f} {(y2-y1)/s:.6f}\n"
                for c,(x1,y1,x2,y2) in defects))
    (output/"data.yaml").write_text("path: "+json.dumps(str(output.resolve()))+"\ntrain: images/train\nval: images/val\ntest: images/test\nnames:\n"+"".join(f"  {i}: {n}\n" for i,n in enumerate(labels)))
    print(output/"data.yaml")

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--output",type=Path,required=True);ap.add_argument("--count",type=int,default=120);args=ap.parse_args();generate(args.output,args.count)
