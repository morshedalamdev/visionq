"""Spruce R3 Stage 1, local review revision 1. Read only the approved SSD pairs."""
import argparse
import csv
import hashlib
import io
import json
import math
import platform
import re
import tempfile
import zlib
from collections import Counter
from decimal import Decimal
from pathlib import Path

import PIL
from PIL import Image, ImageDraw, ImageFont

import spruce_r3 as r3
from spruce_r3 import BASE, REGISTER, check, load, sha

STAGE = BASE / "spruce-r3-stage1"
PROPOSAL = BASE / "spruce-r3/proposed-retrieval.json"
RECEIPT = BASE / "spruce-r3-ssd-check/receipt.json"
SCOPE = STAGE / "scope.json"
OFFLINE = STAGE / "offline.sha256"
REVISION = "spruce-r3-stage1-local-v1"
PINS = {
    RECEIPT: "93d79fdc17c24094f7402e7c6d16e42b71c4ff0044bc7cb20a184a4e79c5ebc0",
    OFFLINE: "295bf5bd3070300a9398a7e5d304193d1c219d5ac05a0a486ae06975776f96ff",
    PROPOSAL: "93e42299256684fe99afc38abbda0c53653cfa7929a286e31dabbf69adb0336a",
    SCOPE: "392f2df330b8f628bbd57f09d5544a70e481962ba4066d0d9aa067d1ba335894",
    Path("qualification/spruce_r3.py"): "364e5f795038be592998b684020e84f3e895512f0683293ef345b629c2545d94",
    REGISTER: r3.PINS[REGISTER],
}
WIDTH, HEIGHT = 2800, 1024
GREEN, AMBER, CYAN = "#56ff8b", "#ffbf26", "#21dcff"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verify_inputs():
    for path, expected in PINS.items():
        check(sha(path) == expected, f"changed input {path}")
    for line in OFFLINE.read_text().splitlines():
        expected, name = line.split("  ")
        check(sha(STAGE / name) == expected, name)
    receipt, scope, plan = load(RECEIPT), load(SCOPE), load(PROPOSAL)
    check(receipt["stage1_scope_sha256"] == PINS[SCOPE] and
          scope["proposed_retrieval_sha256"] == PINS[PROPOSAL] and
          receipt["publisher_record"] == scope["doi"] == plan["doi"], "source identity")
    primary = [m for m in plan["members"] if m["stage"] == "1_live_edges"]
    stage = scope["stage"]
    check([m["rank"] for m in stage] == list(range(11, 25)), "rank coverage")
    for m, p, entry in zip(stage, primary, receipt["stage1_decoded"], strict=True):
        r = m["evidence"]
        check(all(m[k] == p[k] for k in p) and m["group"] == "live_only" and
              m["status"] == "primary" and r["eligible"], "stage membership")
        check(all(r[k] == m[k] == entry[k] for k in ("board", "rank")) and
              r["boundary"] == entry["boundary"] and r["instances"] == entry["live_instances"],
              "receipt row")
        parent = f'{r["date"]}-{r["board"]}.{r["side"]}'
        capture = parent + "_" + r["crop"]
        check(parent == r["parent_capture"] and parent + ".bmp" in m["faces"] and
              r["csv_row"]["sample_name"] == r["board"] and not r["csv_row"]["invalid"] and
              capture == r["capture_id"] == m["capture_id"] and
              entry["image"] == f'images/{r["archive_split"]}/{capture}.bmp' and
              entry["label"] == f'labels/{r["archive_split"]}/{capture}.txt', "capture identity")
    history = load(REGISTER)
    boards = {m["board"] for m in stage}
    captures = {m["capture_id"] for m in stage}
    check(len(boards) == len(captures) == 14 and boards.isdisjoint(history["spruce"]) and
          captures.isdisjoint(e["capture"] for e in history["spruce"].values()), "historical overlap")
    seen = {e[k] for e in history["spruce"].values() for k in ("original", "rgb")}
    seen.update(h for pair in history["vn_images"] for h in pair)
    return receipt, scope, seen


def read_member(root, relative, member, expected):
    path = root / relative
    check(member["path"] == "defect_detection_dataset/" + relative and
          path.resolve(strict=True) == path and path.is_file() and
          path.stat().st_size == member["uncompressed_bytes"], f"unexpected file {path}")
    data = path.read_bytes()
    check(len(data) == member["uncompressed_bytes"] and digest(data) == expected and
          f"{zlib.crc32(data):08x}" == member["crc32"], f"changed file {path}")
    return data


def annotations(raw, evidence):
    lines = [s for s in raw.decode("utf-8-sig").splitlines() if s.strip()]
    check([r3.polygon(s) for s in lines] == evidence["polygons"], "polygon mismatch")
    result = []
    live = 0
    for index, (line, poly) in enumerate(zip(lines, evidence["polygons"], strict=True), 1):
        coords = [Decimal(v) for v in line.split()[1:]]
        xs = [x * WIDTH for x in coords[::2]]
        ys = [y * HEIGHT for y in coords[1::2]]
        x, y, right, bottom = min(xs), min(ys), max(xs), max(ys)
        check(0 <= x < right <= WIDTH and 0 <= y < bottom <= HEIGHT, "invalid envelope")
        c = poly["class_id"]
        live += int(c == 0)
        result.append(dict(source_instance=index, class_id=c, polygon_xy=poly["polygon_xy"],
                           xywh_px=list(map(float, (x, y, right-x, bottom-y))),
                           live_instance=live if c == 0 else None))
    margin = min(p["margin"] for p in evidence["polygons"] if p["class_id"] == 0)
    check(live == evidence["instances"] and not any(p["class_id"] == 1 for p in result)
          and margin < .025 and ("touch" if margin == 0 else "near") == evidence["boundary"],
          "live target or boundary mismatch")
    return result


def ingest(out, root, m, entry, seen):
    r = m["evidence"]
    bmp = read_member(root, entry["image"], m["image"], entry["image_sha256"])
    raw = read_member(root, entry["label"], m["cached_annotation"], entry["label_sha256"])
    check(entry["label_sha256"] == m["annotation_sha256"] == r["annotation_sha256"] and
          raw == (STAGE / "originals" / r["annotation"]).read_bytes(), "changed annotation")
    with Image.open(io.BytesIO(bmp)) as src:
        check(src.format == "BMP" and src.size == tuple(entry["size"]) == (WIDTH, HEIGHT)
              and src.getexif().get(274, 1) == entry["orientation"] == 1, "BMP geometry")
        rgb = src.convert("RGB")
    pixels = digest(rgb.tobytes())
    check(pixels == entry["pixel_sha256"], "pixel hash")
    check(seen.isdisjoint([entry["image_sha256"], pixels]), "duplicate bytes or pixels")
    seen.update([entry["image_sha256"], pixels])
    objects = annotations(raw, r)
    name = f'{r["rank"]}-{r["capture_id"]}'
    row = {k: r[k] for k in ("rank", "board", "side", "crop", "capture_id", "parent_capture",
                             "archive_split", "boundary", "image_crc32", "annotation_crc32")}
    row.update(source_image=entry["image"], source_annotation=entry["label"],
               image_sha256=entry["image_sha256"], annotation_sha256=entry["label_sha256"],
               pixel_sha256=pixels, width=WIDTH, height=HEIGHT, orientation=1,
               source_class_ids=sorted({a["class_id"] for a in objects}),
               live_instances=r["instances"], annotations=objects,
               original=f"originals/{Path(entry['image']).name}",
               annotation=f"annotations/{Path(entry['label']).name}",
               preview=f"previews/{name}.png", polygons=f"polygon-overlays/{name}.png",
               boxes=f"box-overlays/{name}.png", details=[],
               review_status="pending", reviewer_decision="pending", reviewer_comments="")
    (out / row["original"]).write_bytes(bmp)
    (out / row["annotation"]).write_bytes(raw)
    render(out, row, rgb, name)
    return row


def points(obj):
    # Continuous coordinates can reach W or H. Only the drawing uses pixel indices.
    v = obj["polygon_xy"]
    return [(min(WIDTH-1, int(x*WIDTH)), min(HEIGHT-1, int(y*HEIGHT)))
            for x, y in zip(v[::2], v[1::2])]


def outline(image, obj, box=False):
    pts = points(obj)
    draw = ImageDraw.Draw(image)
    target = obj["class_id"] == 0
    if box:
        xs, ys = zip(*pts)
        draw.rectangle((min(xs), min(ys), max(xs), max(ys)),
                       outline=AMBER if target else CYAN, width=3 if target else 2)
    else:
        draw.line(pts + pts[:1], fill=GREEN if target else CYAN, width=3 if target else 2)


def render(out, row, rgb, name):
    rgb.save(out / row["preview"])
    for field in ("polygons", "boxes"):
        marked = rgb.copy()
        for obj in sorted(row["annotations"], key=lambda a: a["class_id"] == 0):
            outline(marked, obj, box=field == "boxes")
        marked.save(out / row[field])
    for obj in row["annotations"]:
        n = obj["live_instance"]
        if n is None:
            continue
        x, y, w, h = obj["xywh_px"]
        bounds = (max(0, int(x)-160), max(0, int(y)-160),
                  min(WIDTH, math.ceil(x+w)+160), min(HEIGHT, math.ceil(y+h)+160))
        marked = rgb.copy()
        outline(marked, obj, box=True)
        outline(marked, obj)
        original = rgb.crop(bounds)
        pane = original.width + 12
        pair = Image.new("RGB", (pane + original.width, original.height + 48), "#12252e")
        pair.paste(original, (0, 48))
        pair.paste(marked.crop(bounds), (pane, 48))
        draw = ImageDraw.Draw(pair)
        font = ImageFont.load_default(size=19)
        draw.text((12, 12), f'{row["rank"]}   Board {row["board"]}   /   Live {n}   /   Original',
                  font=font, fill="white")
        draw.text((pane+12, 12), "Polygon", font=font, fill=GREEN)
        draw.text((pane+104, 12), "Envelope", font=font, fill=AMBER)
        path = f"details/{name}-live-{n}.png"
        pair.save(out / path)
        row["details"].append(dict(live_instance=n, source_instance=obj["source_instance"],
                                   path=path, crop_ltrb=bounds))


def contacts(out, rows):
    for group, title in [("near", "Near frame"), ("touch", "Frame touching")]:
        sheet = Image.new("RGB", (1460, 2200), "#12252e")
        draw = ImageDraw.Draw(sheet)
        draw.text((24, 17), f"SPRUCE   /   R3     +     01        {title}     /     7 boards",
                  font=ImageFont.load_default(size=26), fill="white")
        draw.text((24, 57), "Original", font=ImageFont.load_default(size=19), fill="white")
        draw.text((736, 57), "Live polygons and envelopes", font=ImageFont.load_default(size=19), fill=GREEN)
        for i, r in enumerate(row for row in rows if row["boundary"] == group):
            top = 96 + 300*i
            draw.text((24, top), f'{r["rank"]}    Board {r["board"]}    /    Side {r["side"]}    /    '
                      f'{r["capture_id"]}    /    Live targets  {r["live_instances"]}',
                      font=ImageFont.load_default(size=18), fill="#c4dce6")
            with Image.open(out / r["preview"]) as image:
                sheet.paste(image.resize((700, 256), Image.Resampling.LANCZOS), (24, top+29))
                for obj in r["annotations"]:
                    if obj["class_id"] == 0:
                        outline(image, obj, box=True)
                        outline(image, obj)
                sheet.paste(image.resize((700, 256), Image.Resampling.LANCZOS), (736, top+29))
            r["contact_sheet"] = f"contact-sheets/{group}.png"
            r["contact_row"] = i+1
        sheet.save(out / f"contact-sheets/{group}.png")


def review_index(out, rows):
    links = " ".join(f'<a href="#r{r["rank"]}">{r["rank"]}</a>' for r in rows)
    html = ["""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' file:; style-src 'unsafe-inline'">
<title>Spruce R3 · Stage 1 review</title>
<style>
body{margin:0 auto;padding:0 3vw 4em;max-width:1500px;font:16px/1.6 system-ui;color:#e4edf2;background:#10232b}
header{padding:2em 0 1em} h1,h2{line-height:1.2;margin:.3em 0}
small{color:#afcbd6;letter-spacing:.06em}a{color:#9aedd7;text-underline-offset:4px;margin-right:.85em}
nav{position:sticky;top:0;background:#10232b;padding:.7em 0;overflow:auto;white-space:nowrap}
section{scroll-margin:4em;border-top:1px solid #42616d;padding:1.5em 0 2em}
img{display:block;width:100%;height:auto;margin:1em 0}
label{cursor:pointer;border-radius:6px;padding:.3em .6em;margin-right:1em}
input:checked+label{background:#9aedd7;color:#10232b}
.view{display:none;margin:0}
.original:checked~.original,.polygon:checked~.polygon,.box:checked~.box{display:block}
details{margin:.8em 0}summary{cursor:pointer;color:#ffd98c}
</style>
<header><small>VISIONQ   /   TIMBER VALIDATION   /   PRIVATE</small>
<h1>Spruce R3 · Stage 1</h1>
14 boards · 18 live targets · All decisions pending
<p>Inspect the full crop first. Switch views in place or open an image at native resolution.
Green shows live polygons, amber shows their envelopes and cyan shows other labels.
Each detail isolates one live instance in publisher order.</p>
<a href="contact-sheets/near.png">Near frame</a><a href="contact-sheets/touch.png">Frame touching</a>
<a href="README.md">Instructions</a><a href="review-sheet.csv">Review sheet</a>
<a href="inventory.json">Inventory</a></header>""", f"<nav>Rank &nbsp; {links}</nav>"]
    for r in rows:
        rank = r["rank"]
        boundary = "Near frame" if r["boundary"] == "near" else "Frame touching"
        html.append(f'<section id="r{rank}"><small>RANK {rank} · {boundary} · Side {r["side"]}</small>'
                    f'<h2>Board {r["board"]}</h2>{r["capture_id"]} · {r["live_instances"]} live'
                    f' · <a href="{r["original"]}">BMP</a><a href="{r["annotation"]}">YOLO</a><p></p>')
        views = [("original", "Original", "preview"), ("polygon", "Polygons", "polygons"),
                 ("box", "Boxes", "boxes")]
        for key, title, field in views:
            checked = "checked" if key == "original" else ""
            html.append(f'<input id="{key}{rank}" type="radio" class="{key}" name="r{rank}" {checked}>'
                        f'<label for="{key}{rank}">{title}</label>')
        for key, title, field in views:
            html.append(f'<a class="view {key}" href="{r[field]}"><img loading="lazy" '
                        f'width="2800" height="1024" src="{r[field]}" alt="{title} {r["board"]}"></a>')
        for detail in r["details"]:
            n, path = detail["live_instance"], detail["path"]
            html.append(f'<details><summary>Live {n} · Original and overlay</summary>'
                        f'<a href="{path}"><img loading="lazy" src="{path}" alt="Live {n}"></a></details>')
        html.append("</section>")
    (out / "index.html").write_text("\n".join(html + ["</html>\n"]))


METHOD = ("YOLO normalized xy pairs multiplied by 2800 and 1024 using decimal arithmetic. "
          "Zero-based pixel xywh is min x, min y, max x minus min x, max y minus min y. "
          "Display only uses floored vertices capped at the last pixel and their extrema.")
GUIDE = """# Spruce R3 · Stage 1 · Local review v1

Open index.html offline. Use the rank links to visit all 14 boards. The contact
sheets are quarter-scale navigation aids. Switch between the unmarked view,
publisher polygons and derived boxes. Open each PNG for full resolution.
Green and amber mark class 0 polygons and boxes respectively. Cyan marks the
other source classes. All 42 source annotations stay in publisher order.

Expand each live detail. The left panel is unmarked. The right panel shows the
same pixels with just that live polygon and its envelope. Both panels are 1:1,
with up to 160 px context clipped to the original frame. The caption and gutter
sit outside the images. crop_ltrb uses exclusive right and bottom limits.
The near/touch flag describes the closest live polygon in the image. Near means
a positive normalized margin below 0.025. A zero margin means contact.

## Independent review

Inspect every full image for missing instances, class and visibility. Check all
18 live targets including both instances on each double. Assess the whole visible
body and defining rim. Keep rim separation inside. Exclude extended cracks,
stains, shadows and surrounding grain. At a frame edge require a clear center
and contour. Never infer hidden boundaries. Withhold severe fragments,
ambiguous attachments, cavities, merged bodies, possible omissions and partial
rim or fissure boxes. Keep each image and its labels together.

Make a private working copy of review-sheet.csv outside this frozen directory.
Import board and capture IDs as text. Record the decision and comments per
image, referencing live instance numbers where needed. Keep the full geometry
in inventory.json keyed by rank and capture. Leave these originals unchanged.
All decisions are pending. Review candidates have no cohort admission or clearance.

## Provenance

PM-supplied extracted Spruce Lamellae Dataset, DOI 10.5281/zenodo.16925468.
Achatz, Julia · Lukas, Speigl · Burgert, Ingo · Rigling, Andreas · Schubert, Mark.
CC BY 4.0 https://creativecommons.org/licenses/by/4.0/
The original ZIP was unavailable for whole-archive MD5 verification.
Source BMP and YOLO bytes are unchanged. PNG previews preserve the decoded RGB
grid. All annotations, envelopes and review views derive from those local pairs.
No HTTP retrieval or new ground truth. See provenance.json for inputs and method.
Check this directory with `shasum -a 256 -c SHA256SUMS`.
"""


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n")


def build(destination):
    check(not destination.exists() and not destination.is_symlink(), "fresh directory required")
    receipt, scope, seen = verify_inputs()
    root = Path(receipt["source"])
    with tempfile.TemporaryDirectory(dir=BASE, prefix=".spruce-stage1-") as temporary:
        out = Path(temporary)
        for folder in ("originals", "annotations", "previews", "polygon-overlays",
                       "box-overlays", "details", "contact-sheets"):
            (out / folder).mkdir()
        rows = [ingest(out, root, m, entry, seen)
                for m, entry in zip(scope["stage"], receipt["stage1_decoded"], strict=True)]
        counts = Counter(a["class_id"] for r in rows for a in r["annotations"])
        check(Counter(r["boundary"] for r in rows) == {"near": 7, "touch": 7} and
              Counter(len(r["details"]) for r in rows) == {1: 10, 2: 4} and
              counts[0] == 18 and sum(counts.values()) == 42, "review coverage")
        contacts(out, rows)
        review_index(out, rows)
        write_json(out / "inventory.json", dict(revision=REVISION, conversion=METHOD,
                   class_counts=counts, rows=rows))
        fields = ("rank board capture_id side boundary live_instances review_status reviewer_decision "
                  "reviewer_comments source_class_ids width height original annotation preview polygons "
                  "boxes detail_1 detail_2 image_sha256 annotation_sha256 pixel_sha256").split()
        with (out / "review-sheet.csv").open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fields, extrasaction="ignore")
            writer.writeheader()
            for r in rows:
                paths = {f'detail_{d["live_instance"]}': d["path"] for d in r["details"]}
                writer.writerow({**r, **paths})
        write_json(out / "provenance.json", dict(
            revision=REVISION, kind="PM-supplied extracted folder", source_root=str(root),
            extraction="Remove defect_detection_dataset/ from each scoped member path",
            architect_checked_at=receipt["checked_at"], inputs={str(k): v for k, v in PINS.items()},
            implementation_sha256=sha(Path(__file__)), python=platform.python_version(),
            pillow=PIL.__version__, zlib=zlib.ZLIB_RUNTIME_VERSION, conversion=METHOD,
            publisher={k: scope[k] for k in ("doi", "creators", "license", "archive")},
            archive_md5_verified=False, limitation="Original ZIP unavailable. Physical independence unverified.",
            comparison_counts=receipt["excluded_history_counts"], holdouts_clear=False,
            cohort_admission=False, transfer_approved=False, training_approved=False))
        (out / "README.md").write_text(GUIDE)
        files = sorted(p for p in out.rglob("*") if p.is_file())
        manifest = out / "SHA256SUMS"
        manifest.write_text("".join(f"{sha(p)}  {p.relative_to(out)}\n" for p in files))
        fingerprint = sha(manifest)
        out.rename(destination)
    print(destination, len(files), "manifest entries", fingerprint)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", nargs="?", default="spruce-r3-stage1-local")
    folder = parser.parse_args().folder
    check(re.fullmatch(r"spruce-r3-stage1-local(?:-[a-z0-9-]+)?", folder), "invalid output name")
    build(BASE / folder)
