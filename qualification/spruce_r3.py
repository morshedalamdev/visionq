"""Build a private, metadata-only Spruce R3 proposal from frozen local files."""
import argparse
import csv
import hashlib
import io
import json
import re
import struct
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path("artifacts/m1t3")
BASE = ROOT / "timber-validation"
R1, R2 = BASE / "spruce-v1", BASE / "spruce-r2"
PILOT = ROOT / "timber-reserved-r2"
FILTER = ROOT / "timber-filtered-r1"
REGISTER = PILOT / "private-exclusions.json"
PINS = {
    R1 / "freeze.sha256": "9787684cb59f1b2c59f0140ab20de868bf5b1e44fcbd51cc3b54e26b9f31fee4",
    R2 / "freeze.sha256": "0c703ff7fb6e2b8b410699af5daea63777a2df155511566d13e0c0044bdbd4a6",
    PILOT / "data.sha256": "c1c6908061d782ed7fa2c7880f18a05258e9ba79054c6160806840bad1d00fa3",
    FILTER / "SHA256SUMS": "01e24b0c31d37d6890983287584427790225b3f49191ee58fe5b5f502bc2991f",
    REGISTER: "7f42eeada6a34a9bd4fbd62b93c3d25fe866b295754963aed088638503d76f73",
}
LIVE, DEAD, NEG = "live_only", "dead_only", "negative_candidate"
QUOTA = {LIVE: 24, DEAD: 25, NEG: 25}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text())


def table(path, delimiter=","):
    with path.open(newline="") as f:
        return list(csv.DictReader(f, delimiter=delimiter))


def sources():
    for path, digest in PINS.items():
        check(sha(path) == digest, path)
        if path != REGISTER:
            for line in path.read_text().splitlines():
                expected, name = line.split("  ", 1)
                if path.parent == PILOT and name.startswith("data/train"):
                    continue
                check(sha(path.parent / name) == expected, name)
    history = {}
    for folder, count in [(R1, 16), (R2, 48)]:
        candidate = load(folder / "candidate.json")
        for name, digest in candidate["evidence"].items():
            check(sha(folder / name) == digest, name)
        check(len(candidate["rows"]) == count, folder)
        for row in candidate["rows"]:
            check(row["board"] not in history, "historical duplicate")
            history[row["board"]] = row
    prior = load(REGISTER)
    roster = table(R2 / "custodian.csv")
    valid = load(PILOT / "data/valid/validation-inventory.json")["boards"]
    check(history.keys() == prior["spruce"].keys(), "historical IDs")
    check({r["board"] for r in roster} == {b for b, r in history.items()
          if r["decision"] == "propose"}, "roster")
    check(Counter(r["group"] for r in roster) == dict(live_only=6, dead_only=5, knot_free=5)
          and len(valid) == len(roster) == 16, "pilot mix")
    for p in roster:
        r = history[p["board"]]
        check(all(p[k] == r[k] for k in ("piece_id", "capture_id", "side", "crop",
                  "image_sha256", "annotation_sha256", "final_sha256")), "pilot link")
        v, = [v for v in valid if v["sha256"] == p["final_sha256"]]
        check(v["group"] == p["group"] and not v["holdouts_clear"] and
              v["boxes"] == r.get("boxes", r.get("reviewed_boxes")), "pilot labels")
        p["pilot_boxes_xywh"] = v["boxes"]
        p["status"] = "proposed carry-forward pending R3 verification and approval"

    deposit = load(R1 / "deposit.json")
    files = {f["key"]: f for f in deposit["files"]}
    path = R1 / "dataset_spruce.csv"
    check(files[path.name]["checksum"] == "md5:" + hashlib.md5(path.read_bytes()).hexdigest()
          and files[path.name]["size"] == path.stat().st_size, path)
    metadata, faces = {}, defaultdict(list)
    for m in table(path, ";"):
        name, board = m["filename"], m["sample_name"]
        check(name not in metadata and board and m["invalid"] in ("", "1") and
              re.fullmatch(r"\d{4}_\d\d_\d\d-" + re.escape(board) + r"\.[12]\.bmp", name), name)
        metadata[name] = m
        faces[board].append(name)
    check(len(faces) == 2525 and all(sorted(n[-5] for n in pair) == ["1", "2"]
          and len({metadata[n]["split"] for n in pair}) == 1 for pair in faces.values()), "faces")
    for b, r in history.items():
        e = prior["spruce"][b]
        check(sorted(e["faces"]) == sorted(faces[b]) and e["capture"] == r["capture_id"]
              and e["converted"] == r["final_sha256"] and e["original"] == r["image_sha256"], b)
    return deposit, files["defect_detection_dataset.zip"], metadata, faces, history, roster


class Cache(io.RawIOBase):
    """Expose only the frozen directory and paired label ranges. Fail on any gap."""
    def __init__(self, size):
        self.size, self.pos, self.parts = size, 0, {}
        for line in (R2 / "freeze.sha256").read_text().splitlines():
            path = R2 / line.split("  ")[1]
            if path.suffix == ".bin":
                start, end = map(int, path.stem.split("-"))
                check(path.stat().st_size == end - start, path)
                if start >= 9102442429:  # first labels directory in this pinned archive
                    self.parts[start] = path.read_bytes()

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = (0, self.pos, self.size)[whence] + offset
        return self.pos

    def read(self, n=-1):
        end = self.size if n < 0 else self.pos + n
        for start, data in self.parts.items():
            if start <= self.pos <= end <= start + len(data):
                result = data[self.pos-start:end-start]
                self.pos = end
                return result
        raise ValueError(f"uncached range {self.pos}..{end}")


def directory(z, cache):
    entries = sorted(z.infolist(), key=lambda i: i.header_offset)
    tail = cache.parts[z.start_dir]
    sig, length, _, _, disk, first, here, total, size, offset = struct.unpack(
        "<4sQHHIIQQQQ", tail[-98:-42])
    check(sig == b"PK\x06\x06" and length == 44 and disk == first == 0
          and here == total == len(entries) == len(z.NameToInfo)
          and offset == z.start_dir and size + 98 == len(tail)
          and offset + len(tail) == cache.size and entries[0].header_offset == 0, "ZIP64")
    members = {}
    ends = [i.header_offset for i in entries[1:]] + [offset]
    for i, end in zip(entries, ends):
        # This deposit has contiguous local records without descriptors or extra bytes.
        start = i.header_offset
        check(i.flag_bits == 0 and end == start + 30 + len(i.filename.encode()) + i.compress_size,
              i.filename)
        members[i.filename] = dict(path=i.filename, crc32=f"{i.CRC:08x}",
            compressed_bytes=i.compress_size, uncompressed_bytes=i.file_size,
            range_inclusive=[start, end-1], method=i.compress_type)
    return members


def polygon(line):
    label, *coords = line.split()
    c = int(label)
    values = list(map(float, coords))
    check(c in range(8) and len(values) >= 6 and len(values) % 2 == 0
          and all(0 <= x <= 1 for x in values), "polygon")
    xs, ys = values[::2], values[1::2]
    check(sum(x*v-y*u for x,y,u,v in zip(xs, ys, xs[1:]+xs[:1], ys[1:]+ys[:1])) != 0,
          "degenerate polygon")
    x, y = min(xs), min(ys)
    w, h = max(xs)-x, max(ys)-y
    contacts = {}
    for axis, other, span, names in [(xs, ys, h, ("left", "right")), (ys, xs, w, ("top", "bottom"))]:
        for edge, name in enumerate(names):
            points = [v for u,v in zip(axis, other) if u == edge]
            if points:
                contacts[name] = (max(points)-min(points))/span
    return dict(class_id=c, polygon_xy=values, xywh=[x,y,w,h], area_fraction=w*h,
                margin=min(x,y,1-max(xs),1-max(ys)), edge_spans=contacts)


def inventory(z, members, meta, history):
    images = sorted(p for p in members if p.endswith(".bmp"))
    labels = {p for p in members if p.endswith(".txt")}
    invalid = {m["sample_name"] for m in meta.values() if m["invalid"]}
    rows = []
    for image in images:
        annotation = image.replace("/images/", "/labels/")[:-4] + ".txt"
        labels.remove(annotation)
        raw = z.read(annotation)  # zipfile checks local name, decompression and CRC
        check(len(raw) == members[annotation]["uncompressed_bytes"] > 0, annotation)
        capture = Path(image).stem
        parent, crop = capture.rsplit("_", 1)
        m = meta[parent + ".bmp"]
        board, side = m["sample_name"], parent[-1]
        split = Path(image).parent.name
        check(crop.isdigit() and split in ("train","test","val") and
              m["split"] == ("train" if split == "val" else split), capture)
        lines = raw.decode("utf-8-sig").splitlines()
        polys = [polygon(line) for line in lines if line.strip()]
        check(polys, annotation)
        ids = {p["class_id"] for p in polys}
        targets = [p for p in polys if p["class_id"] < 2]
        group = {(): NEG, (0,): LIVE, (1,): DEAD}.get(tuple(sorted(ids & {0,1})), "mixed")
        margin = min((p["margin"] for p in targets), default=None)
        boundary = ("none" if not targets else "touch" if margin == 0 else
                    "near" if margin < .025 else "interior")
        reason = ("previously screened" if board in history else "invalid publisher board"
                  if board in invalid else "mixed targets" if group == "mixed" else "")
        rows.append(dict(board=board, side=side, parent_capture=parent, crop=crop,
            capture_id=capture, date=parent.split("-")[0], csv_row=m, archive_split=split,
            image=image, annotation=annotation, image_crc32=members[image]["crc32"],
            annotation_crc32=members[annotation]["crc32"], annotation_sha256=hashlib.sha256(raw).hexdigest(),
            group=group, target_ids=sorted(ids & {0,1}), instances=len(targets),
            other_ids=sorted(ids - {0,1}), polygons=polys, raw_yolo=raw.decode("utf-8"),
            margin=margin, boundary=boundary, max_box=max((p["area_fraction"] for p in targets), default=0),
            contacts=sum(len(p["edge_spans"]) for p in targets),
            max_span=max((s for p in targets for s in p["edge_spans"].values()), default=0),
            eligible=not reason, status="excluded" if reason else "eligible", reason=reason))
    check(len(images) == len({r["capture_id"] for r in rows}) == len({r["image_crc32"] for r in rows})
          and all(Path(p).stem.isdigit() for p in labels), "collision or unpaired named label")
    by_capture = {r["capture_id"]: r for r in rows}
    for h in history.values():
        r = by_capture[h["capture_id"]]
        check(all(h[k] == r[k] for k in ("board","side","crop","csv_row","annotation_sha256"))
              and h.get("image", h.get("source_image")).removeprefix("originals/") == r["image"]
              and h["annotation"].removeprefix("originals/") == r["annotation"], "past crop")
        for kind in ("image", "annotation"):
            crc = h.get(kind+"_crc32", h.get("source_image_crc32"))
            check(r[kind+"_crc32"] == (crc if isinstance(crc,str) else f"{crc:08x}"), "past CRC")
    return rows, sorted(labels)


def risk(r):
    if r["group"] == NEG:
        return int(r["targets_elsewhere"])
    if r["boundary"] == "touch":
        return 2 + int(r["max_span"] >= .5) + int(r["contacts"] > 1)
    return int(r["boundary"] == "near")


def strata(r):
    size = sum(r["max_box"] >= x for x in (.002, .01, .05, .15))
    return (r["date"], r["side"], size, min(3, r["instances"]),
            tuple(r["other_ids"]), r["csv_row"]["quality"], r["archive_split"])


def select(rows):
    pool = defaultdict(list)
    positive = Counter(r["board"] for r in rows if r["instances"])
    for r in rows:
        if r["eligible"]:
            r["targets_elsewhere"] = positive[r["board"]] > int(bool(r["instances"]))
            pool[r["board"]].append(r)

    # Favor scarce positive crops over controls. Resolve live/dead ties in favor of live.
    assigned = defaultdict(list)
    for crops in pool.values():
        def preference(r):
            return r["group"] == NEG, risk(r), r["group"] != LIVE
        winner = min(crops, key=preference)["group"]
        for r in crops:
            r.update(status="alternate_crop", reason="same board allocated to " + winner)
            if r["group"] == winner:
                assigned[winner].append(r)

    picks = []
    for group, quota in QUOTA.items():
        seen = Counter()
        def priority(r):
            repeat = sum(seen[i, v] for i, v in enumerate(strata(r)))
            return risk(r), repeat, r["max_span"], len(r["other_ids"]), r["image"]
        remaining = assigned[group]
        i = 0
        while remaining:
            r = min(remaining, key=priority)
            i += 1
            role = "primary" if i <= quota else "replacement"
            tier = "target on another crop" if group == NEG else "boundary"
            r.update(status=role, rank=i if i <= quota else i-quota,
                     reason=f"{role} by {tier} tier {risk(r)}, diversity repeat score {priority(r)[1]}")
            picks.append(r)
            seen.update(enumerate(strata(r)))
            remaining = [x for x in remaining if x["board"] != r["board"]]
    return picks


def validate(picks, rows, history):
    available = {r["image"]: r for r in rows if r["eligible"]}
    used = set(history)
    for r in picks:
        b = r["board"]
        check(isinstance(b, str) and b and b not in used, "board overlap")
        check(not r["csv_row"]["invalid"] and r["csv_row"]["sample_name"] == b
              and r == available.get(r["image"]), "invalid or substituted crop")
        ids = {p["class_id"] for p in r["polygons"]} & {0,1}
        check(ids == {LIVE: {0}, DEAD: {1}, NEG: set()}[r["group"]], "wrong group")
        used.add(b)
    check(Counter(r["group"] for r in picks if r["status"] == "primary") == QUOTA
          and used == set(history) | {r["board"] for r in available.values()}, "coverage")


def totals(entries):
    wire = sum(e["image"]["range_inclusive"][1]-e["image"]["range_inclusive"][0]+1 for e in entries)
    bmp = sum(e["image"]["uncompressed_bytes"] for e in entries)
    return dict(count=len(entries), download_bytes=wire, bmp_bytes=bmp,
                ranges_plus_bmp_bytes=wire+bmp, groups=Counter(e["group"] for e in entries))


def build(out):
    check(not out.exists(), "fresh output directory required")
    deposit, archive, meta, faces, history, roster = sources()
    cache = Cache(archive["size"])
    with zipfile.ZipFile(cache) as z:
        members = directory(z, cache)
        rows, unmatched = inventory(z, members, meta, history)
    picks = select(rows)
    validate(picks, rows, history)
    ids = {g: {r["board"] for r in rows if r["eligible"] and r["group"] == g} for g in QUOTA}
    overlap = sorted(ids[LIVE] & ids[DEAD])
    plan, additions = [], {}
    for r in picks:
        b = r["board"]
        entry = {k:r[k] for k in ("board","capture_id","group","status","rank","annotation_sha256")}
        additions[b] = dict(entry, piece_id="spruce-v1-"+b, faces=sorted(faces[b]),
                            image_crc32=r["image_crc32"], image_sha256=None)
        stage = ("3_reserve" if r["status"] == "replacement" else
                 "1_live_edges" if r["group"] == LIVE and risk(r) else "2_remaining")
        plan.append(dict(entry, stage=stage, image=members[r["image"]],
                         cached_annotation=members[r["annotation"]]))
    stages = {s:totals([e for e in plan if e["stage"] == s]) for s in sorted({e["stage"] for e in plan})}
    sources_used = {str(p):d for p,d in PINS.items()}
    for p in (R1/"deposit.json", R1/"dataset_spruce.csv", R1/"candidate.json", R2/"candidate.json",
              R2/"custodian.csv", FILTER/"summary.json", Path(__file__)):
        sources_used[str(p.relative_to(Path.cwd()) if p.is_absolute() else p)] = sha(p)
    summary = dict(revision="spruce-r3", scope="development metadata only", inputs=sources_used,
        filtered_training_candidate=load(FILTER/"summary.json")["candidate"],
        zip_entries=len(members), directory_offset=z.start_dir, unpaired_numeric_labels=len(unmatched),
        csv_rows=len(meta), csv_boards=len(faces), paired_crops=len(rows), screened_ids=len(history),
        archive_boards=len({r["board"] for r in rows}), parent_captures=len({r["parent_capture"] for r in rows}),
        split_pairs=Counter(r["csv_row"]["split"]+"/"+r["archive_split"] for r in rows),
        polygon_ids=Counter(p["class_id"] for r in rows for p in r["polygons"]),
        excluded_crops=Counter(r["reason"] for r in rows if not r["eligible"]),
        eligible_crops=Counter(r["group"] for r in rows if r["eligible"]),
        eligible_boards={g:len(v) for g,v in ids.items()}, distinct_new_ids=len(additions),
        live_dead_overlap=overlap, live_negative_overlap=len(ids[LIVE]&ids[NEG]),
        dead_negative_overlap=len(ids[DEAD]&ids[NEG]), triple_overlap=len(set.intersection(*ids.values())),
        carry_forward=Counter(p["group"] for p in roster), stages=stages, all_new=totals(plan),
        primary=totals([e for e in plan if e["status"]=="primary"]), replacement=stages["3_reserve"],
        pilot_and_primary_ids=len(roster)+sum(QUOTA.values()), holdouts_clear=False,
        retrieval_approved=False, transfer_approved=False, training_approved=False)
    for g in QUOTA:
        primary = [r for r in picks if r["group"] == g and r["status"] == "primary"]
        summary.setdefault("primary_mix", {})[g] = dict(boundary=Counter(r["boundary"] for r in primary),
            instances=Counter(r["instances"] for r in primary), dates=Counter(r["date"] for r in primary),
            sides=Counter(r["side"] for r in primary), max_box_range=[min(r["max_box"] for r in primary),
            max(r["max_box"] for r in primary)])
    out.mkdir(mode=0o700)
    def write(name, data):
        (out/name).write_text(json.dumps(data, sort_keys=True, indent=2, allow_nan=False)+"\n")
    write("summary.json", summary)
    write("inventory.json", dict(rows=rows, proposed_carry_forward=roster,
          class_map={0:"live_knot", 1:"dead_knot"}, source=deposit["doi"],
          geometry="normalized top-left xywh envelopes, original polygon_xy alternating x,y"))
    write("excluded.json", dict(unpaired_numeric_labels=unmatched, unpaired_reason="no matching BMP",
          screened_ids=sorted(history), invalid_ids=sorted({m["sample_name"] for m in meta.values() if m["invalid"]}),
          crops=[{k:r[k] for k in ("board","image","group","status","reason")}
                 for r in rows if r["status"] in ("excluded","alternate_crop")]))
    prior = load(REGISTER)
    write("proposed-exclusions.json", dict(status="proposed supplement only", historical_sha256=PINS[REGISTER],
          scope=prior["scope"], rule=prior["rule"], source=deposit["doi"], concept=deposit["conceptdoi"],
          additions=additions, holdouts_clear=False))
    write("proposed-retrieval.json", dict(archive=archive, source_url=archive["links"]["self"],
          doi=deposit["doi"], evidence="spruce-v1/deposit.json", evidence_sha256=sha(R1/"deposit.json"),
          creators=load(R1/"candidate.json")["authors"], license=load(R1/"candidate.json")["license"],
          permission="Deposited CC BY 4.0. PM approval required before new acquisition.",
          changes="Original YOLO polygons retained with derived normalized envelopes.",
          ranges="inclusive local header through compressed payload, fetch image only",
          stages=stages, primary=summary["primary"], replacement=summary["replacement"],
          total=summary["all_new"], members=plan))
    fields = ("group rank board side parent_capture crop capture_id image annotation archive_split "
              "instances other_ids boundary margin max_span max_box targets_elsewhere "
              "annotation_sha256 image_crc32 reason").split()
    for role in ("primary","replacement"):
        with (out/f"{role}-shortlist.csv").open("w", newline="") as f:
            writer = csv.DictWriter(f, fields+["csv_split"], extrasaction="ignore")
            writer.writeheader()
            for r in picks:
                if r["status"] == role:
                    writer.writerow(dict(r, csv_split=r["csv_row"]["split"]))
    (out/"README.md").write_text(README)
    (out/"SHA256SUMS").write_text("".join(f"{sha(p)}  {p.name}\n" for p in sorted(out.iterdir())))
    print(out, sha(out/"SHA256SUMS"))


README = """# Spruce R3 · private development proposal

The two CSVs contain new boards only. Import IDs as text, including trailing zeros.
The 16 proposed carry-forwards in inventory.json retain pilot boxes separately from
publisher polygons. Reverify them under R3 before use. The pilot exception has expired
for any larger split. No visual sign-off, receipt, transfer or training approval.

## Reading the inventory

Each BMP joins one label by exact path stem and archive subset. Numeric labels without
matching BMPs appear in excluded.json by path only. Their contents are outside the
cached paired labels. The frozen files bind the ZIP64 tail and paired label ranges.
The full ZIP digest and unseen BMP CRCs remain unverified. Capture ID follows R2
and includes the crop suffix. Parent capture identifies the CSV face (1 front, 2 back).
CSV train includes archive val. Publisher subsets confer no project split status.
Missing or conflicting keys stop the build. Any invalid face excludes its board.

Each polygon retains its source class ID and normalized alternating x,y vertices.
Raw YOLO text preserves precision. Envelopes use top-left minima and max minus min,
without correction or clipping. Verify orientation and dimensions before pixel conversion.
Margin is the smallest normalized distance to the crop frame. Max box is the largest
target envelope area fraction. Neither measures how much of a knot is visible.
Only 0 live and 1 dead count as targets under the R1/R2 mapping. Keep other IDs verbatim.
Negative means neither target appears in the annotation. Other defects are present.
Check the full crop for both classes, including missing instances, ambiguous cores and rims.
Withhold unresolved images intact. Never infer hidden extent or drop individual boxes.

## How to use the rankings

All 64 previously screened IDs stay out. Group both faces and all crops by sample_name.
Only the selected crop determines the group. Prefer positives over competing controls.
For competing positives choose the lower boundary tier, then live given fewer intact views.
Tiers start at 0 for interior, 1 for margin below 2.5%, 2 for contact. Add one for
contact spanning at least half a box side and one for multiple contacts. Span uses
the range of vertices on that edge divided by the parallel box dimension. Controls
with targets on sibling crops rank last. All ranks restart by role and class.

Within tiers minimize summed prior frequencies across filename date, side, largest box
area band (0.2%, 1%, 5%, 15% breaks), target count capped at three, other class mix,
CSV quality and archive subset. Break ties by smaller contact span, fewer other IDs,
then path. These are sampling heuristics. Appearance, lighting, class and whole visible
body with defining rim require review. Use the same rules for every replacement.
No physical independence claim follows from IDs or unique CRCs. The proposed supplement
covers both lists and all related views. Preserve prior exclusions, quarantine uncertain
lots and aliases, and require custodian checks against both independent cohorts (150/300).

## Proposed stages after separate PM approval

1. Reconfirm the deposited version, rights, directory and range support. Start with
   the 14 near or touching live primaries in small batches. Seven touch the frame.
   All live reserves touch too. Reassess feasibility after visual review.
2. Retrieve only remaining needed primaries. If replacing failures, request the next
   unused board in that category individually. Stop at quota or return a shortfall.
3. Require exact partial responses and local member names, sizes and CRCs before use.
   Stop on mismatch or a full archive response. Hash originals, check duplicates and
   record review decisions separately. Preserve attribution and change history.

The proposal uses inclusive byte offsets including local headers. Labels are cached.
Summary totals exclude protocol overhead, existing files, previews and filesystem costs.
Ranges plus extracted BMPs estimates storage if retaining both. No reserve is required
up front. Source and permission evidence are in proposed-retrieval.json and the pinned
spruce-v1 deposit. Retain authors, DOI, CC BY 4.0 link and modification notes.

Rebuild from the repository root with a fresh suffix using
    qualification/.venv/bin/python -B qualification/spruce_r3.py spruce-r3-replay
Compare all nine files with diff -r and check SHA256SUMS inside the new directory.
"""

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", help="fresh directory name under timber-validation")
    name = parser.parse_args().folder
    check(re.fullmatch(r"spruce-r3(?:-[a-z0-9-]+)?", name), "use spruce-r3 or spruce-r3-<suffix>")
    build(BASE / name)
