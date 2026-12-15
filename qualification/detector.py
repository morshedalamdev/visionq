"""Local CPU inference on admitted, oriented images with fine-tuned Nano weights."""
import argparse
import json
import math
from pathlib import Path

from PIL import Image, ImageOps

from fetch import sha


class Detector:
    def __init__(self, checkpoint, expected):
        from importlib.metadata import version
        from rfdetr import RFDETRNano
        if version("rfdetr") != "1.13.0" or sha(checkpoint) != expected:
            raise ValueError("Pinned runtime or checkpoint mismatch")
        if expected in {"d8d6b9ee57d4d0ed2b1f305163624712a0532cb7bce0c747317984fc5457440d",
                        "497b1dbcc8f9d115b806fb82d140d7e22e5b5c3fba45abefef39dd4f99c1f737"}:
            raise ValueError("Timber-tuned checkpoint required")
        self.model = RFDETRNano(pretrain_weights=str(checkpoint.resolve()), device="cpu", num_classes=2)

    def predict(self, file, row):
        with Image.open(file) as src:
            fmt = src.format
            image = ImageOps.exif_transpose(src).convert("RGB")
        if image.size != (row["width"], row["height"]) or fmt not in ("JPEG", "PNG"):
            raise ValueError("Decoded photo differs from manifest")
        detections = self.model.predict(image, threshold=0.0, shape=(384,384), include_source_image=False)
        boxes = []
        for label, score, rect in zip(detections.class_id, detections.confidence, detections.xyxy, strict=True):
            if int(label) not in (0,1) or not 0 <= score <= 1 or not all(map(math.isfinite,rect)):
                raise ValueError("Unexpected detector output")
            x,y,r,b = map(float,rect)
            boxes.append(dict(class_id=int(label), score=float(score), xywh=[x,y,r-x,b-y]))
        return boxes


def admitted(root, manifest):
    files = []
    root = root.resolve()
    for r in manifest["images"]:
        p = (root / r["path"]).resolve()
        if (not p.is_relative_to(root) or not r["reviewed"] or not r["piece"]
                or not r["accepted"] or sha(p) != r["sha256"]):
            raise ValueError("Unapproved or mismatched input")
        files.append(p)
    return files


def main():
    parser = argparse.ArgumentParser()
    for arg in ("root","manifest","checkpoint","output"):
        parser.add_argument(arg,type=Path)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text())
    files = admitted(args.root,manifest)
    detector = Detector(args.checkpoint,manifest["checkpoint"])
    for row,file in zip(manifest["images"],files,strict=True):
        try:
            row["predictions"] = detector.predict(file,row)
            row["status"] = "succeeded"
        except Exception as exc:
            row.update(status="failed",failure=str(exc))
    with args.output.open("x") as out:
        json.dump(manifest,out)


if __name__ == "__main__":
    main()
