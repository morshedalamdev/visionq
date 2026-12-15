"""Render local annotation diagnostics from a deterministic development shortlist."""
import json
from pathlib import Path
from PIL import Image, ImageDraw
from intake import DATA, OUT, check, sha

source = OUT / "intake.jsonl"
check(sha(source) == "49ba3909b535dd8f2b4cac59183ee1a6928a725c01f70b9c852f09d3ba917502", "intake changed")
rows = [json.loads(line) for line in source.read_text().splitlines()]
shortlist = []
for folder in "012":
    for split, count in (("train", 36), ("validation", 10)):
        options = [r for r in rows if r["source_folder"] == folder and r["split"] == split
                   and not any(e.startswith("metadata") for e in r["exclusions"])
                   and not any(b["overshoot_px"] for b in r["boxes"])
                   and r["group_hint"] not in ("img_4654.jpg", "img_3704.jpg")]
        shortlist.extend(sorted(options, key=lambda r: r["sha256"])[:count])
shortlist.extend(r for r in rows if r["group_hint"] in ("img_4654.jpg", "img_3704.jpg")
                 or any(b["overshoot_px"] for b in r["boxes"]))
for i, row in enumerate(shortlist):
    if i % 25 == 0:
        sheet = Image.new("RGB", (1000,1000))
    path = DATA / row["path"]
    check(sha(path) == row["sha256"], str(path))
    if row["boxes"]:
        check(sha(path.with_suffix(".txt")) == row["label_sha256"], "changed label")
    with Image.open(path) as image:
        tile = image.resize((200,200))
    draw = ImageDraw.Draw(tile)
    for box in row["boxes"]:
        x,y,w,h = [v/7.5 for v in box["xywh"]]
        draw.rectangle((x,y,x+w,y+h), outline="cyan", width=2)
    draw.text((2,2), str(i), fill="white", stroke_width=2, stroke_fill="black")
    sheet.paste(tile, (i%5*200, i%25//5*200))
    if i%25 == 24 or i+1 == len(shortlist):
        sheet.save(OUT / f"review-{i//25}.jpg", quality=93)
(OUT / "shortlist.json").write_text(json.dumps(shortlist, indent=2))
print(len(shortlist))

# Visual screening decisions tied to the pinned intake and sorted sheet indices.
selected = {
    "train": [
        0,1,3,4,6,7,9,10,12,15,17,18,21,24,26,27,28,29,30,32,33,35,
        46,47,49,50,52,53,54,56,57,60,61,62,63,65,67,70,72,73,74,75,77,79,80,81,
        92,93,94,95,96,102,103,106,107,109,110,111,112,113,114,116,119,122,
    ],
    "validation": [36,37,38,41,42,45,82,84,86,89,90,128,130,132,134,136],
}
decisions = []
for index, row in enumerate(shortlist):
    split = row["split"]
    chosen = index in selected.get(split, [])
    if chosen:
        reason = ("No visible knot on reviewed face" if not row["boxes"]
                  else "Visible knot aligned with source box, retain publisher class")
    elif index == 138:
        reason = "Possible additional unboxed dark feature below both boxes"
    elif index == 139 or index >= 140:
        reason = "Border contact or truncation, hold for full extent review"
    elif index == 43:
        reason = "Circular feature on nominal clean face, hold for review"
    else:
        reason = "Reserve outside pilot, no clearance"
    decisions.append(dict(index=index, path=row["path"], sha256=row["sha256"],
                          label_sha256=row["label_sha256"], boxes=row["boxes"], split=split,
                          piece_id=None, group_hint=row["group_hint"], source_flags=row["exclusions"],
                          pilot_candidate=chosen, reason=reason))
pilot = [r for r in decisions if r["pilot_candidate"]]
check(len(pilot) == len({r["group_hint"] for r in pilot}) == 80, "pilot membership")
# Historical shortlist for the immutable R1 review ledger. Current pilot eligibility is in timber_split.py.
for split, size in (("train", 64), ("validation", 16)):
    check(sum(r["split"] == split for r in pilot) == size, split)
for name, content in (("label-review", decisions), ("pilot-list", pilot)):
    target = OUT / f"{name}.json"
    target.write_text(json.dumps(content, indent=2) + "\n")
    print(target, sha(target))
