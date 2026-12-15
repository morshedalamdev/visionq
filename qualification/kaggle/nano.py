"""Run the approved detector pilot and verify the winning checkpoint loads."""
import csv
import json
import math
import shutil
from pathlib import Path
import subprocess
import sys

from fetch import sha


def main():
    root, manifest, checkpoint, output = map(Path, sys.argv[1:5])
    approved_digest = sys.argv[5]
    scratch = output.parent / "nano-training"
    subprocess.run([sys.executable, str(Path(__file__).resolve().parents[1] / "pilot.py"),
                    str(root), str(manifest), str(checkpoint), str(scratch),
                    "--manifest-sha256", approved_digest], check=True)
    from rfdetr import RFDETRNano

    csv_path = scratch / "metrics.csv"
    with csv_path.open() as stream:
        rows = list(csv.DictReader(stream))
    if not rows or not any(
        key in ("train/loss", "train/loss_epoch") and value
        for row in rows for key, value in row.items()
    ):
        raise RuntimeError("No logged training loss")
    for row in rows:
        if any(value and "loss" in key and not math.isfinite(float(value)) for key, value in row.items()):
            raise RuntimeError("Non-finite logged loss")
    best = scratch / "checkpoint_best_total.pth"
    model = RFDETRNano.from_checkpoint(best, device="cuda")
    expected = ["live_knot", "dead_knot"]
    if model.class_names != expected:
        raise RuntimeError(f"Unexpected class list: {model.class_names}")
    validation = json.loads(manifest.read_text())["valid"]["files"]
    image = root / "valid" / sorted(validation)[0]
    detections = model.predict(str(image), threshold=0.1)
    output.mkdir()
    best.rename(output / best.name)
    shutil.copyfile(csv_path, output / csv_path.name)
    metrics = json.loads((scratch / "pilot.json").read_text())
    metrics.update(reload=True, detections=len(detections), class_names=expected,
                   winner_sha256=sha(output / best.name), metrics_sha256=sha(output / csv_path.name))
    (output / "run.json").write_text(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
