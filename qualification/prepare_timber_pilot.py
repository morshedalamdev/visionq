"""Offline preparation for the 14 December pilot. Never included in the notebook."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import shutil

from PIL import Image

from timber_split import LOCATION, USE, assess, load, require, sha, training


ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / "artifacts/m1t3"
DECISION = "e5554d04b9412d410cabd8dddc6e9e4e8700bd140ad73535501a9e42f7288602"
PROPOSAL = "657574b6c042e0e31908aab9be917b4ab0a4ad4d8790ceee64f4b46ba7eca7ea"
R1 = "127086cde94588c51e85e272fc5bd2bf46fb3e780e98cfc2ea85fafb5abe2294"
VN_INTAKE = "49ba3909b535dd8f2b4cac59183ee1a6928a725c01f70b9c852f09d3ba917502"


def write(path, data):
    path.write_text(json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n")
    return {"path": path.name, "sha256": sha(path)}


def prepare_register(out):
    require(sha(ROOT / "docs/decision/visionq-v2-timber-pilot-reservation.md") == DECISION, "decision")
    proposal = LOCAL / "timber-custodian-review/proposed-exclusions.json"
    require(sha(proposal) == PROPOSAL, "custodian proposal")
    fixed = load(proposal)
    vn = LOCAL / "intake.jsonl"
    require(sha(vn) == VN_INTAKE, "VNWoodKnot collection")
    source = [json.loads(line) for line in vn.read_text().splitlines()]
    folders = LOCAL / "timber-validation"
    first, second = folders / "spruce-v1", folders / "spruce-r2"
    require(sha(second / "custodian.csv") == fixed["roster_sha256"], "roster")
    authors = load(first / "candidate.json")["authors"]
    faces = {}
    with (first / "dataset_spruce.csv").open() as stream:
        for r in csv.DictReader(stream, delimiter=";"):
            faces.setdefault(r["sample_name"], []).append(r["filename"])
    screened, selected = {}, {}
    for folder, expected in ((first, R1), (second, fixed["candidate_sha256"])):
        candidate = folder / "candidate.json"
        require(sha(candidate) == expected, "review freeze")
        reviewed = load(candidate)
        for name, digest in reviewed["evidence"].items():
            require(sha(folder / name) == digest, "review evidence")
        for row in reviewed["rows"]:
            board = row["board"]
            require(board not in screened and len(faces[board]) == 2, "board identity")
            image = folder / row["final"]
            require(sha(image) == row["final_sha256"], "reviewed image")
            with Image.open(image) as im:
                pixels = hashlib.sha256(im.convert("RGB").tobytes()).hexdigest()
            screened[board] = dict(piece_id=row["piece_id"], faces=sorted(faces[board]),
                                   capture=row["capture_id"], original=row["image_sha256"],
                                   converted=row["final_sha256"], rgb=pixels)
            if row["decision"] == "propose":
                selected[board] = (image, row)
    require(len(screened) == 64 and set(selected) == {r["board"] for r in fixed["records"]},
            "screened or selected boards changed")
    register = dict(decision=DECISION, proposal=PROPOSAL, scope=fixed["applies_to"], rule=fixed["rule"],
                    spruce_source=fixed["concept_doi"], spruce=screened,
                    vn_source="10.17632/vnst548g5n.1", vn_scope="all versions and derivatives",
                    vn_images=[(r["sha256"], r["pixels"]) for r in source])
    digest = write(out / "private-exclusions.json", register)["sha256"]
    return fixed, selected, authors, digest


def prepare_validation(valid, out):
    fixed, selected, authors, register = prepare_register(out)
    source = write(valid / "attribution.json", dict(
        title=fixed["dataset"], creators=authors, doi="10.5281/zenodo.16925468",
        license="https://creativecommons.org/licenses/by/4.0/",
        changes="BMP to PNG, polygons to boxes, one live envelope tightened after review.",
        grant="Public CC BY 4.0. No separate site-specific grant claimed.",
        intended_use=USE, location=LOCATION, training="VNWoodKnot v1, noncommercial only, no resale."))
    reservation = write(valid / "reservation.json", dict(
        status="prospective", date="2026-12-14", decision_sha256=DECISION,
        exclusions_sha256=register, proposal_sha256=PROPOSAL, roster_sha256=fixed["roster_sha256"],
        training_sha256=fixed["training_sha256"], qualification_150="pending", release_300="pending",
        scope="76/16 development only", excluded="64 screened Spruce boards and all VNWoodKnot"))
    boards = []
    for i, record in enumerate(fixed["records"], 1):
        image, row = selected[record["board"]]
        require(all(row[k] == record[k] for k in ("capture_id", "piece_id", "final_sha256",
                                                  "image_sha256", "annotation_sha256")), "identity")
        boxes = row["boxes"] if record["revision"] == "R1" else row["reviewed_boxes"]
        target = valid / f"board-{i:02}.png"
        shutil.copyfile(image, target)
        # Keep the actual board names, filenames and the full exposure register local.
        def token(field):
            return hashlib.sha256(record[field].encode()).hexdigest()
        boards.append(dict(kind="real", image=target.name, sha256=record["final_sha256"],
                           piece_id=token("piece_id"), capture_id=token("capture_id"),
                           source=fixed["dataset"], source_id=record["source"], owner=" · ".join(authors),
                           independent_source=True, source_evidence=source, permission_evidence=source,
                           permission_granted=True, use=USE, location=LOCATION,
                           reviewer="VisionQ M1 SWE and independent QA", reviewed=True,
                           group=record["group"], boxes=boxes, reviewed_knot_free=row["reviewed_knot_free"],
                           holdouts_clear=False, reservation_evidence=reservation))
    inventory = dict(kind="real", admission="prospective", boards=boards)
    write(valid / "validation-inventory.json", inventory)
    return inventory


def verify_local(out):
    """Run before handing off the two allowlisted directories. Keep the register local."""
    from pilot import verify_export
    data = out / "data"
    verify_export(data, load(data / "pilot-manifest.json"))
    proof = load(data / "valid/reservation.json")
    require(proof["decision_sha256"] == sha(ROOT / "docs/decision/visionq-v2-timber-pilot-reservation.md")
            and proof["exclusions_sha256"] == sha(out / "private-exclusions.json"),
            "decision or development register mismatch")
    # The original reviewed export has its own immutable checklist. Its
    # identity must remain verifiable after the active notebook evolves.
    code_manifest = ROOT / "qualification/kaggle/nano-code.sha256"
    if sha(out / "code.sha256") == "3028ec972c39b494161f8ca3e798e675dbc463618e411eac6231c61a3dd87254":
        code_manifest = out / "code/qualification/kaggle/nano-code.sha256"
        require(sha(code_manifest) == "7bdd354171646ae21906096b1836694b6e029a3bc080e07814a6c90445d0b379",
                "historical checklist mismatch")
    expected_code = {"code/" + line.split("  ", 1)[1]: line.split("  ", 1)[0]
                     for line in code_manifest.read_text().splitlines()}
    expected_code["code/qualification/kaggle/nano-code.sha256"] = sha(code_manifest)
    for folder in ("data", "code"):
        listing = out / (folder + ".sha256")
        names = {}
        for line in listing.read_text().splitlines():
            expected, name = line.split("  ", 1)
            require(name.startswith(folder + "/") and ".." not in Path(name).parts
                    and sha(out / name) == expected, "package freeze")
            require(name not in names, "duplicate manifest member")
            names[name] = expected
        if folder == "code":
            require(names == expected_code, "unexpected code bundle")
        paths = list((out / folder).rglob("*"))
        require(not any(p.is_symlink() for p in paths)
                and set(names) == {str(p.relative_to(out)) for p in paths if p.is_file()}, "file allowlist")


def build(out, images):

    meta = LOCAL / "timber-intake-r1"
    hashes = training(meta, images)
    out.mkdir(mode=0o700, exist_ok=False)
    root = out / "data"
    valid = root / "valid"
    valid.mkdir(parents=True)
    inventory = prepare_validation(valid, out)
    status, coco = assess(inventory, valid, hashes)
    require(status["ready"], str(status))
    val_coco = write(valid / "_annotations.coco.json", coco)
    for name in ("training-manifest.json", "train.coco.json"):
        shutil.copyfile(meta / name, root / name)
    files = {}
    for r in load(meta / "training-manifest.json")["images"]:
        name = r["path"]
        dest = root / "train" / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(images / name, dest)
        files[name] = {"sha256": r["sha256"]}
    shutil.copyfile(meta / "train.coco.json", root / "train/_annotations.coco.json")
    manifest = dict(train=dict(files=files, annotations_sha256=sha(meta / "train.coco.json")),
                    valid=dict(files={r["image"]: {"sha256": r["sha256"]} for r in inventory["boards"]},
                               annotations_sha256=val_coco["sha256"],
                               inventory_sha256=sha(valid / "validation-inventory.json")))
    write(root / "pilot-manifest.json", manifest)
    code = ROOT / "qualification/kaggle/nano-code.sha256"
    for line in code.read_text().splitlines() + [sha(code) + "  qualification/kaggle/nano-code.sha256"]:
        expected, name = line.split("  ", 1)
        require(name.startswith("qualification/") and ".." not in Path(name).parts
                and sha(ROOT / name) == expected, "code freeze")
        dest = out / "code" / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, dest)
    for folder in ("data", "code"):
        entries = sorted(p for p in (out / folder).rglob("*") if p.is_file())
        listing = out / (folder + ".sha256")
        listing.write_text("".join(f"{sha(p)}  {p.relative_to(out)}\n" for p in entries))
        print(folder, len(entries), sum(p.stat().st_size for p in entries), sha(listing))
    verify_local(out)
    print(status)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("training_images", type=Path)
    parser.add_argument("new_folder")
    args = parser.parse_args()
    require(Path(args.new_folder).name == args.new_folder and args.new_folder not in ("", ".."), "folder name")
    build(LOCAL / args.new_folder, args.training_images)
