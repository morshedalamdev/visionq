"""Model-free synthetic metadata. Only the explicit test path accepts these rows."""
from copy import deepcopy
from pathlib import Path
import tempfile

from PIL import Image

from timber_split import assess, LOCATION, MIX, sha, USE


def fixture(root):
    evidence = root / "synthetic-evidence.txt"
    evidence.write_text("Synthetic fixture only")
    ref = {"path": evidence.name, "sha256": sha(evidence)}
    boards = []
    for group, count in MIX.items():
        for _ in range(count):
            idx = len(boards)
            p = root / f"synthetic-{idx}.png"
            Image.new("RGB", (12, 12), (idx, 0, 0)).save(p)
            boxes = [] if group == "knot_free" else [dict(class_id=int(group == "dead_only"), xywh=[1,2,5,6])]
            boards.append(dict(kind="synthetic", image=p.name, sha256=sha(p), piece_id=f"S-board-{idx}",
                               capture_id=f"S-photo-{idx}", owner="Synthetic owner", source="Synthetic timber",
                               source_id="S-lot", independent_source=True, source_evidence=ref,
                               permission_granted=True, use=USE, location=LOCATION, permission_evidence=ref,
                               custodian="Synthetic custodian", holdouts_clear=True, custodian_evidence=ref,
                               reviewer="Synthetic reviewer", reviewed=True, group=group, boxes=boxes,
                               reviewed_knot_free=not boxes))
    return {"kind":"synthetic", "boards":boards}


def main(root):
    data = fixture(root)
    def check(rows):
        return assess(rows, root, set(), synthetic_test=True)[0]
    report = check(data)
    assert report["ready"] and report["eligible"] == MIX
    first = data["boards"][0]
    changes = {
        "duplicate board": {"piece_id":first["piece_id"].lower()},
        "duplicate image": {"image":first["image"], "sha256":first["sha256"]},
        "duplicate capture": {"capture_id":first["capture_id"]},
        "training source": {"source_id":"doi:10.17632/vnst548g5n.1"},
        "permission missing": {"permission_granted":False},
        "location mismatch": {"location":"other"},
        "wrong mix": {"group":"dead_only","boxes":[dict(class_id=1, xywh=[1,1,5,5])]},
        "cohort unresolved": {"holdouts_clear":False},
        "unreviewed": {"reviewed":False},
        "missing evidence": {"source_evidence":{"path":"absent","sha256":"?"}},
        "outside image": {"boxes":[dict(class_id=0, xywh=[10,1,5,5])]},
    }
    for reason, change in changes.items():
        run = deepcopy(data)
        run["boards"][1].update(change)
        assert not check(run)["ready"], reason
    assert not assess(data, root, {first["sha256"]}, synthetic_test=True)[0]["ready"]
    try:
        assess(data, root, set())
    except ValueError:
        pass
    else:
        raise AssertionError("real intake accepted synthetic inventory")
    mixed = dict(data, kind="real")
    actual, _ = assess(mixed, root, set())
    assert not actual["ready"] and sum(actual["eligible"].values()) == 0
    print("Synthetic 6/5/5 passed. Rejection controls passed:", ", ".join(changes),
          "training image overlap, synthetic inventory and synthetic rows in real intake.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        main(Path(directory))
