"""Record the final local screen and exact proposed source membership."""
import hashlib
import json
from itertools import product
from pathlib import Path
import sys

from PIL import Image, ImageOps

EXPECTED = "505ece2df02971b0a3805aec8fdae5420c1040c4eef1557a019446b7a65db5ad"
UNCERTAIN = {
    96: "Elongated fissure. Dead-knot boundary uncertain.",
    107: "Second dark lobe may be a shadow or separate unboxed instance.",
    128: "Fissure runs along the piece edge. Class and extent uncertain.",
    130: "Elongated fissure without a clear knot boundary.",
    134: "Joined lobes. Single-instance boundary requires adjudication.",
}


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def signatures(image):
    image = ImageOps.grayscale(image)
    result = []
    for rotated in (image, image.transpose(Image.Transpose.ROTATE_90),
                    image.transpose(Image.Transpose.ROTATE_180), image.transpose(Image.Transpose.ROTATE_270)):
        for transformed in (rotated, ImageOps.mirror(rotated)):
            values = list(transformed.resize((9, 8), Image.Resampling.LANCZOS).getdata())
            result.append(sum((values[y * 9 + x] > values[y * 9 + x + 1]) << (y * 8 + x)
                              for y in range(8) for x in range(8)))
    return result


def review(root, source, output):
    if sha(source) != EXPECTED:
        raise ValueError("Unexpected shortlist")
    rows = json.loads(source.read_text())
    groups = {"train": [], "validation": []}
    for row in rows:
        path = root / row["path"]
        if sha(path) != row["sha256"]:
            raise ValueError(path)
        with Image.open(path) as image:
            groups[row["split"]].append((row["index"], signatures(image)))
        if row["boxes"] and sha(path.with_suffix(".txt")) != row["label_sha256"]:
            raise ValueError("Changed source label")
        row["image_bytes"] = path.stat().st_size
        row["label_disposition"] = UNCERTAIN.get(row["index"],
            "Visually consistent with source class and box on local review"
            if row["boxes"] else "No visible knot on reviewed face")
        row["approved_for_transfer"] = False
    pairs = []
    for (ti, t), (vi, v) in product(groups["train"], groups["validation"]):
        distance = min((t[0] ^ candidate).bit_count() for candidate in v)
        pairs.append(dict(train=ti, validation=vi, distance=distance))
    pairs.sort(key=lambda p: p["distance"])
    plan = dict(screen="64-bit dHash, eight rotated or mirrored views, candidate distance <= 8",
                comparisons=len(pairs), near_pairs=[p for p in pairs if p["distance"] <= 8],
                nearest=pairs[:10], physical_groups_verified=0, approved_for_transfer=[],
                proposed_files=rows)
    with output.open("x") as stream:
        json.dump(plan, stream, indent=2)
    print(f"{len(rows)} images, {sum(r['image_bytes'] for r in rows)} bytes. Closest pairs: {pairs[:4]}")


if __name__ == "__main__":
    review(*(Path(value) for value in sys.argv[1:]))
