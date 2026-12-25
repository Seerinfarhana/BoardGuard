"""Optional end-to-end smoke test of actual bundled YOLO model, no mock."""
from pathlib import Path
import os
import tempfile
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

def main():
    root=Path(__file__).resolve().parents[1]
    os.environ["BOARDGUARD_MODEL"]=str(root/"models"/"demo.pt")
    with tempfile.TemporaryDirectory() as data:
        os.environ["BOARDGUARD_DATA_DIR"]=data
        from boardguard.app import app
        from fastapi.testclient import TestClient
        client=TestClient(app)
        assert client.get("/api/status").json()["model"]["available"], "Install AI requirements first."
        actual={}
        for sample in ("yolo_clean","yolo_open","yolo_bridge","yolo_missing","yolo_mixed"):
            response=client.post("/api/inspect",data={"sample":sample,"mode":"yolo"})
            response.raise_for_status()
            result=response.json()
            actual[sample]={"status":result["status"],"classes":[x["label"] for x in result["defects"]]}
        assert actual["yolo_clean"]["status"]=="PASS", actual
        expected={"yolo_open":"Open Trace","yolo_bridge":"Copper Bridge","yolo_missing":"Missing Component"}
        for sample,label in expected.items():
            assert label in actual[sample]["classes"], actual
        assert set(expected.values()).issubset(actual["yolo_mixed"]["classes"]), actual
        test=(root/"data/demo/mixed.png").read_bytes()
        response=client.post("/api/inspect",data={"mode":"yolo"},files={"test":("board.png",test,"image/png")})
        response.raise_for_status()
        assert response.json()["status"]=="REVIEW"
        import json
        print(json.dumps(actual,indent=2))
        print("PASS: five bundled YOLO fixtures and synthetic-only out-of-domain review gate.")

if __name__=="__main__":
    main()
