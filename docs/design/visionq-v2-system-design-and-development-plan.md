# VisionQ v2 system design and development plan

**Scope approved 15 December 2026.** VisionQ provides one image inspection workflow. A user selects a supported defect, submits 1–25 images and reviews localized detections and saved outcomes. The first profile covers close-up photographs of exposed, uncoated sawn timber. Results support human review. They cannot certify grade, structural safety or the absence of other defects.

## 1. Product scope

| User need | First-release behavior |
|---|---|
| Choose what to inspect | Show supported defect types with a description and the applicable surface. Apply the chosen defect type to every image in the batch. |
| Review images before submitting | Drag or select files, count them, preview the selection, and remove or replace individual files. For more than 25 files, show how many to remove and keep the selection editable. |
| Follow an inspection | Show batch and per-image progress. Preserve accepted results after refresh or restart. Continue processing the remaining images if an individual image fails. |
| Understand what was found | Show the original and marked-up image, class and score for each detection, and the batch counts. Show **No detections found** when a successful image has zero detections. |
| Recover from an error | Show a reason for each failed image. Retry recoverable failures individually. Explain how to replace and resubmit a file when it cannot be decoded or is unsupported. |

Use a single responsive view on desktop and mobile. Live knots and dead knots are separate choices backed by one two-class detector. Every image in a batch uses the same selected class. A filename links to its saved result. A batch ID or bookmark reopens the report.

For either class, draw one tight rectangle around each distinct visible knot, including its defining rim. A separation along that rim belongs inside the box. Exclude cracks extending away from the knot, stains, shadows, board joints and surrounding grain. A dark mark or crack alone is insufficient to identify a dead knot. At the image edge, use only the visible portion when the center and contour are clear enough to identify the knot and place the box consistently. Never estimate hidden extent.

**Project boundary.** Build v2 from scratch with its own source tree, schema, release configuration, and storage namespace. Follow the v1 patterns selected in the local repository structure guide. Develop v2 on `main`. The Project Manager approves the publication destination and any proposed reuse of v1 code or assets. Start with an authenticated cloud pilot. Public access and migration of v1 history require separate decisions.

**Post-launch scope.** The Project Manager confirmed solar-panel defect detection for a later v2 release on 7 December 2026. The proposed first solar profile detects cracks visible in close-up daylight photos. It will use the same selection, batch, and results workflow, with a separately qualified detector profile. The Project Manager will approve the supported defects, capture conditions, model, and acceptance targets before implementation. Thermal hotspots and electroluminescence-based cell inspection would each require their own capture and qualification decisions.

## 2. Model and technical stack

| Component | Responsibility |
|---|---|
| React, TypeScript, Vite | Selection, previews, ordered multipart upload, progress, comparison, saved results and retry. |
| FastAPI and Pydantic | Validate requests, enforce caller scope, commit jobs and serve stored results. Serve the built UI on the same origin. |
| PostgreSQL 19, psycopg, SQLAlchemy and Alembic | Persist batches, item state, attempts and retry receipts. Workers claim items with row locking and bounded leases. |
| Python worker and Pillow | Decode and orient one image at a time, apply the selected profile and render boxes in display coordinates. |
| RF-DETR Nano and PyTorch | Train on reviewed development images and return candidate boxes, scores and class IDs. Load one approved checkpoint per worker at deployment. |
| Private artifact storage | Store originals, attempt-specific overlays and checksums under generated keys. The local stack shares a Docker volume. |
| Docker Compose | Run the workspace, worker and private database. Use locked dependencies, pinned images and synthetic fixtures on the M4 Mac. |

The local worker currently produces **synthetic results**. Real inference requires a qualified checkpoint, versioned preprocessing, class thresholds and a tested runtime on the selected host.

## 3. Architecture and data flow

```mermaid
flowchart LR
    U[Browser] -->|Submit or retry| A[Workspace API]
    A -->|Persist ordered jobs| D[(PostgreSQL)]
    A -->|Stage originals| S[(Private artifacts)]
    D -->|Claim and lease| W[Inspection worker]
    S -->|Read original| W
    W -->|Write overlay| S
    W -->|Publish current attempt| D
    D -->|Read counts and items| A
    S -->|Read authorized images| A
    A -->|Progress and saved results| U
```

### Training and model handoff

1. Review image rights, annotation geometry and source groups. Keep related pieces and their derivatives together. Reserve independent qualification and release cohorts.
2. Use private Kaggle Free GPU notebooks for approved training and notebook qualification. Record hashes for data, code, runtime, base weights and resulting checkpoints. Check that validation ran, loss was finite and the saved weights reload with the correct label order.
3. Choose per-class thresholds on development validation data. Freeze those thresholds, preprocessing, class mapping and checkpoint digest before independent evaluation. Never tune on either acceptance cohort.
4. Integrate the approved detector behind the worker interface. Record the profile version with each batch so a retry uses its original profile. Validate the installed path on the approved host before release.

### Inspection data flow

1. The defect catalog describes the surface and the supported class. The API resolves the selected type to an immutable profile with the model digest, class mapping, preprocessing, threshold, and output format.
2. The API receives an ordered collection of 1–25 files. It validates the request, stages bounded image bytes in private storage, and assigns server-generated file identities. It durably commits the batch and its image records before returning an accepted job ID. Each valid image starts queued. An accepted file-level error has its own failed record.
3. The worker claims one queued item with a short database transaction. It reads the original, decodes it, runs RF-DETR, keeps detections for the selected class at the pinned threshold, and maps boxes back to the orientation and coordinates of the original viewer.
4. The worker writes the verified overlay under an immutable, attempt-specific key. It commits the detections and publishes the overlay reference only while its attempt still owns the item. Batch totals are calculated from saved outcomes. The browser reads those outcomes through the API.

## 4. User request flows

### Submit, inspect, and retry

```mermaid
sequenceDiagram
    actor User
    participant Web as Workspace
    participant API as FastAPI
    participant Store as PostgreSQL and private files
    participant Worker as Inspection worker
    User->>Web: Select defect, review 1–25 images, submit
    Web->>API: POST batch with idempotency key
    alt Request is valid
        API->>Store: Stage files and commit batch and item records
        API-->>Web: 202 Accepted with batch ID
        Worker->>Store: Claim next item with a lease
        Worker->>Worker: Run detector and prepare overlay
        Worker->>Store: Publish current attempt outcome
        Web->>API: Poll batch and load selected item
        API-->>Web: Saved summary, results, and artifact links
        opt The user retries a recoverable failure
            User->>Web: Retry one failed image
            Web->>API: POST item retry with idempotency key
            API->>Store: Queue the same item and profile
            API-->>Web: 202 with reserved attempt ID
        end
    else Request exceeds count or capacity limits
        API-->>Web: Validation error and correction details
        Web-->>User: Keep selected files available to edit
    end
```

The UI polls while items are queued or running and stops at a terminal state. Refreshing reopens the same saved batch. An identical submission retry with the same key returns the same batch. The API returns a conflict if the same caller reuses the key with different files or a different selection.

## 5. Data contracts and failure behavior

| Record | Persisted data |
|---|---|
| `batches` | Batch ID, caller, submission key, payload fingerprint, selected defect and creation time. |
| `batch_items` | Ordered file identity, original key and hash, state, attempt ID, lease, attempt count and saved result or error. |
| `item_retries` | Item, retry key and reserved attempt ID. A replay returns the same receipt. |
| Production profile, planned | Checkpoint digest, supported surface and classes, preprocessing and output versions, validation evidence and class thresholds. |

### Inspection states and counts

- `queued + running + processed + failed = submitted`. **Processed** counts successful items. **Finished** counts successful and failed items, so progress can read **12 of 25 finished** while separately showing any failures.
- **Images with detections** counts successfully processed images with at least one retained box. **Total detections** sums retained boxes across successful images. Processing success with zero boxes contributes to **Processed** and displays **No detections found**.
- A batch is **complete** when every item has a terminal state. The summary distinguishes all succeeded, partial failure, and all failed. An accepted retry can reopen the batch. The UI shows that the selected item is retrying and derives current counts from its new state.
- The worker atomically claims work with a lease and an attempt ID. Inference runs outside the claim transaction. Expired claims can be recovered within a bounded attempt limit. A late worker may publish a result only if its attempt still owns the item. Store a file durably before publishing a database reference to it, and clean unreferenced staging objects after interrupted submissions or attempts.
- An operator retry targets one recoverable failed item, uses the same original image and profile, and queues a new attempt. It permits no duplicate active attempt or duplicate successful result. A duplicate retry request resolves to the same accepted attempt.

### API surface

| Endpoint | Expected behavior |
|---|---|
| Defect catalog | The current client lists timber options. A future `GET /api/v1/defect-types` can serve activated profiles. |
| `POST /api/v1/batches` | One supported defect type and 1–25 ordered file parts. `202` returns the durable batch ID. `422` reports selection, count, or other validation errors. The over-count error includes `remove_count`. `413` reports a byte limit. `409` reports conflicting idempotency-key reuse. |
| `GET /api/v1/batches/{id}` | Returns current counts, progress, and a completion outcome. |
| `GET /api/v1/batches/{id}/items` | Lists ordered items with their saved statuses, detections, available artifacts, and retry eligibility. |
| `GET /api/v1/batches/{id}/items/{item_id}/original` and `GET /api/v1/batches/{id}/items/{item_id}/overlay` | Serve the authorized original or marked-up image when available. Reading a result never triggers inference. |
| `POST /api/v1/batches/{id}/items/{item_id}/retry` | Queues that recoverable failed image. Returns the retry receipt or the reason retry is unavailable. |

### Limits, privacy, and recovery

- Accept 1–25 still JPEG or PNG images for one selected defect, with 10 MiB per file and 128 MiB per multipart request body. Limit each decoded image to 4,096 pixels on either axis and 13 million pixels total. Enforce compatible body limits at ingress and the API. Derive type from the decoded content. Store files under generated IDs and use the original filename only as display metadata.
- Bind the development app to loopback. Require authenticated owner access on a shared host. Check authorization on every read and retry. Keep the database, worker, weights and files private.
- Record request ID, queue delay, duration, profile version and failure code. Exclude raw image content from logs. Agree on retention before hosting.
- Back up the database, referenced artifacts, configuration and model manifests together. Test restoration by reopening a batch and checking its images and counts. Preserve writes across rollback.

## 6. Development milestones

| Milestone | Deliverable | Status |
|---|---|---|
| M1 | Profile, local environment and independent detector qualification | The one-epoch training pilot passed. Accuracy, latency and host capacity remain open. |
| M2 | Batch upload, durable processing, results and individual retry | Verified with fixtures. Integrate the qualified detector before release acceptance. |
| M4 | Clean installation, real-image acceptance, owner isolation, recovery and release | Pending host selection and PM approval. |

Milestone identifiers stay stable for existing work. The one-epoch run used 76 training images and 16 validation boards. Its aggregate scores establish a development baseline only.

### Acceptance

- Evaluate 150 independent pieces for M1 (50 live-only, 50 dead-only, 50 knot-free). Reserve a separate 300 for M4 (100 in each group). Exclude development sources and related views from both.
- Require at least 90% precision and 85% recall **for each class** and at most 5% false alarms across knot-free images. Match boxes once per class at IoU ≥ 0.50. Count duplicates as false positives.
- Measure the cold start and 20 warm batches of 25 images. Require warm p95 ≤ 60 seconds from durable acceptance to saved terminal results, with all 25 successfully processed. Measure actual host RAM, device memory and end-to-end behavior on the release host.

## 7. Team workflow and lean QA

One engineer owns each approved task. Independent QA verifies the exact candidate using focused checks. Public checks use synthetic inputs. Keep private evaluation records and model assets out of the source distribution. The PM approves scope, private transfers, execution, cost, hosting and release.

## 8. Decisions for Project Manager approval

The next decision covers the expanded development inventory and independent holdout collection. Later decisions cover the exact training run, hosted audience and resource budget, application license, checkpoint delivery rights and publication destination. The existing timber pilot grants no broader distribution permission.
