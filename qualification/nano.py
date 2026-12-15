"""Verify the pinned native RF-DETR package and checkpoint without unpickling it."""
import hashlib
import json
from pathlib import Path
import subprocess
from concurrent.futures import ThreadPoolExecutor
from zipfile import ZipFile

from fetch import sha

URL = "https://repo.roboflow.com/rfdetr/nano_coco/checkpoint_best_regular.pth"
EXPECTED = "fb6504cce7fbdc783f7a46991f07639f"
SIZE = 366287238
BLOCK = 8 * 1024**2
DEST = Path("models/m1t3")
PARTS = DEST / "native-parts"


def part(start):
    p = PARTS / str(start)
    end = min(start + BLOCK, SIZE) - 1
    if not p.exists() or p.stat().st_size != end - start + 1:
        subprocess.run(["curl", "-fsSL", "--range", f"{start}-{end}", "--retry", "3",
                        "--max-filesize", str(BLOCK), "--max-time", "400", "-o", p, URL], check=True)
    if p.stat().st_size != end - start + 1:
        raise ValueError(start)
    return p


def main():
    wheel = Path("artifacts/m1t3/rfdetr-1.13.0-py3-none-any.whl")
    if sha(wheel) != "9f9bc8b5ab006591c00021653c744519d1c24819fb96a5971df5bb49a41f14b5":
        raise ValueError("Unexpected package")
    with ZipFile(wheel) as z:
        source = z.read("rfdetr/assets/model_weights.py").decode()
        license_text = z.read("rfdetr-1.13.0.dist-info/licenses/LICENSE").decode()
        if URL not in source or EXPECTED not in source or "Apache License" not in license_text:
            raise ValueError("Package metadata mismatch")
    PARTS.mkdir(parents=True, exist_ok=True)
    target = DEST / "native-nano.pth"
    if not target.exists():
        with ThreadPoolExecutor(8) as pool, target.with_suffix(".part").open("wb") as out:
            for p in pool.map(part, range(0, SIZE, BLOCK)):
                out.write(p.read_bytes())
        target.with_suffix(".part").replace(target)
    with target.open("rb") as f:
        if hashlib.file_digest(f, "md5").hexdigest() != EXPECTED:
            raise ValueError("Native weight mismatch")
    data = dict(source=URL, version="1.13.0", md5=EXPECTED, bytes=target.stat().st_size,
                sha256=sha(target), wheel_sha256=sha(wheel))
    print(data)
    (DEST / "native.json").write_text(json.dumps(data, indent=2))


if __name__ == "__main__":
    main()
