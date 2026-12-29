"""Build one private VNWoodKnot review batch or bind a neutral export to its sources."""
import argparse
import csv
import hashlib
import io
import json
import math
import re
import tempfile
from collections import Counter
from datetime import datetime
from pathlib import Path
from zipfile import ZipFile

from PIL import Image, ImageDraw, ImageFont

from intake import OUT, check, sha
from timber_expansion import ARCHIVE
from timber_filter import verify
from timber_split import load

READY = OUT / "timber-development-readiness-r1"
QA = READY.with_name(READY.name + "-independent-qa")
QUEUE = READY / "provisional-review-queue.csv"
TEMPLATE = Path(__file__).with_name("timber") / "review.html"
PINS = {
    READY / "SHA256SUMS": "b600354b7f5c4180ad7ee6e0d3d300b531ba91acc8c719382e160772d34f67f1",
    QA / "SHA256SUMS": "9f4ab14a979ace1f75e55370cbf21c97ba81f9047fd7f37118de38b8b4a274db",
    QUEUE: "3920765a4a6e87908cc2975aa76aa79cdfd4efa65b32531bf07445bfcf1d5e11",
    Path("qualification/timber_readiness.py"):
        "8490f73d92d2502e7c1b9d324c29fc930188c6987d1876983d1daa2bc18c345e",
}
LIVE, CONTROL = "Live Knot", "Knot-free Wood"
SIZES = {LIVE: 40, CONTROL: 50}
SCHEMA = "timber-review-v1"
DECISIONS = ("RETAIN", "EXCLUDE", "CORRECTION_REQUIRED", "SPECIALIST_REQUIRED")
BLANK = dict(reviewer="", decision="PENDING", reason="", observations="", reviewed_at=None)
SHEET_SIZE = 15
SIDE = 1500


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write(path, value):
    with path.open("x", encoding="utf-8") as f:
        json.dump(value, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")


def selection(batch):
    """Filter, never re-sort. Only the chosen slice gets image or sidecar reads."""
    for path, expected in PINS.items():
        check(not path.is_symlink() and sha(path) == expected, f"changed input {path}")
        if path.name == "SHA256SUMS":
            verify(path.parent, expected)
    pins = load(READY / "readiness-summary.json")["inputs"]
    for name, expected in pins.items():
        check(sha(Path(name)) == expected, f"changed upstream input {name}")
    rows = [json.loads(line) for line in (READY / "image-readiness.jsonl").read_text().splitlines()]
    provisional = {r["id"]: r for r in rows if r["status"] == "provisional"}
    with QUEUE.open(newline="") as f:
        queue = list(csv.DictReader(f))
    check(len(queue) == len(provisional) == 883 and {int(q["id"]) for q in queue} == provisional.keys(),
          "provisional coverage")
    counts, picks = Counter(), []
    for rank, q in enumerate(queue, 1):
        r = provisional[int(q["id"])]
        category = q["category"]
        counts[category] += 1
        check(int(q["rank"]) == rank and counts[category] == int(q["category_rank"])
              and category in SIZES and q["decision"] == "pending" and not q["comments"]
              and all(q[k] == r[k] for k in ("path", "sha256", "category")), "queue identity")
        if (counts[category]-1)//SIZES[category] + 1 == batch:
            key = "V" + digest((SCHEMA + r["sha256"]).encode())[:7].upper()
            picks.append((key, q, r))
    check(counts == {LIVE: 428, CONTROL: 455} and picks, "invalid batch")
    check(batch != 1 or Counter(q["category"] for _, q, _ in picks) == SIZES, "calibration size")
    for field in ("sha256", "pixels", "path"):
        check(len({r[field] for _, _, r in picks}) == len(picks), "duplicate " + field)
    check(len({key for key, _, _ in picks}) == len(picks), "review ID collision")
    return picks


def identity(key, row):
    return dict(review_id=key, source_id=row["id"], source_path=row["path"],
                source_sha256=row["sha256"], annotation_member=row["annotation_member"],
                annotation_sha256=row["label_sha256"])


def ledger(picks):
    entries = [dict(identity(key, r), **BLANK) for key, _, r in picks]
    fingerprint = digest(json.dumps(entries, sort_keys=True).encode())
    return dict(schema=SCHEMA, batch=fingerprint, records=entries)


def bind(picks, export):
    """Reject a foreign, incomplete or reordered ledger before writing any private result."""
    result = ledger(picks)
    check(set(export) == set(result) and export["schema"] == SCHEMA and
          export["batch"] == result["batch"] and isinstance(export["records"], list), "wrong batch")
    for record, draft in zip(result["records"], export["records"], strict=True):
        check(set(draft) == {"review_id", *BLANK} and draft["review_id"] == record["review_id"],
              "unexpected fields or review ID")
        if draft["decision"] == "PENDING":
            check(all(draft[k] == v for k, v in BLANK.items()), "partial pending decision")
            continue
        check(draft["decision"] in DECISIONS and all(isinstance(draft[k], str) for k in BLANK)
              and draft["reviewer"].strip() and draft["reason"].strip(), "incomplete decision")
        stamp = draft["reviewed_at"]
        check(datetime.fromisoformat(stamp).isoformat(timespec="milliseconds").replace("+00:00", "Z")
              == stamp and stamp.endswith("Z"), "UTC timestamp required")
        record.update(draft)
    return result


def render(folder, archive, key, row):
    """Original bytes stay unchanged. Pixel rounding applies only to the display outline."""
    member = row["archive_member"]
    check(member == "VNWoodKnot/" + row["path"], member)
    raw = archive.read(member)
    check(digest(raw) == row["sha256"], member)
    with Image.open(io.BytesIO(raw)) as im:
        check(im.format == "JPEG" and im.mode == "RGB" and im.size == (SIDE, SIDE)
              == (row["width"], row["height"]) and im.getexif().get(274, 1) == row["orientation"] == 1
              and digest(im.tobytes()) == row["pixels"], member)
        rgb = im.copy()
    ui = folder / "reviewer"
    (ui / "originals" / f"{key}.jpg").write_bytes(raw)
    label = str(Path(member).with_suffix(".txt"))
    if row["category"] == CONTROL:
        check(label not in archive.NameToInfo and not row["boxes"] and row["project_class"] is None
              and row["label_sha256"] is None and row["annotation_member"] is None, "control label")
        return rgb, None
    check(row["category"] == LIVE and row["annotation_member"] == label, label)
    data = archive.read(label)
    check(digest(data) == row["label_sha256"] and len(data.splitlines()) == len(row["boxes"]) == 1, label)
    cls, *coords = data.split()
    cx, cy, w, h = map(float, coords)
    source = [(cx-w/2)*SIDE, (cy-h/2)*SIDE, w*SIDE, h*SIDE]
    box = row["boxes"][0]
    check(int(cls) == box["class_id"] == row["project_class"] == 0 and not box["overshoot_px"]
          and all(abs(a-b) < 1e-8 for a, b in zip(source, box["xywh"], strict=True)), label)
    (folder / "private/annotations" / f"{key}.txt").write_bytes(data)
    x, y, w, h = box["xywh"]
    check(0 <= x < x+w <= SIDE and 0 <= y < y+h <= SIDE, label)
    display = [min(SIDE-1, round(v)) for v in (x, y, x+w, y+h)]
    marked = rgb.copy()
    ImageDraw.Draw(marked).rectangle(display, outline="#00e1ff", width=3)
    marked.save(ui / "overlays" / f"{key}.png", compress_level=1)
    bounds = [max(0, int(x)-160), max(0, int(y)-160),
              min(SIDE, math.ceil(x+w)+160), min(SIDE, math.ceil(y+h)+160)]
    crop = rgb.crop(bounds)
    pair = Image.new("RGB", (2*crop.width+12, crop.height), "#182635")
    pair.paste(crop)
    pair.paste(marked.crop(bounds), (crop.width+12, 0))
    pair.save(ui / "details" / f"{key}.png", compress_level=1)
    return rgb, dict(display_ltrb_inclusive=display, crop_ltrb_exclusive=bounds, gap_px=12)


def prepare(folder, batch, picks):
    for name in ("private/annotations", "reviewer/originals", "reviewer/overlays",
                 "reviewer/details", "reviewer/sheets"):
        (folder / name).mkdir(parents=True)
    mapping = []
    font = ImageFont.load_default(size=17)
    with ZipFile(ARCHIVE) as archive:
        for i, (key, q, row) in enumerate(picks):
            page, tile = divmod(i, SHEET_SIZE)
            if not tile:
                sheet = Image.new("RGB", (5*240, 3*270), "#f1f4f6")
            rgb, geometry = render(folder, archive, key, row)
            x, y = tile % 5 * 240, tile // 5 * 270
            sheet.paste(rgb.resize((224, 224), Image.Resampling.LANCZOS), (x+8, y+8))
            ImageDraw.Draw(sheet).text((x+8, y+239), key, font=font, fill="#182635")
            if tile == SHEET_SIZE-1 or i == len(picks)-1:
                sheet.save(folder / f"reviewer/sheets/{page+1}.png")
            mapping.append(dict(review_id=key, sheet=page+1, tile=tile+1, geometry=geometry,
                                queue=q, readiness=row))
    pending = ledger(picks)
    write(folder / "private/pending-ledger.json", pending)
    write(folder / "private/identity-map.json", dict(
        batch_number=batch, batch=pending["batch"], records=mapping,
        sources={str(p): d for p, d in PINS.items()}, archive_sha256=sha(ARCHIVE),
        template_sha256=sha(TEMPLATE), utility_sha256=sha(Path(__file__)),
        order="Verified queue filtered in place by category rank. No reordering.",
        rendering="Unchanged xywh. Round endpoints to nearest pixel for display only. "
                  "3 px cyan inside. Detail context 160 px per side clipped to frame."))
    model = dict(schema=SCHEMA, batch=pending["batch"], blank=BLANK, decisions=DECISIONS,
                 ids=[k for k, _, _ in picks], boxed=[k for k, q, _ in picks if q["category"] == LIVE],
                 sheetSize=SHEET_SIZE)
    html = TEMPLATE.read_text().replace("__BATCH_DATA__", json.dumps(model, separators=(",", ":")))
    (folder / "reviewer/index.html").write_text(html)
    (folder / "reviewer/GUIDE.md").write_text(GUIDE)


GUIDE = """# Timber review · independent inspection

Open index.html locally with JavaScript enabled. Work in order using only this
reviewer folder and its neutral IDs. Contact sheets, thumbnails and scaled
previews are navigation aids. Never decide from them.

## Before revealing the annotation

1. Open Full-resolution original. Inspect the whole unmarked 1500 × 1500 image
   at 1:1, panning through overlapping native-resolution tiles if needed. Check
   all four edges and corners for cut centers, turning arcs and displaced fibres.
   Look for both live and dead knots everywhere, including possible extra bodies.
2. Start at each center. Trace the face out to the defining outer rim that turns
   back around it. Include separation along that rim. Follow surrounding grain
   beyond it. Leave out halos, distant bent grain, radiating cracks, stains,
   shadows and joints. Never estimate hidden extent.
3. Trace the interface on both sides of darker areas. Do fibres join across the
   color change or does a lip, interruption or gap follow the rim? Continuous
   fibres can suggest staining. Darkness, discoloration, shadow or a crack alone
   cannot establish a dead knot.
4. Check possible sockets for a returning wall enclosing an interior, remnants
   and displaced grain. Compare with lifted chips, torn grain and surface damage
   where angular fibres cast a one-sided shadow and grain continues past a tear.
   A bright lip alone cannot distinguish them.
5. Record what you see in Observations before reveal. For an uncertain boundary,
   name a specific landmark, its location and how it connects to the body.

## Compare and record one primary decision

Reveal the publisher information. Compare the full overlay and paired detail
(original left, overlay right) where supplied. Recheck the same point on the
unmarked original wherever cyan covers a landmark. Check the entire frame for
both classes even when there is no box.

- RETAIN a positive only with clear attachment, class and count and one tight
  box per whole visible body including its defining rim. At an edge require a
  reliable visible center, contour, class and box. Retain a control only when
  both classes are absent with no unresolved knot-like feature anywhere.
- EXCLUDE an unusable view or known severe fragment.
- CORRECTION_REQUIRED needs a demonstrable error. Name the visible tissue that
  crosses the box, clearly unrelated timber inside an overextended box, or
  evidence of a definite class or instance error.
- SPECIALIST_REQUIRED applies to uncertainty about attachment, class, boundary,
  count or negative status. Refer inseparable bodies, possible missing instances,
  obscured interfaces and unresolved pockets or edge features by ID. An uncertain
  pocket prevents retention as a control without proving a missing instance.

Enter your identity and reason. Preserve every additional issue and consequence
in Observations. If a geometry error stands independently, record the correction
first and keep any attachment referral open. If the error depends on resolving
ambiguity, refer first. Withhold the image and all labels together until every
concern is resolved. Never draw replacement boxes, edit labels or drop a box to
make a control. Leave uninspected images PENDING.

Choose Save in session before moving on. The local clock supplies the UTC time.
Revisit by neutral ID to check a saved record.

## Checkpoint and resume

Save in session updates memory only. Export JSON and explicitly confirm after
every 10 completed decisions, before interruptions and at batch completion,
including the final partial group. Keep each batch's downloads separate and
private outside this package.
Choose Confirm JSON and select the downloaded file. The workspace compares every
byte with the current session without importing it. Wait for “Checkpoint confirmed”
before closing or reloading. If canceled, blocked or different, stay on the page,
retry Export JSON and confirm the new file. Repeat after further edits.

Reopen index.html, choose Resume JSON and select your latest confirmed export.
Check the count and a saved ID. Resume opens the first pending item. A complete
export opens at the first item. Never merge sessions by hand. Report missing
assets or import errors by ID. Return the export to the authorized local
custodian for identity binding and QA. Keep all material offline.
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="fresh artifacts/m1t3/timber-annotation-workspace-r1[-suffix]")
    parser.add_argument("--batch", type=int, default=1, help="one approved 40/50 rank window, starting at 1")
    parser.add_argument("--bind", type=Path, help="bind a neutral JSON export instead of rendering")
    args = parser.parse_args()
    out = args.output.absolute()
    root = OUT.absolute()
    check(root == root.resolve(strict=True) and out.parent == root and
          re.fullmatch(r"timber-annotation-workspace-r1(?:-[a-z0-9_-]+)?", out.name),
          "use a new direct private workspace under artifacts/m1t3")
    check(not out.exists() and not out.is_symlink(), "destination already exists")
    picks = selection(args.batch)
    with tempfile.TemporaryDirectory(dir=root, prefix=".review-") as tmp:
        folder = Path(tmp)
        if args.bind:
            write(folder / "decisions.json", bind(picks, load(args.bind)))
        else:
            prepare(folder, args.batch, picks)
        manifest = folder / "SHA256SUMS"
        manifest.write_text("".join(f"{sha(p)}  {p.relative_to(folder)}\n"
                                    for p in sorted(folder.rglob("*")) if p.is_file()))
        check(not out.exists() and not out.is_symlink(), "destination already exists")
        folder.rename(out)
    print(len(picks), "records", sha(out / "SHA256SUMS"), out)


if __name__ == "__main__":
    main()
