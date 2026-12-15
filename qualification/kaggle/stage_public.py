"""Stage pinned public weights directly to scratch with a single partial file."""
import os
from pathlib import Path
import subprocess
import sys

from fetch import sha

NANO = ("https://repo.roboflow.com/rfdetr/nano_coco/checkpoint_best_regular.pth",
        "d8d6b9ee57d4d0ed2b1f305163624712a0532cb7bce0c747317984fc5457440d")


def download(path, url, expected):
    if not path.exists():
        pending = path.with_name(path.name + ".part")
        subprocess.run(["curl", "-fsSL", "--retry", "2", "--connect-timeout", "20",
                        "-o", str(pending), url], check=True)
        if sha(pending) != expected:
            raise ValueError(f"Bad downloaded digest: {pending}")
        os.replace(pending, path)
    if sha(path) != expected:
        raise ValueError(f"Bad staged digest: {path}")


if __name__ == "__main__":
    mode, location = sys.argv[1:]
    root = Path(location)
    root.mkdir(parents=True, exist_ok=True)
    if mode == "nano":
        download(root / "native-nano.pth", *NANO)
    else:
        raise ValueError(mode)
