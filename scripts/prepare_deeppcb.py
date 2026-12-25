"""Convert official DeepPCB trainval/test lists into Ultralytics YOLO detection format.

References:
  https://github.com/tangsanli5201/DeepPCB
  https://docs.ultralytics.com/datasets/detect/
Dataset is for research use; no external files are downloaded by this script.
"""
from pathlib import Path
import argparse
import json
import random
import re
import shutil
from collections import Counter
from PIL import Image

CLASSES = ["open","short","mousebite","spur","spurious_copper","pin_hole"]


def find_list_root(source:Path)->Path:
    for candidate in (source,source/"PCBData"):
        if (candidate/"trainval.txt").is_file() and (candidate/"test.txt").is_file():
            return candidate.resolve()
    raise ValueError("Expected PCBData/trainval.txt and PCBData/test.txt in the extracted official dataset.")


def read_list(root:Path,filename:str):
    rows=[]
    for line in (root/filename).read_text().splitlines():
        parts=line.split()
        if not parts:
            continue
        if len(parts)!=2:
            raise ValueError(f"Unexpected row in {filename}: {line}")
        image,annotation=(root/Path(p.replace("\\","/")) for p in parts)
        if not image.stem.endswith("_test"):
            image=image.with_name(image.stem+"_test"+image.suffix)
        annotation=annotation.resolve(); image=image.resolve()
        if not image.is_relative_to(root) or not annotation.is_relative_to(root):
            raise ValueError("Dataset path escapes the source directory.")
        if not image.is_file() or not annotation.is_file():
            raise FileNotFoundError(f"Missing image or annotation: {image} / {annotation}")
        rows.append((image,annotation,image.relative_to(root).parts[0]))
    if not rows:
        raise ValueError(f"{filename} is empty.")
    return rows


def convert_labels(path:Path,w:int,h:int):
    output=[]
    for lineno,line in enumerate(path.read_text().splitlines(),1):
        if not line.strip():
            continue
        parts=re.split(r"[,\s]+",line.strip())
        if len(parts)!=5:
            raise ValueError(f"Invalid box in {path}:{lineno}.")
        x1,y1,x2,y2,cls=map(int,parts)
        if cls==0:
            continue
        if not 1<=cls<=len(CLASSES):
            raise ValueError(f"Invalid class {cls} in {path}:{lineno}.")
        x1=max(0,x1);y1=max(0,y1);x2=min(w,x2);y2=min(h,y2)
        if x2<=x1 or y2<=y1:
            raise ValueError(f"Invalid box dimensions in {path}:{lineno}.")
        output.append(f"{cls-1} {(x1+x2)/(2*w):.8f} {(y1+y2)/(2*h):.8f} {(x2-x1)/w:.8f} {(y2-y1)/h:.8f}")
    return output


def convert(source:Path,output:Path,seed:int=42,val_fraction:float=.2):
    root=find_list_root(source)
    trainval=read_list(root,"trainval.txt");test=read_list(root,"test.txt")
    if len({r[0] for r in trainval+test})!=len(trainval)+len(test):
        raise ValueError("Duplicate image paths across official splits.")
    if len(trainval)<2:
        raise ValueError("At least two trainval samples are needed.")
    rng=random.Random(seed)
    groups=sorted({x[2] for x in trainval});rng.shuffle(groups)
    if len(groups)>1:
        val_groups=set();size=0
        for group in groups[:-1]:
            val_groups.add(group);size+=sum(r[2]==group for r in trainval)
            if size>=len(trainval)*val_fraction:break
        val=[r for r in trainval if r[2] in val_groups];train=[r for r in trainval if r[2] not in val_groups]
        split_method="group-held-out validation; official test list preserved"
    else:
        rng.shuffle(trainval); n=max(1,min(len(trainval)-1,round(len(trainval)*val_fraction)))
        val=trainval[:n];train=trainval[n:]
        split_method="random validation (only one group available); official test list preserved"
    output=output.resolve()
    if output.exists() and any(output.iterdir()):
        raise ValueError("Output must be new or empty to avoid stale files.")
    report={"split_method":split_method,"source":str(root),"splits":{}}
    for split,rows in (("train",train),("val",val),("test",test)):
        idir=output/"images"/split;ldir=output/"labels"/split;idir.mkdir(parents=True);ldir.mkdir(parents=True)
        counts=Counter()
        for i,(img,ann,group) in enumerate(rows):
            with Image.open(img) as image:w,h=image.size
            boxes=convert_labels(ann,w,h)
            name=f"{group}_{img.stem}_{i:05d}"
            shutil.copy2(img,idir/(name+img.suffix))
            (ldir/(name+".txt")).write_text("\n".join(boxes)+("\n" if boxes else ""))
            counts.update(CLASSES[int(b.split()[0])] for b in boxes)
        report["splits"][split]={"images":len(rows),"boxes":dict(counts),"groups":sorted({r[2] for r in rows})}
    (output/"data.yaml").write_text("path: "+json.dumps(str(output))+"\ntrain: images/train\nval: images/val\ntest: images/test\nnames:\n"+"".join(f"  {i}: {name}\n" for i,name in enumerate(CLASSES)))
    (output/"conversion_report.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2));print(f"Dataset YAML: {output/'data.yaml'}")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--seed",type=int,default=42)
    parser.add_argument("--val-fraction",type=float,default=.2)
    a=parser.parse_args()
    if not .05<=a.val_fraction<=.5:parser.error("Validation fraction must be .05–.5")
    convert(a.source,a.output,a.seed,a.val_fraction)
