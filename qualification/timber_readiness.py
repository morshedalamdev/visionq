"""Offline R1 assessment. Never assign an image to a new split or change a decision."""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile

from PIL import Image

import intake
import timber_expansion as exp
import timber_filter as filt
from intake import OUT, check, sha
from prepare_timber_pilot import verify_local
from timber_split import CATEGORIES, load

R1 = OUT / "timber-filtered-r1"
PILOT = exp.EXPOSURE.parent
FROZEN = "01e24b0c31d37d6890983287584427790225b3f49191ee58fe5b5f502bc2991f"
PINS = {
    PILOT / "data.sha256": "c1c6908061d782ed7fa2c7880f18a05258e9ba79054c6160806840bad1d00fa3",
    PILOT / "code.sha256": "3028ec972c39b494161f8ca3e798e675dbc463618e411eac6231c61a3dd87254",
    OUT / "receipt.json": "a6ccf9a48d27fe587c21e8295bffbaae7105b9c7846c01698bc418cf72a84067",
    OUT / "v1.json": "178c6b9cd1a8d19ce5d8bc09def42132c839f2b0bac81e0169be34334be88827",
    OUT / "v2.json": "c0873198d4ebc9e8bae513b0ce17bdbe2e24ecfe4a7ade5b7333ac4091f1dc3b",
}
LIVE, DEAD, CONTROL = "Live Knot", "Dead Knot", "Knot-free Wood"
CLASSES = (LIVE, DEAD, CONTROL)
ACTIONS = {"retained": "consider_only", "provisional": "independent_review",
           "EXCLUDE": "exclude", "SPECIALIST_REQUIRED": "specialist_hold",
           "CORRECTION_REQUIRED": "correction_hold"}


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def reconcile():
    filt.verify(R1, FROZEN)
    frozen = load(R1 / "summary.json")
    for folder, digest in filt.REVIEWS.items():
        filt.verify(folder, digest)
    pins = {**PINS, **{Path(k): v for k, v in frozen["inputs"].items()}}
    check(sha(OUT / "v2.json") == PINS[OUT / "v2.json"], "publisher file list")
    for item in load(OUT / "v2.json"):
        pins[OUT / item["filename"]] = item["content_details"]["sha256_hash"]
    for path, digest in pins.items():
        check(sha(path) == digest, f"input changed: {path}")
    verify_local(PILOT)
    rows = lines(exp.INTAKE)
    prior = load(exp.R1)
    exp.reconcile(rows, prior, lines(exp.REVIEW))
    check(rows == load(filt.EXPANDED / "inventory.json"), "preliminary review mismatch")
    included, held = filt.select(rows, filt.review_decisions(rows))
    check(rows == load(R1 / "lineage.json") and held == load(R1 / "exclusions.json"), "lineage")
    check(exp.coco(included, CATEGORIES) == load(R1 / "candidate.coco.json"), "COCO")
    register = load(exp.EXPOSURE)
    check([[r["sha256"], r["pixels"]] for r in rows] == register["vn_images"]
          and len(register["spruce"]) == 64, "reservation")
    for key in ("path", "sha256", "pixels"):
        check(len({r[key] for r in rows}) == len(rows) == 1515, key)
    for key, subset in (("source_counts", rows), ("candidate", included), ("quarantine", held)):
        check(json.loads(json.dumps(exp.counts(subset))) == frozen[key], key)
    check(not any(frozen[k] for k in ("holdouts_clear", "training_approved", "transfer_approved")), "scope")
    pins.update({f / "SHA256SUMS": h for f, h in {R1: FROZEN, **filt.REVIEWS}.items()})
    return rows, included, held, {str(k): v for k, v in pins.items()}


def verify_boxes(raw, row):
    """Recompute YOLO edges in decimal pixels before checking historical float clamps."""
    labels = raw.decode().splitlines()
    check(len(labels) == len(row["boxes"]) > 0, row["path"])
    for line, box in zip(labels, row["boxes"], strict=True):
        label, *coords = line.split()
        cx, cy, w, h = (Decimal(v) * 1500 for v in coords)
        check(int(label) == int(row["source_folder"]) - 1 == box["class_id"], "class")
        x, y, right, bottom = cx-w/2, cy-h/2, cx+w/2, cy+h/2
        over = max(0, -x, -y, right-1500, bottom-1500)
        check(over <= Decimal("0.001") and abs(float(over)-box["overshoot_px"]) < 1e-8, "clamp")
        x, y = max(0, x), max(0, y)
        expected = (x, y, min(1500, right)-x, min(1500, bottom)-y)
        check(w > 0 and h > 0 and all(abs(float(a)-b) < 1e-8
              for a, b in zip(expected, box["xywh"], strict=True)), row["path"])


def verify_source(rows):
    """Read original members in memory, including the independent inventory comparison."""
    qa = {p: h for h, _, p in (s.split("\t") for s in intake.INVENTORY.read_text().splitlines())}
    qa.pop("Annotation paper.pdf")
    with exp.CSV.open() as f:
        meta = {m["image_name"]: m for m in csv.DictReader(f)}
    check(len(meta) == 1515, "metadata")
    with ZipFile(exp.ARCHIVE) as archive:
        for r in rows:
            path = r["path"]
            split, folder, name = path.split("/")
            check((split, folder, intake.CLASSES[int(folder)], meta.get(name)) ==
                  (r["source_split"], r["source_folder"], r["category"], r["metadata_v2"]), path)
            raw = archive.read("VNWoodKnot/" + path)
            check(hashlib.sha256(raw).hexdigest() == qa.pop(path) == r["sha256"], path)
            with Image.open(io.BytesIO(raw)) as im:
                check(im.format == "JPEG" and im.mode == "RGB" and im.size == (1500, 1500)
                      == (r["width"], r["height"]) and im.getexif().get(274, 1) == r["orientation"] == 1
                      and hashlib.sha256(im.tobytes()).hexdigest() == r["pixels"], path)
            sidecar = path[:-4] + ".txt"
            if folder == "0":
                check(not r["boxes"] and r["label_sha256"] is None and
                      "VNWoodKnot/" + sidecar not in archive.NameToInfo, path)
            else:
                raw = archive.read("VNWoodKnot/" + sidecar)
                check(hashlib.sha256(raw).hexdigest() == qa.pop(sidecar) == r["label_sha256"], path)
                verify_boxes(raw, r)
    check(not qa, "unused source records")
    missing = set(meta) - {Path(r["path"]).name for r in rows}
    return dict(unmatched_v2_names=sorted(missing), v2_splits=Counter(m["subset"] for m in meta.values()),
                flags_by_category=Counter(m["wood_type"] for m in meta.values()
                                          if m["annotation_quality_review_status"] != "Passed"))


def counts(rows):
    return dict(images=len(rows), classes=Counter(r["category"] for r in rows),
                boxes=Counter(b["class_id"] for r in rows for b in r["boxes"]),
                flags=Counter(f for r in rows for f in r["intake_flags"]),
                actions=Counter(r["action"] for r in rows), multi=sum(len(r["boxes"]) > 1 for r in rows),
                clamped=sum(b["overshoot_px"] > 0 for r in rows for b in r["boxes"]))


def annotate(rows):
    exposed = {r["sha256"] for r in load(PILOT / "data/training-manifest.json")["images"]}
    for r in rows:
        review = r["whole_knot_review"]
        action = review["decision"] if r["status"] == "withheld" else r["status"]
        boxes = r["boxes"]
        margins = [min(x, y, 1500-x-w, 1500-y-h) for b in boxes for x, y, w, h in [b["xywh"]]]
        meta = r["metadata_v2"]
        r.update(action=ACTIONS[action], pilot_trained=r["sha256"] in exposed,
                 metadata_split=meta["subset"] if meta else None, dead_class_warning=r["category"] == DEAD,
                 archive_member="VNWoodKnot/" + r["path"], box_count=len(boxes),
                 annotation_member="VNWoodKnot/" + r["path"][:-4] + ".txt" if boxes else None,
                 project_class=boxes[0]["class_id"] if boxes else None,
                 margin_px=round(min(margins), 6) if boxes else None,
                 box_area_px2=sum(b["xywh"][2]*b["xywh"][3] for b in boxes))
        check(r["piece_id"] is None and r["pilot_trained"] ==
              (r["pilot_index"] is not None and r["pilot_index"] not in exp.HOLDS), "exposure")

def evidence_graph(rows):
    """Keep all source vertices, even withheld bridges. Components are sensitivity analysis only."""
    ids = {r["path"]: r["id"] for r in rows}
    by_id = {r["id"]: r for r in rows}
    reviewed = load(filt.FIRST / "retained-sample.json")["pairs"]
    links = defaultdict(set)
    edges = []
    for pair in load(filt.EXPANDED / "related-views.json"):
        i, j = [ids[p] for p in pair["paths"]]
        check(i < j and j not in links[i] and (pair["same_name"] or pair["distance"] <= 8), "pair")
        links[i].add(j)
        links[j].add(i)
        edges.append(dict(ids=[i, j], distance=pair["distance"], texture=pair["texture"],
                          same_name=pair["same_name"], compared=pair in reviewed,
                          crosses_source_split=by_id[i]["source_split"] != by_id[j]["source_split"],
                          both_r1=all(by_id[k]["status"] != "withheld" for k in (i, j))))
    check(len(edges) == 1177 and sum(e["compared"] for e in edges) == len(reviewed) == 21, "pair counts")
    check([e["ids"] for e in edges if e["same_name"]] == [[169, 1039]] and 549 not in links[546],
          "group evidence")
    links[546].add(549)
    links[549].add(546)
    pilot = {r["id"] for r in rows if r["pilot_trained"]}
    components = []
    seen = set()
    for i in sorted(links):
        if i in seen:
            continue
        members, stack = {i}, [i]
        while stack:
            new = links[stack.pop()] - members
            members.update(new)
            stack.extend(new)
        seen.update(members)
        components.append(dict(key=i, members=sorted(members), pilot_count=len(members & pilot)))
        for j in members:
            by_id[j].update(component=i, component_has_pilot=bool(members & pilot))
    for r in rows:
        peers = links.get(r["id"], set())
        r.update(related_hints=sorted(peers), direct_pilot_peers=sorted(peers & pilot))
    return dict(screen="Frozen dHash <= 8 or same lower-case basename. No physical IDs inferred.",
                pairs=edges, constraints={"likely_overlap": [546, 549], "basename_only": [169, 1039]},
                sensitivity_components=components, vertices=len(seen), largest=max(len(c["members"]) for c in components),
                candidate_pairs=sum(e["both_r1"] for e in edges),
                candidate_cross_split=sum(e["both_r1"] and e["crosses_source_split"] for e in edges))


def review_queue(rows, graph):
    areas = sorted(r["box_area_px2"] for r in rows if r["boxes"])
    low, high = areas[len(areas)//20-1], areas[-(len(areas)//20)]
    compared = {i for p in graph["pairs"] if p["compared"] for i in p["ids"]}
    items = []
    for r in rows:
        reasons = []
        if r["boxes"]:
            if r["box_count"] > 1 or any(b["overshoot_px"] for b in r["boxes"]):
                reasons.append("multiple_or_clamp")
            if r["margin_px"] <= 30:
                reasons.append("near_frame")
            if r["box_area_px2"] <= low:
                reasons.append("small")
            if r["box_area_px2"] >= high:
                reasons.append("large")
        if r["direct_pilot_peers"]:
            reasons.append("pilot_neighbor")
        if r["id"] in compared:
            reasons.append("prior_pair_comparison")
        if r["related_hints"]:
            reasons.append("similarity")
        if not r["metadata_v2"]:
            reasons.append("missing_name")
        if "metadata_split_conflict" in r["intake_flags"]:
            reasons.append("split_conflict")
        if r["pilot_trained"]:
            reasons.append("pilot_exposure")
        r["queue_signals"] = reasons
        priority = 4
        if any(s in reasons for s in ("near_frame", "multiple_or_clamp", "pilot_neighbor")):
            priority = 1
        elif r["related_hints"] or any(s in reasons for s in ("small", "large", "missing_name")):
            priority = 2
        elif reasons:
            priority = 3
        items.append(dict(priority=priority, category=r["category"], id=r["id"], path=r["path"],
                          sha256=r["sha256"], signals="|".join(reasons) or "ordinary",
                          peer_count=len(r["related_hints"]), margin_px=r["margin_px"],
                          area_px2=r["box_area_px2"], pilot_trained=r["pilot_trained"],
                          decision="pending", comments=""))
    items.sort(key=lambda x: (x["priority"], -x["peer_count"], x["id"]))
    category_rank = Counter()
    for rank, item in enumerate(items, 1):
        category_rank[item["category"]] += 1
        item.update(rank=rank, category_rank=category_rank[item["category"]])
    return items, dict(area_cutoffs_px2=[low, high], priorities=Counter(x["priority"] for x in items),
                       signals=Counter(s for r in rows for s in r["queue_signals"]))


def capacities(rows):
    """Count only. No ranked eligibility list, random draws, or image allocation."""
    return {name: counts([r for r in rows if not r["pilot_trained"] and not r.get(key)])
            for name, key in (("unexposed", "pilot_trained"), ("without_direct", "direct_pilot_peers"),
                              ("without_component", "component_has_pilot"), ("isolated", "related_hints"))}


def projections(totals, capacity):
    result = []
    for name, inventory in totals.items():
        sizes = [inventory["classes"][k] for k in CLASSES]
        for pct in (20, 15, 10):
            products = [n*pct for n in sizes]
            val = [n//100 for n in products]
            remainder = (sum(products)+50)//100 - sum(val)
            for i in sorted(range(3), key=lambda k: -(products[k] % 100))[:remainder]:
                val[i] += 1
            train = [n-v for n, v in zip(sizes, val)]
            # The unique double-target frame may fall on either side. Endpoints are coupled.
            row = dict(basis=name, diagnostic_percent=pct)
            for side, nums in [("train", train), ("diagnostic", val)]:
                for k, n in zip(("live", "dead", "controls"), nums):
                    row[side+"_"+k] = n
                row[side+"_images"] = sum(nums)
                row[side+"_boxes_min"] = nums[0]+nums[1]
                row[side+"_boxes_max"] = nums[0]+nums[1]+inventory["multi"]
            for policy, limits in capacity[name].items():
                row[policy+"_headroom_min_by_class"] = min(limits["classes"][k]-v for k, v in zip(CLASSES, val))
            result.append(row)
    return result

def write_csv(path, rows):
    with path.open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def build(out):
    check(OUT.resolve() == OUT.absolute() and out.resolve().parent == OUT.absolute()
          and out.parent.absolute() == OUT.absolute() and not out.exists() and not out.is_symlink(),
          "use a fresh private directory immediately under artifacts/m1t3")
    rows, included, held, pins = reconcile()
    metadata = verify_source(rows)
    annotate(rows)
    graph = evidence_graph(rows)
    pending = [r for r in included if r["status"] == "provisional"]
    retained = [r for r in included if r["status"] == "retained"]
    queue, signals = review_queue(pending, graph)
    pools = {"r1_ceiling": included, "retained_only": retained}
    totals = {k: counts(v) for k, v in pools.items()}
    capacity = {k: capacities(v) for k, v in pools.items()}
    pilot = [r for r in rows if r["pilot_trained"]]
    pilot_entries = [dict(id=r["id"], pilot_index=r["pilot_index"], trained=r["pilot_trained"],
                          sha256=r["sha256"], status=r["status"]) for r in rows if r["pilot_index"] is not None]
    exposure = dict(proposed_80=pilot_entries, trained=counts(pilot),
                    r1=counts([r for r in included if r["pilot_trained"]]),
                    withheld=counts([r for r in held if r["pilot_trained"]]),
                    historical_validation="16 Spruce only. No VN validation in pilot.",
                    direct_peers_not_trained=counts([r for r in included if r["direct_pilot_peers"]
                                                    and not r["pilot_trained"]]))
    publisher = {}
    for split in ("train", "validation", "test"):
        subset = [r for r in included if r["source_split"] == split]
        publisher[split] = dict(r1=counts(subset), trained=counts([r for r in subset if r["pilot_trained"]]),
                                retained=counts([r for r in subset if r["status"] == "retained"]))
    summary = dict(revision="timber-development-readiness-r1", inputs=pins, metadata=metadata,
                   original=counts(rows), withheld=counts(held), provisional=counts(pending), **totals,
                   publisher=publisher, diagnostic_capacity_only=capacity, queue=signals,
                   exact_file_duplicates=0, exact_pixel_duplicates=0, verified_piece_ids=0,
                   training_approved=False, transfer_approved=False, split_created=False, holdouts_clear=False)
    check(len(queue) == len({q["id"] for q in queue}) == 883 and len(retained) == 323
          and len(pilot) == 76 and exposure["r1"]["images"] == 71, "R1 reconciliation")
    out.mkdir(mode=0o700)
    for name, obj in [("readiness-summary", summary), ("pilot-exposure", exposure), ("related-view-groups", graph)]:
        (out / (name+".json")).write_text(json.dumps(obj, sort_keys=True, indent=2, allow_nan=False)+"\n")
    with (out / "image-readiness.jsonl").open("x") as f:
        for r in rows:
            f.write(json.dumps(r, sort_keys=True, allow_nan=False)+"\n")
    write_csv(out / "provisional-review-queue.csv", queue)
    write_csv(out / "split-feasibility.csv", projections(totals, capacity))
    (out / "README.md").write_text("""# VNWoodKnot readiness R1 · private offline evidence

From the repository root, use a fresh directory under artifacts/m1t3.

```sh
qualification/.venv/bin/python -B qualification/timber_readiness.py artifacts/m1t3/readiness-check
(cd artifacts/m1t3/readiness-check && shasum -a 256 -c SHA256SUMS)
```

See the [engineering assessment](../../../docs/plan/visionq-v2-vnwoodknot-development-readiness.md).
Join source id and SHA-256 across files. Pilot indices are separate and zero is valid.
Original paths are relative to VNWoodKnot/ inside the pinned ZIP. Pixels are decoded RGB.
project_class is null for controls. intake_flags and review describe historical screening.
whole_knot_review holds the independent decision, if present. Only status describes R1.
Keep this queue immutable. Record future decisions separately. No data export or split.

Split rows are target counts using largest remainders in live/dead/control order.
Headroom is the smallest class capacity minus its respective demand across classes.
The single double-target image adds one box to exactly one side. No sampling performed.
""")
    (out / "outstanding-risks.md").write_text("""# Unresolved evidence

All piece identities remain unknown. Similarity edges are screening hints. Transitive
components include withheld bridges and may join unrelated grain. The likely overlap
546/549 escaped the screen. Preserve 169/1039 as a basename constraint. No group
establishes physical independence. Pilot exposure means actual training membership.

The publisher warning covers all dead images, including unmatched filenames. No blanket
clearance. Preserve all holds, original labels and splits. Review positives for both
classes and the whole rim. Confirm both absences in controls. Escalate ambiguity intact.
Neither the provisional queue nor the diagnostic projections confer approval.
Exclude this entire source family from the independent 150 and 300 piece cohorts.
""")
    manifest = out / "SHA256SUMS"
    manifest.write_text("".join(f"{sha(p)}  {p.name}\n" for p in sorted(out.iterdir())))
    print(out, sha(manifest))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    build(parser.parse_args().destination)
