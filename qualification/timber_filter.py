"""Apply the two whole-knot reviews to a new private development revision."""
import argparse
import json
from collections import Counter
from pathlib import Path

import timber_expansion as expansion
from intake import OUT, check, sha

EXPANDED = OUT / "timber-expanded"
FIRST = OUT / "timber-annotation-review"
DEAD = OUT / "timber-dead-review"
REVIEWS = {
    EXPANDED: "6d410ec57f9eb0bcedfaf0d2bf6289e00fd735a044b37e3852764f2048129e13",
    FIRST: "622e8ad0e26bcdc1be6b85a8ab684ef64769370b15cbd503fc23017321280609",
    DEAD: "b32662735992af857d36ab0112f6c6d26e99c285cc7fe6232e485a9f4bc7fd5c",
}


def verify(folder, expected):
    manifest = folder / "SHA256SUMS"
    check(sha(manifest) == expected, f"changed manifest {folder}")
    for line in manifest.read_text().splitlines():
        digest, name = line.split("  ", 1)
        check(sha(folder / name) == digest, f"changed evidence {name}")


def review_decisions(rows):
    sample = json.loads((FIRST / "retained-sample.json").read_text())
    check(sample["manifest_sha256"] == REVIEWS[EXPANDED], "wrong review sample")
    required = {
        "withheld": {r["id"] for r in rows if r["status"] == "quarantined"},
        "random": {i for s in sample["strata"] for i in s["ids"]},
        "targeted_multiple": set(sample["extra_multiple"]),
    }
    dead = {r["id"] for r in rows if r["category"] == "Dead Knot"}
    required["remaining_dead"] = dead - set(sample["display_order"])
    check(len(dead) == 496 and len(required["remaining_dead"]) == 290, "dead coverage")
    by_id = {r["id"]: r for r in rows}
    decisions = {}
    for folder, scopes in [(FIRST, ("withheld", "random", "targeted_multiple")), (DEAD, ("remaining_dead",))]:
        for line in (folder / "decisions.jsonl").read_text().splitlines():
            entry = json.loads(line)
            i, scope = entry["id"], entry["scope"]
            check(scope in scopes and i in required[scope] and i not in decisions, f"review membership {i}")
            row = by_id[i]
            for key in ("path", "sha256", "label_sha256", "category", "pilot_index", "intake_flags"):
                check(row[key] == entry[key], f"review mismatch {i} {key}")
            check(entry["source_boxes"] == len(row["boxes"]), f"box count {i}")
            decisions[i] = entry
    check(len(decisions) == 632 and set(decisions) == set.union(*required.values()), "review coverage")
    return decisions


def select(rows, decisions):
    for row in rows:
        i = row["id"]
        review = decisions.get(i)
        row["expanded_status"] = row.pop("status")
        row["whole_knot_review"] = review
        if i in (546, 549):
            row["likely_overlap_group"] = [546, 549]
        if review:
            row["status"] = "retained" if review["decision"] == "RETAIN" else "withheld"
        else:
            check(row["expanded_status"] != "quarantined" and row["category"] != "Dead Knot",
                  f"missing review {i}")
            row["status"] = "provisional"
    included = [r for r in rows if r["status"] != "withheld"]
    held = [r for r in rows if r["status"] == "withheld"]
    paused = {r["pilot_index"] for r in held if r["pilot_index"] is not None}
    check(paused == expansion.HOLDS | {93, 112, 113, 114, 119}, "pilot holds")
    check(any(r["pilot_index"] == 107 for r in included), "pilot 107")
    check({r["id"] for r in included} & {546, 549} == {549}, "overlap")
    return included, held


def build(destination):
    check(destination.resolve().parent == OUT.absolute() and not destination.exists(),
          f"choose a fresh directory directly under {OUT}")
    for folder, digest in REVIEWS.items():
        verify(folder, digest)
    check(sha(Path(expansion.__file__)) == "2d6f116577aa0cd4086b8a399540c2c49328b90d89578f1bbb418ac7d413465a",
          "changed expansion utility")
    original = json.loads((EXPANDED / "summary.json").read_text())
    for name, digest in original["inputs"].items():
        check(sha(Path(name)) == digest, f"changed original input {name}")
    rows = json.loads((EXPANDED / "inventory.json").read_text())
    decisions = review_decisions(rows)
    included, held = select(rows, decisions)
    categories = json.loads((EXPANDED / "candidate.coco.json").read_text())["categories"]
    summary = dict(original, revision="timber-filtered-r1", policy="Whole visible knot including defining rim",
                   manifests={folder.name: digest for folder, digest in REVIEWS.items()},
                   decisions=Counter(d["decision"] for d in decisions.values()),
                   candidate=expansion.counts(included), quarantine=expansion.counts(held))
    summary["source_counts"] = expansion.counts(rows)
    outputs = {"summary.json": summary, "lineage.json": rows, "exclusions.json": held,
               "candidate.coco.json": expansion.coco(included, categories)}
    destination.mkdir(mode=0o700)
    for name, payload in outputs.items():
        (destination / name).write_text(json.dumps(payload, sort_keys=True, indent=2) + "\n")
    sums = destination / "SHA256SUMS"
    sums.write_text("".join(f"{sha(destination / name)}  {name}\n" for name in sorted(outputs)))
    print(summary["candidate"], summary["decisions"], sha(sums))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    build(parser.parse_args().destination)
