"""Recreate the public source checks in ignored local storage."""
import json
from pathlib import Path
import subprocess
from fetch import sha

ROOT = Path("artifacts/m1t3")
ROOT.mkdir(parents=True, exist_ok=True)


def get(url, name):
    path = ROOT / name
    if not path.exists():
        part = path.with_name(name + ".download")
        subprocess.run(["curl", "-fsSL", "--retry", "2", "--max-time", "1200", "-o", part, url], check=True)
        part.replace(path)
    return path


if __name__ == "__main__":
    for v in (1, 2):
        index = get("https://data.mendeley.com/public-api/datasets/vnst548g5n/files?folder_id=root&version=" + str(v),
                    f"v{v}.json")
        for item in json.loads(index.read_text()):
            if item["filename"] in ("VNWoodKnot.zip", "metadata.csv", "README.markdown"):
                info = item["content_details"]
                path = get(info["download_url"], item["filename"])
                if sha(path) != info["sha256_hash"]:
                    raise ValueError(path)

    release = get("https://pypi.org/pypi/rfdetr/1.13.0/json", "rfdetr.json")
    wheel = next(x for x in json.loads(release.read_text())["urls"] if x["filename"] == "rfdetr-1.13.0-py3-none-any.whl")
    if sha(get(wheel["url"], wheel["filename"])) != wheel["digests"]["sha256"]:
        raise ValueError("Wheel digest")
