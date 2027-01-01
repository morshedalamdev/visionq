"""Build the approved eight offline observation packages from pinned technical records."""
import argparse
import csv
import io
import json
import os
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile

from PIL import Image

from timber_review_workspace import (ARCHIVE, CONTROL, OUT, PINS, QUEUE, READY, SHEET_SIZE, SIDE,
                                     TEMPLATE, check, digest, sha, write)

DEST = OUT / "timber-355-preparation"
INDEX = OUT / "timber-review-02-11/SHA256SUMS"
INPUTS = {
    QUEUE: PINS[QUEUE],
    INDEX: "f8e49d0c6a136697731a9cb94fc099e61c8a04c7d5ec8c096a90e10fc087dbaa",
    ARCHIVE: "ae0b6a29c45aa0cc827b93f4b3ebf111d2a8d6160fd5199c09eee9dee3b4e91a",
    READY / "SHA256SUMS": PINS[READY / "SHA256SUMS"],
    OUT / "intake.jsonl": "49ba3909b535dd8f2b4cac59183ee1a6928a725c01f70b9c852f09d3ba917502",
    TEMPLATE: "cfbc0f058f1508571582374adc48c62dbd74c01910fef709c6c9f6c0f7119980",
}
ORDER = "3c93c4cf3fa1bd38e470c6723a7d5584cb3d9a9131a47c71ef6e2275cb7595af"
PAGE = TEMPLATE.with_name("observe.html")
SCHEMA = "observations-v1"
BLANK = dict(status="PENDING", reviewer="", finding="", location="", evidence="", limits="", reviewed_at=None)


def verified(path, expected):
    check(not path.is_symlink() and sha(path) == expected, f"changed {path}")


def member(manifest, name):
    matches = [s.split("  ", 1)[0] for s in manifest.read_text().splitlines() if s.endswith("  " + name)]
    check(len(matches) == 1, f"manifest membership {name}")
    path = manifest.parent / name
    verified(path, matches[0])
    return path


def population():
    for path, pin in INPUTS.items():
        verified(path, pin)
    with QUEUE.open(newline="") as stream:
        queue = list(csv.DictReader(stream))
    for key in ("id", "path", "sha256"):
        check(len(queue) == len({r[key] for r in queue}) == 883, f"queue uniqueness {key}")
    selected = [r for r in queue if r["category"] == CONTROL and 101 <= int(r["category_rank"]) <= 455]
    check([int(r["category_rank"]) for r in selected] == list(range(101, 456)), "control ranks")
    check(digest("".join(r["sha256"]+"\n" for r in selected).encode("ascii")) == ORDER, "ordered JPEGs")

    # Use technical intake and group evidence only. Never import a prior assessment.
    def technical(name):
        return json.loads(member(READY/"SHA256SUMS", name).read_text())

    links = technical("related-view-groups.json")
    peers = defaultdict(set)
    for a, b in [p["ids"] for p in links["pairs"]] + [links["constraints"]["likely_overlap"]]:
        peers[a].add(b)
        peers[b].add(a)
    groups = {i: g for g in links["sensitivity_components"] for i in g["members"]}
    pilot = {p["id"]: p for p in technical("pilot-exposure.json")["proposed_80"]}
    trained = {i for i in pilot if pilot[i]["trained"]}
    with (OUT/"intake.jsonl").open() as f:
        intake = {r["path"]: r for r in map(json.loads, f)}
    windows = defaultdict(list)
    for q in selected:
        i, rank = int(q["id"]), int(q["category_rank"])
        r = intake[q["path"]]
        check(q["decision"] == "pending" and not q["comments"] and q["category"] == r["category"]
              and r["sha256"] == q["sha256"] and not r["boxes"] and r["label_sha256"] is None,
              "queue and intake")
        check(len(peers[i]) == int(q["peer_count"]) and str(i in trained) == q["pilot_trained"]
              and (i not in pilot or pilot[i]["sha256"] == q["sha256"]), "exposure or grouping")
        g = groups.get(i, {})
        windows[(rank-1)//50+1].append(dict(
            queue=q, pixels=r["pixels"], intake_flags=r["exclusions"], piece_id=r["piece_id"],
            group_hint=r["group_hint"], component=g.get("key"), component_has_pilot=bool(g.get("pilot_count")),
            related_hints=sorted(peers[i]), direct_pilot_peers=sorted(peers[i] & trained),
            pilot_index=pilot.get(i, {}).get("pilot_index"), pilot_trained=i in trained))
    check(sum(r["pilot_trained"] for rows in windows.values() for r in rows) == 19, "pilot count")
    check(len({r["pixels"] for rows in windows.values() for r in rows}) == 355, "duplicate pixels")
    for number, rows in windows.items():
        name = f"../timber-annotation-workspace-r1-batch-{number:02}/SHA256SUMS"
        pending = member(member(INDEX, name), "private/pending-ledger.json")
        keys = {int(r["queue"]["id"]) for r in rows}
        ledger = [r for r in json.loads(pending.read_text())["records"] if r["source_id"] in keys]
        check(len(ledger) == len(keys) == (5 if number == 10 else 50), "source window")
        for row, entry in zip(rows, ledger, strict=True):
            q = row["queue"]
            check(entry["source_id"] == int(q["id"]) and entry["source_sha256"] == q["sha256"]
                  and entry["source_path"] == q["path"] and entry["decision"] == "PENDING"
                  and entry["annotation_member"] is None and entry["annotation_sha256"] is None,
                  "ledger mismatch")
            row["original_review_id"] = entry["review_id"]
            row["archive_member"] = "VNWoodKnot/" + q["path"]
            row["review_id"] = "I" + digest((ORDER+q["path"]).encode())[:10].upper()
    for field in ("original_review_id", "review_id"):
        check(len({r[field] for rows in windows.values() for r in rows}) == 355, "ID collision")
    return windows


def original(z, members, labels, row):
    name = row["archive_member"]
    check(members[name] == 1 and name[:-4].casefold() not in labels, "member or sidecar")
    raw = z.read(name)
    check(digest(raw) == row["queue"]["sha256"], "image digest")
    with Image.open(io.BytesIO(raw)) as im:
        check(im.format == "JPEG" and im.mode == "RGB" and im.size == (SIDE, SIDE)
              and digest(im.tobytes()) == row["pixels"], "RGB or dimensions")
        check(not im.getexif() and im.applist == [("APP0", bytes.fromhex("4a46494600010100000100010000"))]
              and raw.endswith(b"\xff\xd9"), "unexpected JPEG metadata")
    return raw


def manifest(folder, files, path):
    path.write_text("".join(f"{sha(p)}  {p.relative_to(folder)}\n" for p in sorted(files)))


def build(root, windows):
    style = TEMPLATE.read_text().split("<style>")[1].split("</style>")[0]
    template = PAGE.read_text().replace("__STYLE__", style)
    inventory = []
    with ZipFile(ARCHIVE) as z:
        members = Counter(z.namelist())
        labels = {n[:-4].casefold() for n in z.namelist() if n.casefold().endswith(".txt")}
        for number, rows in windows.items():
            ids = [r["review_id"] for r in rows]
            binding = digest((SCHEMA+"\n"+"".join(r["review_id"]+" "+r["queue"]["sha256"]+"\n"
                                                  for r in rows)).encode())
            name = "Set-" + binding[:8].upper()
            package, private = root/"packages"/name, root/"private"/name
            (package/"originals").mkdir(parents=True)
            private.mkdir(parents=True)
            for row in rows:
                (package/"originals"/(row["review_id"]+".jpg")).write_bytes(original(z, members, labels, row))
            model = dict(schema=SCHEMA, batch=binding, ids=ids, blank=BLANK, sheetSize=SHEET_SIZE)
            (package/"index.html").write_text(template.replace("__BATCH_DATA__", json.dumps(model)))
            (package/"GUIDE.md").write_text(GUIDE)
            write(private/"crosswalk.json", dict(batch=binding, source_window=number, records=rows))
            write(private/"pending.json", dict(schema=SCHEMA, batch=binding,
                  records=[dict(review_id=k, **BLANK) for k in ids]))
            files = [p for d in (private, package) for p in d.rglob("*") if p.is_file()]
            manifest(root, files, private/"SHA256SUMS")
            inventory.append(dict(window=number, package=name, count=len(rows), fingerprint=binding,
                                  ranks=[int(r["queue"]["category_rank"]) for r in (rows[0], rows[-1])],
                                  trained=sum(r["pilot_trained"] for r in rows),
                                  manifest=sha(private/"SHA256SUMS")))
    write(root/"inventory.json", dict(ordered_sha256=ORDER, inputs={str(p):d for p,d in INPUTS.items()},
          utility=sha(Path(__file__)), template=sha(PAGE), packages=inventory))
    manifest(root, [p for p in root.rglob("*") if p.is_file()], root/"SHA256SUMS")


GUIDE = """# Timber observations

Open index.html locally in a current Chrome browser with JavaScript enabled.
Keep this folder intact and offline. Work in order. Use the image ID to report
any issue. Stop on a missing image. Thumbnails and Fit frame aid navigation.

For each photograph choose 1:1 at 100% zoom. Scroll in overlapping passes over
the entire 1500 × 1500 frame. Check every edge and corner. Open original also
gives direct access. Look independently for both live and dead knots.

Record the area inspected and visible evidence. Describe each possible body,
its center, defining outer rim, separation along the rim and landmarks. Trace
fibre continuity or interruption. Distinguish a returning socket from a lifted
chip, shadow or tear. Darkness, staining or a crack alone cannot establish a
dead knot. Distinguish the rim from extended cracks, joints and nearby grain.
At an edge use only visible extent. Never estimate a hidden part.

Record uncertainty about any class, count, boundary, attachment or possible
feature. Use Uncertain for unresolved cases and Unusable view for a severe
fragment or an unreadable view. Refer uncertainties by image ID. Choose
Neither class visible only after examining the whole frame with no unresolved
feature. Use the evidence field to describe multiple findings. Enter any
limitations or state none. Leave uninspected frames pending.

Save in session records your observation in memory with a UTC timestamp.
After every 10 completed observations, before any interruption and at completion
(including a short final group), choose Export JSON. Then choose Confirm JSON
and select that exact download. Wait for Checkpoint confirmed. Keep the file
and its displayed SHA-256 separately in private storage outside this folder.
If the download is blocked or confirmation fails, stay on the page and retry.
Closing or reloading discards memory. Do not edit or merge downloaded files.

To resume, reopen this page, select Resume JSON and choose the latest confirmed
file for this set. Compare the displayed SHA-256 with your separate record.
Stop on a mismatch. Verify the count. The first pending frame opens, or the
first frame if complete. Return only the confirmed export and recorded digest
through the authorized local process.
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output", type=Path, help="new workspace or workspace-<suffix> in the preparation root")
    args = ap.parse_args()
    os.umask(0o077)
    out = args.output.absolute()
    base = DEST.absolute()
    check(base == base.resolve(strict=True) and out.parent == base and
          (out.name == "workspace" or out.name.startswith("workspace-")), "unsafe destination")
    check(not out.exists() and not out.is_symlink(), "existing destination")
    windows = population()
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        build(Path(tmp), windows)
        check(not out.exists() and not out.is_symlink(), "existing destination")
        Path(tmp).rename(out)
    print(sha(out/"SHA256SUMS"), out)


if __name__ == "__main__":
    main()
