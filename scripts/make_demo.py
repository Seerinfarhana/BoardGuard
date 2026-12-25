"""Generate original deterministic PCB fixtures. No external images required."""
from pathlib import Path
import json
import cv2
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/"data"/"demo"
W,H=1000,650

def rect(img,x,y,w,h,c,th=-1):
    cv2.rectangle(img,(x,y),(x+w-1,y+h-1),c,th,cv2.LINE_AA)

def chip(img,x,y,w,h,name,pins=6):
    for i in range(pins):
        yy=y+10+i*(h-20)//max(1,pins-1)
        rect(img,x-17,yy-4,20,9,(160,180,190))
        rect(img,x+w-3,yy-4,20,9,(160,180,190))
        rect(img,x-18,yy-1,8,3,(90,100,100))
        rect(img,x+w+10,yy-1,8,3,(90,100,100))
    rect(img,x-3,y-3,w+6,h+6,(115,182,165),1)
    rect(img,x,y,w,h,(25,29,29))
    rect(img,x+3,y+3,w-6,h-6,(40,45,44),1)
    cv2.circle(img,(x+12,y+13),4,(125,130,132),-1,cv2.LINE_AA)
    cv2.putText(img,name,(x+15,y+h//2+5),cv2.FONT_HERSHEY_SIMPLEX,.45,(180,183,182),1,cv2.LINE_AA)

def make():
    DEST.mkdir(parents=True, exist_ok=True)
    rng=np.random.default_rng(45)
    img=np.zeros((H,W,3),np.uint8)
    img[:]=(19,25,29)
    rect(img,24,20,952,610,(48,105,43))
    rect(img,30,26,940,598,(61,137,68),2)
    # Routed traces and pads form genuine testable visual evidence.
    copper=(69,175,169)
    for i in range(9):
        y=95+i*19
        points=np.array([[75,y],[240,y],[275,y+18],[380,y+18]],np.int32)
        cv2.polylines(img,[points],False,copper,7,cv2.LINE_AA)
        for x,yy in ((75,y),(380,y+18)):
            cv2.circle(img,(x,yy),8,(93,195,199),-1,cv2.LINE_AA)
            cv2.circle(img,(x,yy),3,(45,65,45),-1)
    for i in range(8):
        y=375+i*20
        cv2.polylines(img,[np.array([[560,y],[685,y],[710,y-24],[905,y-24]],np.int32)],False,copper,7,cv2.LINE_AA)
        cv2.circle(img,(905,y-24),9,(95,200,205),-1,cv2.LINE_AA)
        cv2.circle(img,(905,y-24),3,(35,64,35),-1)
    for i in range(7):
        x=570+i*34
        cv2.line(img,(x,70),(x,194),copper,6,cv2.LINE_AA)
        cv2.circle(img,(x,70),8,(105,203,211),-1,cv2.LINE_AA)
    for x in (62,938):
        for y in (55,595):
            cv2.circle(img,(x,y),16,(110,172,180),-1,cv2.LINE_AA)
            cv2.circle(img,(x,y),10,(19,25,29),-1,cv2.LINE_AA)
    for i in range(13):
        x=87+i*24
        rect(img,x,565,15,25,(108,183,189))
        rect(img,x+2,569,11,17,(53,75,70))
    for i in range(10):
        x=640+i*23
        rect(img,x,565,14,25,(108,183,189))
    # Before placement, board contains exposed pads.
    for x,y,w,h in [(400,95,125,175),(130,330,150,125),(750,225,115,100),(410,395,100,95)]:
        rect(img,x-20,y-8,w+40,h+16,(56,125,60))
        for i in range(6):
            yy=y+10+i*(h-20)//5
            rect(img,x-19,yy-5,19,10,(95,198,206)); rect(img,x+w,yy-5,19,10,(95,198,206))
    bare=img.copy()
    regions=[]
    for x,y,w,h,name in [(400,95,125,175,"U1"),(130,330,150,125,"U2"),(750,225,115,100,"U3"),(410,395,100,95,"U4")]:
        chip(img,x,y,w,h,name)
        cv2.putText(img,name,(x,y-13),cv2.FONT_HERSHEY_SIMPLEX,.5,(185,217,180),1,cv2.LINE_AA)
        regions.append(dict(name=name,bbox=[(x-20)/W,(y-7)/H,(x+w+20)/W,(y+h+7)/H]))
    for x,y in [(310,350),(340,395),(315,450),(600,268),(650,268),(705,268),(850,100),(875,138),(565,565)]:
        rect(img,x-5,y-5,43,23,(195,215,187),1)
        rect(img,x,y,32,12,(56,90,124))
        rect(img,x,y,8,12,(160,180,184)); rect(img,x+24,y,8,12,(160,180,184))
    cv2.putText(img,"BOARDGUARD  /  BG-01",(100,55),cv2.FONT_HERSHEY_SIMPLEX,.72,(186,220,183),2,cv2.LINE_AA)
    cv2.putText(img,"REV A   •   QC TEST FIXTURE".replace("•","-"),(100,614),cv2.FONT_HERSHEY_SIMPLEX,.53,(160,205,168),1,cv2.LINE_AA)
    for i in range(130):
        x=int(rng.integers(45,955)); y=int(rng.integers(45,605))
        if np.max(np.abs(img[y,x].astype(int)-[48,105,43]))<6:
            cv2.circle(img,(x,y),2,(75,140,80),-1)
    ref=img
    fixtures={}
    def missing(im):
        x,y,x2,y2=130-20,330-7,130+150+20,330+125+7
        im[y:y2,x:x2]=bare[y:y2,x:x2]
        return [x,y,x2,y2]
    def bridge(im):
        rect(im,155,95,12,20,(170,185,185))
        return [153,92,170,118]
    def opened(im):
        rect(im,775,406,16,16,(48,105,43))
        # trace at y=411 for i=3; gap spans width
        return [773,404,793,424]
    fixtures["healthy"]=(ref.copy(),[])
    im=ref.copy(); fixtures["missing"]=(im,[missing(im)])
    im=ref.copy(); fixtures["bridge"]=(im,[bridge(im)])
    im=ref.copy(); fixtures["open"]=(im,[opened(im)])
    im=ref.copy(); fixtures["mixed"]=(im,[missing(im),bridge(im),opened(im)])
    matrix=np.float32([[1,0,7],[0,1,-5]])
    fixtures["shifted"]=(cv2.warpAffine(ref,matrix,(W,H),borderMode=cv2.BORDER_REFLECT),[])
    cv2.imwrite(str(DEST/"reference.png"),ref)
    for key,(frame,_) in fixtures.items():
        cv2.imwrite(str(DEST/f"{key}.png"),frame)
    (DEST/"components.json").write_text(json.dumps(regions,indent=2))
    (DEST/"truth.json").write_text(json.dumps({k:v[1] for k,v in fixtures.items()},indent=2))

if __name__=="__main__":
    make()
