# VisionQ detector qualification

The M4 Mac uses fixtures for application development and Pillow for local image intake. The packaging library checks wheel tags for the frozen detector runtime. The private GPU notebook has a separate hashed Linux lock for RF-DETR Nano. Local checks use the pinned image manifests and synthetic fixtures. They require no model download.

## Local verification

Run from the repository root.

```sh
uv sync --locked --project qualification
qualification/.venv/bin/python -B qualification/test_harness.py
qualification/.venv/bin/python -B qualification/test_timber_split.py
shasum -a 256 -c qualification/kaggle/nano-code.sha256
shasum -a 256 -c qualification/timber/local-freeze.sha256
```

Follow the [timber guide](timber/README.md) for offline assembly. Keep datasets, private exclusion evidence and reviewed labels out of source control. Use `intake.py` and `timber_training_intake.py` with authorized local copies. A changed package needs its own review and digests.

### Expanded timber inventory

With the private source archive, prior QA inventory, pilot records and
review ledger available locally, set `REVIEW_SHA256` to the digest in the
review handoff. Choose a fresh directory under the ignored artifact root.

```sh
output=artifacts/m1t3/timber-expanded-replay
qualification/.venv/bin/python -B qualification/timber_expansion.py "$REVIEW_SHA256" "$output"
(cd "$output" && shasum -a 256 -c SHA256SUMS)
```

The inventory joins each original to its review and records exclusions.
The COCO candidate points directly to ZIP member names. A similarity hit
prompts comparison and cannot establish a physical board identity. Keep
the entire source together for development. The command prepares metadata
only and leaves training, transfer and both formal evaluation sets closed.

### Whole-knot review

Use the frozen expanded inventory and both local review ledgers. Pass a
fresh directory under the private artifact root.

```sh
output=artifacts/m1t3/timber-filtered-r1-replay
qualification/.venv/bin/python -B qualification/timber_filter.py "$output"
(cd "$output" && shasum -a 256 -c SHA256SUMS)
```

`lineage.json` records the previous screen and any whole-knot review.
The COCO candidate keeps the original boxes for retained and provisional
images. `exclusions.json` lists every withheld image with its reason.
This revision creates no data split or training authorization.

## Reproducibility

The active bundle uses the detector-specific Python 3.13 runtime. The original reservation and the actual Version 2 pilot retain their own byte identities. Check the historical 22-entry manifest from its preserved root.

```sh
(cd artifacts/m1t3/reservation-original-freeze && shasum -a 256 -c qualification/timber/local-freeze.sha256)
(cd artifacts/m1t3/timber-reserved-r2 && shasum -a 256 -c data.sha256 code.sha256)
(cd artifacts/m1t3/nano-py313-candidate && shasum -a 256 -c freeze.sha256 code.sha256)
```

The active manifest describes current files. The [pilot record](../docs/plan/visionq-v2-m1t3-kaggle-pilots.md) identifies the original data and code. Historical SHA-256 values are evidence for those artifacts only.

## Approved evaluation environment

The notebook checks the host and CUDA operations, validates the export before loading a checkpoint, trains and checks reload. Keep the checkpoint on the approved host. `detector.py` supports separate CPU inference on an authorized evaluation host with the pinned RF-DETR runtime installed.

- `score.py select VALIDATION_RESULTS PROFILE` chooses per-class thresholds on development validation.
- `score.py evaluate QUALIFICATION_RESULTS PROFILE` checks the 150-piece cohort and reports per-class and clean-image results with uncertainty.
- `workload.py ROOT MIX CHECKPOINT PROFILE OUTPUT` takes a frozen 25-file mix, records a cold run and one warm-up, then records 20 alternating warm batches. Inspect all outcomes before computing timing. This isolated workload omits network, queue and persistence time. Measure the complete path again on the release host.

See the [qualification plan](../docs/plan/visionq-v2-m1t3-qualification.md) and [acceptance rules](../docs/decision/visionq-v2-m1t1-decision-record.md#5-approved-acceptance-targets).
