"""One-epoch CUDA pilot for an approved, pre-staged development export."""
import argparse
import hashlib
import importlib.metadata
import json
import time
from pathlib import Path


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_export(root, manifest):
    """Enforce the locally verified split before model loading."""
    from timber_split import assess, load, require, training

    hashes = training(root, root / "train")
    require(digest(root / "train/_annotations.coco.json") == manifest["train"]["annotations_sha256"]
            == digest(root / "train.coco.json"), "export training annotations differ")
    records = load(root / "training-manifest.json")["images"]
    expected_files = {r["path"]: r["sha256"] for r in records}
    require({name: entry["sha256"] for name, entry in manifest["train"]["files"].items()} == expected_files,
            "export training membership differs")
    inventory = root / "valid/validation-inventory.json"
    require(digest(inventory) == manifest["valid"]["inventory_sha256"], "validation inventory differs")
    intake = load(inventory)
    result, expected = assess(intake, inventory.parent, hashes)
    require(result["ready"], f"validation blocked: {result}")
    annotations = root / "valid/_annotations.coco.json"
    require(digest(annotations) == manifest["valid"]["annotations_sha256"] and load(annotations) == expected,
            "export validation annotations differ")
    files = manifest["valid"]["files"]
    require({row["image"]: row["sha256"] for row in intake["boards"]} ==
            {name: entry["sha256"] for name, entry in files.items()}, "export validation membership differs")
    if result["admission"] == "prospective":
        require(digest(root / "pilot-manifest.json") ==
                "aaf6c4c8dcae3c29d2d5bb2ddb023dd058788dcf06b9c0a3a74de6c16239d78b",
                "pilot manifest differs from the reserved split")
        allowed = {"pilot-manifest.json", "training-manifest.json", "train.coco.json",
                   "train/_annotations.coco.json", "valid/validation-inventory.json",
                   "valid/_annotations.coco.json", "valid/reservation.json", "valid/attribution.json"}
        allowed.update("train/" + name for name in expected_files)
        allowed.update("valid/" + name for name in files)
        require(load(root / "pilot-manifest.json") == manifest, "unexpected manifest")
        actual = set()
        for path in root.rglob("*"):
            require(not path.is_symlink(), "unexpected package link")
            if not path.is_dir():
                actual.add(path.relative_to(root).as_posix())
        require(actual == allowed, "unexpected pilot files")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("root", "manifest", "checkpoint", "output"):
        parser.add_argument(field, type=Path)
    parser.add_argument("--manifest-sha256", required=True)
    args = parser.parse_args()
    if digest(args.manifest) != args.manifest_sha256:
        raise ValueError("Pilot manifest differs from approved digest")
    verify_export(args.root, json.loads(args.manifest.read_text()))
    if digest(args.checkpoint) != "d8d6b9ee57d4d0ed2b1f305163624712a0532cb7bce0c747317984fc5457440d":
        raise ValueError("Unexpected native Nano checkpoint")
    if importlib.metadata.version("rfdetr") != "1.13.0":
        raise RuntimeError("Expected RF-DETR 1.13.0")

    import torch
    from rfdetr import RFDETRNano

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA required for approved pilot")
    args.output.mkdir(parents=True, exist_ok=False)
    torch.cuda.reset_peak_memory_stats()
    start = time.monotonic()
    model = RFDETRNano(pretrain_weights=str(args.checkpoint.resolve()))
    model.train(dataset_dir=str(args.root.resolve()), output_dir=str(args.output.resolve()),
                epochs=1, batch_size=2, grad_accum_steps=8, device="cuda", seed=0,
                resolution=384, multi_scale="off", amp_dtype="fp16", tensorboard=False,
                wandb=False, num_workers=2, run_test=False, devices=1)
    torch.cuda.synchronize()
    metrics = dict(seconds=time.monotonic()-start, max_cuda_allocated=torch.cuda.max_memory_allocated(),
                   torch=str(torch.__version__), cuda=torch.version.cuda,
                   gpu=torch.cuda.get_device_name(), manifest=args.manifest_sha256,
                   checkpoints={p.name:digest(p) for p in args.output.glob("*.pth")})
    (args.output / "pilot.json").write_text(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
