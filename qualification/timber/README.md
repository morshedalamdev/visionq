# Timber pilot collection on the M4

## Prospective reservation for the 14 December development pilot

The PM authorized a separate local path for exactly 76 frozen training images and 16 reviewed Spruce boards. It records `admission=prospective` and `holdouts_clear=false`. No comparison has occurred. The exception ends if an existing or partial evaluation collection is discovered. Pause and require a custodian review in that case.

From the project root, use a fresh folder name under the ignored local artifact directory. The builder only reads the pinned project evidence and reviewed training copy. It performs no network or model operations.

```sh
PY=qualification/.venv/bin/python
WOOD=artifacts/m1t3/timber-reserved-r2/data/train
"$PY" -B qualification/prepare_timber_pilot.py "$WOOD" timber-local-rebuild
PYTHONPATH=qualification "$PY" -B -c 'from prepare_timber_pilot import LOCAL,verify_local; verify_local(LOCAL/"timber-local-rebuild")'
"$PY" -B qualification/test_timber_split.py
```

Run `verify_local` on the same frozen directory before a handoff. It checks the private exclusion digest against the pinned reservation, verifies preflight against the exact data and checks both file lists. Independently compare their hashes to the reviewed handoff. Keep `private-exclusions.json` and the source evidence local. Only the separate `data/` and `code/` contents may be proposed for PM review. The notebook requires separately approved input hashes and destinations. No transfer or execution follows from a successful local check.

The custodian checks future acquisitions against the entire VNWoodKnot source and all 64 screened Spruce boards including related views and derivatives. Verify both physical identity and content, quarantine uncertain matches, then compare again at the 150-piece qualification and disjoint 300-piece release freezes. The only change to the existing policy is the timing for this fixed pilot.

## Completed comparison procedure

Collect 16 close-ups, one per distinct physical board. Obtain six live-knot-only boards, five dead-knot-only boards and five reviewed knot-free boards. Use an exposed uncoated sawn face, diffuse light, sharp grain and complete knot edges. Assign a stable piece ID before capture and a unique capture ID. Use one orientation-normalized JPEG or PNG per board. Reserve this collection for pilot validation.

Keep real files and records together under the ignored local directory `artifacts/m1t3/timber-validation/`. Initialize a new inventory from `validation-inventory.json` only for a new collection. Add one completed `board-template.json` object to its boards array for each arrival. Paths are relative to the inventory. Use `shasum -a 256` on the final bytes of each image and evidence file.

* Identify the actual owner, source and stable source/lot ID. Keep a dated acquisition or capture record linking the piece and capture to an independent supply of physical boards. The reviewer checks provenance, including aliases and derivatives of VNWoodKnot, before recording independence. Filenames and distinct digests cannot establish physical independence.
* Keep affirmative permission evidence identifying the owner, permitted noncommercial validation use and private Kaggle processing location. Reference the locally retained evidence by path and digest. A collector records the permission grant only after checking its scope. Permission for a location is distinct from PM approval to transfer an exact export.
* The reviewer examines the entire face, records their identity and every retained knot in pixel `xywh` from top left (class 0 live, class 1 dead). Choose `live_only`, `dead_only` or `knot_free`. Only the last may have an empty box list and must have explicit negative review. Withhold mixed or ambiguous boards. Confirm `reviewed` once complete.
* Send the pilot source, piece IDs, capture IDs and image digests privately to the designated cohort custodian under the applicable permissions. The custodian checks the 150-piece qualification cohort and release holdout in place and returns a dated clearance receipt binding these identifiers to both checks. Store its path and digest and the custodian identity. Record `holdouts_clear` only after affirmative clearance. A missing receipt keeps a board ineligible. Keep sealed identifiers and images with the custodian.
* QA checks the referenced evidence for authenticity, scope and connection to the board. The validator checks record completeness, hashes, image dimensions, boxes, uniqueness and declared mix. A recorded declaration by itself cannot establish the truth of provenance or permission.

## Local verification

Run from the repository root. The second command exits 2 for an incomplete or rejected inventory and prints eligible counts, shortfalls and row errors.

```sh
PY=qualification/.venv/bin/python
R1=artifacts/m1t3/timber-intake-r1
WOOD=artifacts/m1t3/timber-reserved-r2/data/train
"$PY" qualification/timber_split.py "$R1" "$WOOD"
"$PY" qualification/timber_split.py "$R1" "$WOOD" artifacts/m1t3/timber-validation/validation-inventory.json
"$PY" qualification/test_timber_split.py
shasum -a 256 -c qualification/timber/local-freeze.sha256
```

The training check pins both QA-tested R1 files, checks each JPEG by digest at its original publisher path, and checks class and negative membership. Under a future approved export, the train COCO paths stay relative to train/, including publisher subset names. The pilot entry point checks the same R1 metadata, the exact train manifest file map, validation inventory, its corresponding COCO and validation file map before model loading. Keep originals and identifying evidence private. Review the exact future bundle, including redacted board-specific evidence receipts where needed, before requesting transfer approval. The local freeze is the developer handoff.
