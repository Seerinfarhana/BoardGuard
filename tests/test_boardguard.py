"""Run with python -m unittest discover -s tests -v."""
import os
import tempfile
import unittest
from pathlib import Path
import json
import csv
import io
import cv2
import numpy as np
from fastapi.testclient import TestClient

TEST_DATA=tempfile.TemporaryDirectory()
os.environ["BOARDGUARD_DATA_DIR"]=TEST_DATA.name
os.environ["BOARDGUARD_MODEL"]=str(Path(TEST_DATA.name)/"no-model.pt")
from boardguard.app import app
from boardguard.config import DEMO_DIR
from boardguard.inspection import inspect, Settings
from boardguard.imaging import decode_image
from scripts.prepare_deeppcb import convert_labels,convert

REF=cv2.imread(str(DEMO_DIR/"reference.png"))
MANIFEST=json.loads((DEMO_DIR/"components.json").read_text())
CLIENT=TestClient(app)

def inspect_sample(name,settings=Settings()):
    image=cv2.imread(str(DEMO_DIR/f"{name}.png"))
    return inspect(image,REF,settings,"reference",MANIFEST)

class InspectionTests(unittest.TestCase):
    def test_healthy(self):
        result,_=inspect_sample("healthy")
        self.assertEqual(result["status"],"PASS")
        self.assertEqual(len(result["defects"]),0)
    def test_all_fault_samples(self):
        for name in ("missing","bridge","open","mixed"):
            with self.subTest(name=name):
                result,images=inspect_sample(name)
                self.assertEqual(result["status"],"FAIL")
                self.assertEqual(len(result["defects"]),3 if name=="mixed" else 1)
                self.assertEqual(images["annotated"].shape,REF.shape)
                self.assertEqual(images["mask"].shape,REF.shape[:2])
    def test_component_roi(self):
        result,_=inspect_sample("missing")
        self.assertEqual(result["defects"][0]["label"],"Component mismatch")
        self.assertIn("U2",result["defects"][0]["detail"])
    def test_shifted_requires_review(self):
        result,_=inspect_sample("shifted")
        self.assertEqual(result["status"],"REVIEW")
        self.assertEqual((result["metrics"]["shift_x"],result["metrics"]["shift_y"]),(7.,-5.))
        self.assertEqual(len(result["defects"]),0)
        self.assertLess(result["metrics"]["coverage_percent"],100)
    def test_global_exposure(self):
        board=np.clip(REF.astype(np.int16)+12,0,255).astype(np.uint8)
        result,_=inspect(board,REF,Settings(),"reference",MANIFEST)
        self.assertEqual(result["status"],"PASS")
    def test_aspect_ratio(self):
        with self.assertRaises(ValueError):inspect(REF[:400],REF,Settings(),"reference")
    def test_blank_review(self):
        result,_=inspect(np.zeros_like(REF),REF,Settings(),"reference")
        self.assertEqual(result["status"],"REVIEW")
    def test_invalid_manifest(self):
        with self.assertRaises(ValueError):inspect(REF,REF,Settings(),"reference",[{"name":"x","bbox":[0,0,2,2]}])
    def test_bad_image(self):
        with self.assertRaises(ValueError):decode_image(b"not an image")
    def test_invalid_settings(self):
        with self.assertRaises(ValueError):Settings(threshold=0)
    def test_yolo_routing(self):
        class FakeDetector:
            def predict(self,board,confidence):
                return [{"label":"Open","bbox":[1,1,30,30],"area":841,"score":.8,"score_type":"Model confidence","source":"YOLO","severity":"high","detail":"Test double"}]
        result,_=inspect(REF,None,Settings(),"yolo",detector=FakeDetector())
        self.assertEqual(result["status"],"FAIL")
        self.assertEqual(result["defects"][0]["source"],"YOLO")

class ApiTests(unittest.TestCase):
    def test_home_and_status(self):
        self.assertEqual(CLIENT.get("/").status_code,200)
        self.assertIn("BoardGuard",CLIENT.get("/").text)
        self.assertTrue(CLIENT.get("/api/status").json()["reference_available"])
        self.assertEqual(sum("reference" in s["modes"] for s in CLIENT.get("/api/samples").json()),6)
    def test_sample_end_to_end(self):
        response=CLIENT.post("/api/inspect",data={"sample":"mixed"})
        self.assertEqual(response.status_code,200,response.text)
        r=response.json()
        self.assertEqual(r["status"],"FAIL")
        self.assertEqual(len(r["defects"]),3)
        self.assertEqual(CLIENT.get(f"/api/inspections/{r['id']}").json()["id"],r["id"])
        for url in r["images"].values():
            img=CLIENT.get(url)
            self.assertEqual(img.status_code,200)
            self.assertTrue(img.content.startswith(b"\x89PNG"))
        self.assertEqual(CLIENT.get(f"/api/inspections/{r['id']}/report?format=json").json()["status"],"FAIL")
        data=CLIENT.get(f"/api/inspections/{r['id']}/report?format=csv").text
        self.assertEqual(len(list(csv.reader(io.StringIO(data)))),4)
        self.assertTrue(any(x["id"]==r["id"] for x in CLIENT.get("/api/inspections").json()["items"]))
    def test_upload_end_to_end(self):
        files={"test":("test.png",(DEMO_DIR/"missing.png").read_bytes(),"image/png"),
               "reference":("ref.png",(DEMO_DIR/"reference.png").read_bytes(),"image/png"),
               "manifest":("regions.json",(DEMO_DIR/"components.json").read_bytes(),"application/json")}
        r=CLIENT.post("/api/inspect",files=files)
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()["source"],"User upload")
        self.assertEqual(r.json()["defects"][0]["label"],"Component mismatch")
    def test_invalid_requests(self):
        for data in ({},{"sample":"../../etc/passwd"},{"sample":"healthy","mode":"yolo"},{"sample":"mixed","threshold":3}):
            self.assertEqual(CLIENT.post("/api/inspect",data=data).status_code,400)
        self.assertEqual(CLIENT.get("/api/inspections/not-found").status_code,404)
        self.assertEqual(CLIENT.post("/api/inspect",files={"test":("bad.png",b"invalid","image/png")}).status_code,400)

class DatasetTests(unittest.TestCase):
    def test_box_conversion(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"label.txt";path.write_text("0,0,20,10,6\n10 10 30 30 1\n")
            lines=convert_labels(path,100,100)
            self.assertEqual(lines[0],"5 0.10000000 0.05000000 0.20000000 0.10000000")
            self.assertTrue(lines[1].startswith("0 "))
    def test_official_split_structure(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"PCBData"; root.mkdir()
            for group in ("g1","g2","g3"):
                g=root/group;g.mkdir()
                cv2.imwrite(str(g/"a_test.jpg"),REF)
                (g/"a.txt").write_text("10 10 30 30 1")
            (root/"trainval.txt").write_text("g1/a.jpg g1/a.txt\ng2/a.jpg g2/a.txt\n")
            (root/"test.txt").write_text("g3/a.jpg g3/a.txt\n")
            output=Path(d)/"out";convert(root,output)
            for split in ("train","val","test"):
                self.assertEqual(len(list((output/"images"/split).glob("*.jpg"))),1)
                self.assertEqual(len(list((output/"labels"/split).glob("*.txt"))),1)

if __name__=="__main__":unittest.main()
