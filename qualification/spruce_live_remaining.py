"""Build the two approved R3 live groups from an extracted folder, offline."""
import argparse
import csv
import io
import json
import platform
import re
import tempfile
import zlib
from collections import Counter
from decimal import Decimal
from pathlib import Path

import PIL
from PIL import Image, ImageDraw, ImageFont

import spruce_stage1_local as first
from spruce_r3 import BASE, LIVE, REGISTER, check, load, polygon, sha, table
from spruce_stage1_local import HEIGHT, PROPOSAL, WIDTH, digest, write_json

NAME = "spruce-r3-live-remaining"
REVISION = NAME + "-v1"
R3 = PROPOSAL.parent
PREVIOUS = BASE / "spruce-r3-stage1-local"
PINS = {
    **first.PINS,
    Path("qualification/spruce_stage1_local.py"): "638f3575ec7a531f4fb569fe043d5fc2c15704558cac502efb8e1824a7527d8c",
    R3 / "SHA256SUMS": "d1edcb2624560951bae61d2a05d0548f0b66b6ad822fbaf785c86f2ee79d95c5",
    PREVIOUS / "SHA256SUMS": "9dab9968340c1ae9526a27c37313877be21be855ab904fa116288168d9ae614c",
}
# SHA-256 over the PM's space-separated board IDs in rank order. Keep IDs private.
GROUPS = {
    "P": ("2_remaining", "primary", "interior", 10, 11,
          "1037dce8b99b6cf7536656e9e4735b9ce9dcd74e51f4f3a0ec249eb381ca45df"),
    "R": ("3_reserve", "replacement", "touch", 16, 19,
          "6f5ee436d483a0ac998d36962f44a8b724585375aa444c1c958a936d0c120d3c"),
}


def selection():
    for path, expected in PINS.items():
        check(sha(path) == expected, path)
    for root in (R3, PREVIOUS):
        for line in (root / "SHA256SUMS").read_text().splitlines():
            expected, name = line.split("  ")
            check(sha(root / name) == expected, name)
    receipt, _, seen = first.verify_inputs()
    history = load(REGISTER)
    boards = set(history["spruce"])
    captures = {v["capture"] for v in history["spruce"].values()}
    check(len(boards) == 64 and len(history["vn_images"]) == 1515, "history")
    for r in load(PREVIOUS / "inventory.json")["rows"]:
        boards.add(r["board"])
        captures.add(r["capture_id"])
        seen.update((r["image_sha256"], r["pixel_sha256"]))
    check(len(boards) == len(captures) == 78, "previous Spruce IDs")

    plan = load(PROPOSAL)
    summary = load(R3 / "summary.json")
    records = {r["image"]: r for r in load(R3 / "inventory.json")["rows"]}
    check(plan["doi"] == receipt["publisher_record"] and receipt["source_kind"] == "extracted_folder"
          and not any(receipt[k] for k in ("missing", "extra", "errors")), "SSD receipt")
    selected = []
    for prefix, (stage, status, boundary, count, live, pin) in GROUPS.items():
        members = [m for m in plan["members"] if m["group"] == LIVE and
                   m["stage"] == stage and m["status"] == status]
        shortlist = [r for r in table(R3 / f"{status}-shortlist.csv")
                     if r["group"] == LIVE and int(r["rank"]) <= count]
        check([m["rank"] for m in members] == list(range(1, count+1)) and
              digest(" ".join(m["board"] for m in members).encode()) == pin and
              summary["stages"][stage]["groups"][LIVE] == count, "approved order")
        total = 0
        for m, line in zip(members, shortlist, strict=True):
            r = records[m["image"]["path"]]
            cid = f'{prefix}{m["rank"]:02d}'
            board, capture = r["board"], r["capture_id"]
            check(board not in boards and capture not in captures, f"{cid} repeated identity")
            boards.add(board)
            captures.add(capture)
            check(all(str(r[k]) == line[k] for k in ("rank", "board", "side", "crop", "capture_id",
                  "image", "annotation", "archive_split", "instances", "boundary", "annotation_sha256"))
                  and all(m[k] == r[k] for k in ("board", "capture_id", "rank", "status", "group",
                                                "annotation_sha256")), cid)
            face = f'{r["date"]}-{board}.{r["side"]}'
            stem = f'{r["archive_split"]}/{capture}'
            check(face == r["parent_capture"] and r["csv_row"]["filename"] == face + ".bmp"
                  and r["csv_row"]["sample_name"] == board and not r["csv_row"]["invalid"]
                  and capture == face + "_" + r["crop"] and r["side"] in ("1", "2")
                  and r["image"] == f"defect_detection_dataset/images/{stem}.bmp"
                  and r["annotation"] == m["cached_annotation"]["path"] ==
                  f"defect_detection_dataset/labels/{stem}.txt"
                  and r["image_crc32"] == m["image"]["crc32"]
                  and r["annotation_crc32"] == m["cached_annotation"]["crc32"], cid)
            check(r["eligible"] and r["boundary"] == boundary and r["target_ids"] == [0]
                  and r["instances"] == {"P02": 2, "R06": 3, "R09": 2}.get(cid, 1), cid)
            total += r["instances"]
            selected.append((cid, m, r))
        check(total == live, stage)
    return receipt, plan, selected, seen


def objects(raw, r):
    # Stage 1's annotations() rejects interiors. Apply its decimal method to both groups.
    lines = [s for s in raw.decode("utf-8-sig").splitlines() if s.strip()]
    polys = [polygon(s) for s in lines]
    check(polys == r["polygons"] and raw == r["raw_yolo"].encode(), "publisher order or bytes")
    margin = min(p["margin"] for p in polys if p["class_id"] == 0)
    check(("interior" if margin >= .025 else "touch" if margin == 0 else "near") == r["boundary"],
          "boundary")
    result, n = [], 0
    for i, (line, p) in enumerate(zip(lines, polys, strict=True), 1):
        v = list(map(Decimal, line.split()[1:]))
        xs, ys = [x*WIDTH for x in v[::2]], [y*HEIGHT for y in v[1::2]]
        x, y = min(xs), min(ys)
        check(0 <= x < max(xs) <= WIDTH and 0 <= y < max(ys) <= HEIGHT, "envelope")
        c = p["class_id"]
        n += int(c == 0)
        result.append(dict(source_instance=i, class_id=c, polygon_xy=p["polygon_xy"],
                           xywh_px=list(map(float, (x, y, max(xs)-x, max(ys)-y))),
                           live_instance=n if c == 0 else None))
    check(n == r["instances"] and all(p["class_id"] != 1 for p in polys), "class coverage")
    return result


def prepare(out, root, cid, member, r, seen):
    image = r["image"].split("/", 1)[1]
    label = r["annotation"].split("/", 1)[1]
    raw = first.read_member(root, label, member["cached_annotation"], r["annotation_sha256"])
    annotations = objects(raw, r)
    # The Architect's receipt covers directory CRCs. Establish new image hashes here.
    path = root / image
    check(path.resolve(strict=True) == path and path.is_file()
          and path.stat().st_size == member["image"]["uncompressed_bytes"], path)
    bmp = path.read_bytes()
    check(len(bmp) == member["image"]["uncompressed_bytes"] and
          f"{zlib.crc32(bmp):08x}" == r["image_crc32"], path)
    with Image.open(io.BytesIO(bmp)) as src:
        check(src.format == "BMP" and src.size == (WIDTH, HEIGHT)
              and src.getexif().get(274, 1) == 1, path)
        rgb = src.convert("RGB")
    hashes = digest(bmp), digest(rgb.tobytes())
    check(seen.isdisjoint(hashes), f"{cid} duplicate bytes or RGB")
    seen.update(hashes)
    name = f'{cid}-{r["capture_id"]}'
    row = {k: r[k] for k in ("group", "status", "rank", "board", "capture_id", "parent_capture",
                             "side", "crop", "archive_split", "boundary", "annotation_sha256",
                             "image_crc32", "annotation_crc32")}
    row.update(candidate_id=cid, candidate_group="primary" if cid[0] == "P" else "reserve",
               stage=member["stage"], csv_split=r["csv_row"]["split"],
               source_image=image, source_annotation=label, image_member=r["image"],
               annotation_member=r["annotation"], image_bytes=len(bmp), annotation_bytes=len(raw),
               image_sha256=hashes[0], pixel_sha256=hashes[1], orientation=1, width=WIDTH, height=HEIGHT,
               source_class_ids=sorted({a["class_id"] for a in annotations}), annotations=annotations,
               live_instances=r["instances"], original=f"originals/{Path(image).name}",
               annotation=f"annotations/{Path(label).name}", preview=f"previews/{name}.png",
               polygons=f"polygon-overlays/{name}.png", boxes=f"box-overlays/{name}.png",
               details=[], review_status="pending", reviewer_decision="pending", reviewer_comments="")
    (out / row["original"]).write_bytes(bmp)
    (out / row["annotation"]).write_bytes(raw)
    # Stage 1 uses rank as caption text and appends to the shared detail list.
    first.render(out, dict(row, rank=cid), rgb, name)
    check(len(row["details"]) == r["instances"], cid)
    return row


def contact_sheet(out, group, rows):
    sheet = Image.new("RGB", (1460, 100 + 300*len(rows)), "#12252e")
    draw = ImageDraw.Draw(sheet)
    draw.text((24, 15), f"Spruce R3   /   {group.title()}    ·    {len(rows)} boards",
              font=ImageFont.load_default(size=26), fill="white")
    font = ImageFont.load_default(size=18)
    draw.text((24, 59), "Original", font=font, fill="white")
    draw.text((736, 59), "Live polygons and envelopes", font=font, fill=first.GREEN)
    path = f"contact-sheets/{group}.png"
    for i, r in enumerate(rows):
        r.update(contact_sheet=path, contact_row=i+1)
        top = 96 + 300*i
        draw.text((24, top), f'{r["candidate_id"]}    Board {r["board"]}    /    Side {r["side"]}'
                  f'    /    {r["capture_id"]}    /    Live targets  {r["live_instances"]}',
                  font=font, fill="#c4dce6")
        with Image.open(out / r["preview"]) as image:
            sheet.paste(image.resize((700, 256), Image.Resampling.LANCZOS), (24, top+29))
            for obj in r["annotations"]:
                if obj["class_id"] == 0:
                    first.outline(image, obj, box=True)
                    first.outline(image, obj)
            sheet.paste(image.resize((700, 256), Image.Resampling.LANCZOS), (736, top+29))
    sheet.save(out / path)


HEADER = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' file:; style-src 'unsafe-inline'">
<title>Spruce R3 · Live-knot review</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#101d24;color:#f3f6f8;font:16px/1.55 system-ui}
main{max-width:1550px;margin:auto;padding:2em 4vw}h1,h2,h3{margin:.3em 0;line-height:1.25}
h1{font-size:clamp(2rem,4vw,3.3rem)}h2{font-size:1.8rem;margin-top:1.5em}
small,p{color:#becfd7}small{letter-spacing:.05em}a{color:#ace7dd;text-underline-offset:4px}
header a,article a{margin-right:1em}nav{position:sticky;top:0;padding:.7em 0;background:#101d24;z-index:1}
nav div{display:flex;gap:.4em;align-items:center;overflow:auto;padding:.2em 0}
nav strong{min-width:5em}nav a,label{padding:.3em .65em;border-radius:5px;background:#263b45;
font-size:.9rem;font-variant-numeric:tabular-nums;text-decoration:none;cursor:pointer}
nav a:hover,input:checked+label{background:#ace7dd;color:#101d24}
article{border-top:1px solid #40545c;margin-top:2em;padding:1.2em 0;scroll-margin-top:7em}
article:target h3{color:#ace7dd}h3{font-size:1.45rem}input{accent-color:#ace7dd;margin-right:.6em}
.panel{display:none;margin:1em 0}img{display:block;width:100%;height:auto}
details{border-bottom:1px solid #30464f;padding:.6em 0}summary{cursor:pointer}
details img{margin-top:.8em}label{margin-right:.4em;display:inline-block}
.original:checked~.original,.polygon:checked~.polygon,.box:checked~.box{display:block}
</style></head><body><main><header><small>VISIONQ &nbsp; / &nbsp; TIMBER &nbsp; / &nbsp; PRIVATE</small>
<h1>Spruce R3 · Live-knot review</h1>
<p>26 boards · 30 live instances · All decisions pending</p>
<a href="README.md">Review guide</a><a href="review-sheet.csv">Review sheet</a>
<a href="inventory.json">Inventory</a><a href="contact-sheets/primary.png">Primary sheet</a>
<a href="contact-sheets/reserve.png">Reserve sheet</a>
<p>Inspect each original first. Switch views in place or open an image for full resolution.
Green marks live polygons, amber their envelopes and cyan other publisher classes.</p>
</header><nav aria-label="Candidate navigation">"""


def workspace(out, rows):
    groups = {g: [r for r in rows if r["candidate_group"] == g] for g in ("primary", "reserve")}
    html = [HEADER]
    for group, records in groups.items():
        contact_sheet(out, group, records)
        html.append(f"<div><strong>{group.title()}</strong>")
        for r in records:
            cid = r["candidate_id"]
            html.append(f'<a href="#{cid}">{cid}</a>')
        html.append("</div>")
    html.append("</nav>")
    views = [("original", "Original", "preview"), ("polygon", "Polygons", "polygons"),
             ("box", "Boxes", "boxes")]
    for group, records in groups.items():
        html.append(f'<h2>{group.title()} candidates · {len(records)}</h2>')
        for r in records:
            cid = r["candidate_id"]
            boundary = "Interior" if r["boundary"] == "interior" else "Frame touching"
            html.append(f'<article id="{cid}"><small>{group.title()} · Rank {r["rank"]} · '
                        f'{boundary} · Pending</small><h3>{cid} &nbsp; Board {r["board"]}</h3>'
                        f'<p>{r["capture_id"]} · Side {r["side"]} · Live targets {r["live_instances"]}'
                        f' &nbsp; <a href="{r["original"]}">BMP</a><a href="{r["annotation"]}">YOLO</a></p>')
            for key, title, _ in views:
                checked = "checked" if key == "original" else ""
                html.append(f'<input id="{cid}-{key}" type="radio" class="{key}" name="view-{cid}" '
                            f'{checked}><label for="{cid}-{key}">{title}</label>')
            for key, title, field in views:
                html.append(f'<a class="panel {key}" href="{r[field]}"><img loading="lazy" '
                            f'width="2800" height="1024" src="{r[field]}" alt="{cid} {title}"></a>')
            for d in r["details"]:
                title = f'{cid} · Live {d["live_instance"]} · Publisher instance {d["source_instance"]}'
                html.append(f'<details><summary>{title}</summary><a href="{d["path"]}">'
                            f'<img loading="lazy" src="{d["path"]}" alt="{title} comparison"></a></details>')
            html.append("</article>")
    (out / "index.html").write_text("\n".join(html + ["</main></body></html>\n"]))


GUIDE = """# Spruce R3 · Remaining live candidates

Open index.html locally. All 26 decisions are pending. P01–P10 identify interior
primaries and R01–R16 identify frame-touching reserves. The prefix distinguishes
the independent ranks. Roles describe the original shortlist only.

Start with each unmarked image. Inspect the full field for additional instances
and ambiguous marks. Compare the polygon and box views at full resolution.
Expand every live detail in publisher order. Each left panel is unmarked.
The right panel isolates that instance with its polygon and envelope. Both
panels show the same native pixels. The header and gutter sit outside the image.
The contact sheets are for navigation. Green marks live polygons, amber their
envelopes and cyan other classes in the full overlays.

Apply the whole-visible-knot rule including the defining rim. Use visible extent
only and assess center, contour, class, attachment and completeness. Preserve
every image with all its annotations. Record independent decisions and instance
comments in a separate private copy of review-sheet.csv outside this freeze.
Import identifiers as text. Use candidate_id to join inventory.json. The arrays
in the CSV use JSON. No reserve promotion or formal cohort use is implied.

Spruce Lamellae Dataset · DOI 10.5281/zenodo.16925468
Achatz, Julia · Lukas, Speigl · Burgert, Ingo · Rigling, Andreas · Schubert, Mark
CC BY 4.0 https://creativecommons.org/licenses/by/4.0/
Original BMPs and YOLO files are byte-identical to the selected SSD files.
See provenance.json for the local extraction and display transformations.
The original ZIP was unavailable for whole-archive MD5 verification.
Exact duplicate checks cannot establish physical independence.
Check the freeze from this folder with `shasum -a 256 -c SHA256SUMS`.
"""


def publish(out, rows, receipt, plan):
    counts = Counter(a["class_id"] for r in rows for a in r["annotations"])
    check(counts[0] == 30 and sum(counts.values()) == 71 and
          Counter(r["live_instances"] for r in rows) == {1: 23, 2: 2, 3: 1}, "class totals")
    workspace(out, rows)
    write_json(out / "inventory.json", dict(revision=REVISION, class_counts=counts,
               conversion=first.METHOD, rows=rows))
    fields = ("candidate_id candidate_group status rank board capture_id side crop archive_split "
              "boundary live_instances review_status reviewer_decision reviewer_comments").split()
    fields.extend(k for k in rows[0] if k not in fields)
    fields.extend(f"detail_{n+1}" for n in range(max(r["live_instances"] for r in rows)))
    with (out / "review-sheet.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fields)
        writer.writeheader()
        for r in rows:
            data = {k: json.dumps(v, separators=(",", ":")) if isinstance(v, list) else v
                    for k, v in r.items()}
            writer.writerow(dict(data, **{f'detail_{d["live_instance"]}': d["path"] for d in r["details"]}))
    write_json(out / "provenance.json", dict(
        revision=REVISION, source_root=receipt["source"], source_kind=receipt["source_kind"],
        architect_checked_at=receipt["checked_at"], inputs={str(k): v for k, v in PINS.items()},
        implementation_sha256=sha(Path(__file__)), python=platform.python_version(),
        pillow=PIL.__version__, zlib=zlib.ZLIB_RUNTIME_VERSION,
        publisher={k: plan[k] for k in ("doi", "creators", "license", "archive")},
        source_checks="PM extraction, archive directory sizes and CRC32, frozen label bytes and SHA-256. "
                      "Image and decoded RGB SHA-256 calculated locally for these 26 pairs.",
        extraction="Strip defect_detection_dataset/ from the member. Preserve split and basename.",
        conversion=first.METHOD, class_map={"0": "live_knot", "1": "dead_knot"},
        transforms=["Unchanged BMP and YOLO copies. Decode RGB at native orientation and save lossless PNG.",
                    "Source order preserved. Draw other classes cyan before live green polygons or amber boxes.",
                    "Each live pair uses 160 px available context, floor left/top and ceil right/bottom, "
                    "clipped to frame. crop_ltrb uses exclusive right/bottom. 48 px header, 12 px gap.",
                    "Contact sheets use quarter-scale Lanczos thumbnails, original and live-only overlay."],
        comparison_counts=dict(stage1=14, historical_spruce=64, vnwoodknot=1515),
        archive_md5_verified=False, limitation="Original ZIP unavailable. Physical independence unverified.",
        cohort_admission=False, holdouts_clear=False, transfer_approved=False, training_approved=False))
    (out / "README.md").write_text(GUIDE)
    files = sorted(p for p in out.rglob("*") if p.is_file())
    check(len(files) == 167, "artifact count")
    manifest = out / "SHA256SUMS"
    manifest.write_text("".join(f"{sha(p)}  {p.relative_to(out)}\n" for p in files))
    return sha(manifest)


def build(folder):
    check(re.fullmatch(NAME + r"(?:-[a-z0-9-]+)?", folder), "invalid output name")
    destination = BASE / folder
    check(not destination.exists() and not destination.is_symlink(), "fresh directory required")
    receipt, plan, selected, seen = selection()
    with tempfile.TemporaryDirectory(dir=BASE, prefix=".live-") as temporary:
        out = Path(temporary)
        for name in ("originals", "annotations", "previews", "polygon-overlays",
                     "box-overlays", "details", "contact-sheets"):
            (out / name).mkdir()
        rows = [prepare(out, Path(receipt["source"]), cid, member, r, seen)
                for cid, member, r in selected]
        fingerprint = publish(out, rows, receipt, plan)
        out.rename(destination)
    print(destination, fingerprint)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", nargs="?", default=NAME)
    build(parser.parse_args().folder)
