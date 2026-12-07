# VisionQ v2 system design and development plan

**Status** · Proposed for Project Manager approval

**Date** · 6 December 2026

**Release target** · An open-source, self-hostable web application with one inspection workspace and a text chat panel

## 1. Product scope

VisionQ v2 helps users inspect images of a supported surface and understand how to use the inspection results. The first release supports one surface material and a small set of validated defect types. The user selects one defect type per submission, uploads **1–25 images together**, and receives an image-by-image and batch-level report. A text chat panel in the same workspace answers questions using approved VisionQ help and surface-defect documentation.

| User need | First-release behavior |
|---|---|
| Choose what to inspect | Show supported defect types with a description and the applicable surface. Apply the chosen defect type to every image in the batch. |
| Review images before submitting | Drag or select files, count them, preview the selection, and remove or replace individual files. For more than 25 files, show how many to remove and keep the selection editable. |
| Follow an inspection | Show batch and per-image progress. Preserve accepted results after refresh or restart. Continue processing the remaining images if an individual image fails. |
| Understand what was found | Show the original and marked-up image, class and score for each detection, and the batch counts. Show **No detections found** when a successful image has zero detections. |
| Recover from an error | Show a reason for each failed image. Retry recoverable failures individually. Explain how to replace and resubmit a file when it cannot be decoded or is unsupported. |
| Ask a question | Type a plain-text question and ask a follow-up in the same conversation. When the help content is insufficient, say so. View findings for a particular image in the inspection results. |

**Workspace layout.** The batch and image viewer occupy the main desktop area, with Chat beside them. Smaller screens use Inspection and Chat tabs within the same workspace. Switching tabs preserves the current batch and conversation. The chat panel accepts text only. A future **Ask about this batch** action would require separate approval and would use authorized saved results.

**Project boundary.** Build v2 from scratch with its own source tree, schema, release configuration, and storage namespace. Follow the v1 patterns selected in the local repository structure guide. Develop v2 on `main`. The Project Manager approves the publication destination and any proposed reuse of v1 code or assets. The first release aims for self-hosting and a private pilot. Public hosting and migration of v1 history require separate decisions.

**Post-launch scope.** The Project Manager confirmed solar-panel defect detection for a later v2 release on 7 December 2026. The proposed first solar profile detects cracks visible in close-up daylight photos. It will use the same selection, batch, and results workflow, with a separately qualified detector profile. The Project Manager will approve the supported defects, capture conditions, model, and acceptance targets before implementation. Thermal hotspots and electroluminescence-based cell inspection would each require their own capture and qualification decisions.

## 2. Model and technical stack

| Layer | Proposed choice | Responsibility and rationale |
|---|---|---|
| Web workspace | React 19.3, TypeScript, and Vite | One interface for file selection, batch progress, image viewing, and text chat. Use an accessible file picker alongside drag and drop. |
| Application API | Python, FastAPI, and Pydantic | Validate uploads and text messages, enforce access, and expose typed batch and chat responses. Serve the UI and API through one origin. |
| Persistence | PostgreSQL 19 and Alembic | Track jobs, image attempts, detections, conversations, and help content. PostgreSQL can also support the small inspection queue and initial document search. Start from a fresh v2 schema. |
| Files and imaging | Private filesystem volume and Pillow | Validate supported images, normalize display orientation, generate marked-up previews, and store file references in PostgreSQL. A single-host release can use a mounted volume. |
| Inspection | One Python worker with **RF-DETR Nano**, using the Apache-licensed `rfdetr` package and PyTorch | Fine-tune the detector on the first surface. The released checkpoint is a starting point and needs product-specific training and acceptance. Use the measured CPU inference path. Qualify ONNX Runtime later if it offers a useful speed or deployment benefit while preserving results. |
| Chat | **Gemma 4 E2B-it** in a private local generation service using Transformers/PyTorch as the initial candidate | Produce short answers from retrieved help passages and recent conversation context. A separate process isolates memory and failures from the API and inspection worker. Use the text generation interface and start with one active generation and thinking mode disabled. |
| Chat retrieval (RAG) | Versioned Markdown help content indexed with PostgreSQL full-text search | Retrieve relevant passages from reviewed documentation before generating an answer. Add semantic retrieval only if representative questions expose gaps in text search. |
| Packaging | Docker Engine and Docker Compose | Reproduce the web API, database, worker, artifact storage, and model configuration. Pin dependencies, model revisions, and tested container digests. |
| QA and CI | Pytest, Vitest, and a small Playwright smoke suite | Verify application behavior and frontend contracts with fixtures. Reserve real checkpoints, representative private data, and host measurements for targeted product acceptance. |

**Detector decision.** Start with RF-DETR Nano. Use RF-DETR Small or a rights-cleared challenger only if Nano misses the agreed quality or speed targets. A YOLO checkpoint is an alternative for the same detector role. Keep only the selected detector in the first release. The cited RF-DETR release version is `1.13.0`. The VisionQ checkpoint will have its own version and digest. [RF-DETR release](https://github.com/roboflow/rf-detr/releases/tag/1.13.0) · [RF-DETR licensing](https://github.com/roboflow/rf-detr#licensing)

**Chat decision.** Gemma 4 E2B-it is the recommended first candidate if the Project Manager accepts Apache-licensed open weights and Google’s training disclosure. Its smaller text weight file makes it the first Gemma candidate for a host shared with inspection. Use Apertus v1.1 4B Instruct if the release requires more open training provenance. Consider Gemma 4 E4B-it only if E2B misses the answer-quality target and E4B improves the result within the host budget. Qwen, llama.cpp, and vLLM are optional alternatives outside the required stack. [Gemma model card](https://huggingface.co/google/gemma-4-E2B-it) · [E2B 4-bit weights](https://huggingface.co/google/gemma-4-E2B-it-qat-q4_0-gguf/tree/main) · [Apertus model card](https://huggingface.co/swiss-ai/Apertus-v1.1-4B-Instruct) · [Open Source AI Definition](https://opensource.org/ai/open-source-ai-definition)

**Version policy.** Use current stable releases that work together on the selected hosts. Lock the exact Python environment, frontend dependencies, model revisions, precision or quantization settings, and container images after the first qualification. A GGUF file requires a compatible serving runtime. Measure the actual Transformers artifact and execution settings if that is the selected path. Release documentation distinguishes native Apple Silicon execution, Linux container execution, and any optional accelerated host. [React releases](https://react.dev/versions) · [Vite releases](https://github.com/vitejs/vite/releases) · [FastAPI releases](https://github.com/fastapi/fastapi/releases) · [PostgreSQL versions](https://www.postgresql.org/support/versioning/)

**Hardware qualification.** Start on the 16 GiB MacBook Air. The standard Gemma E2B safetensors file is approximately 10.2 GB on disk. The model process, inference cache, detector, database, and container overhead all count toward the measured memory budget. Test cold startup, warm answers, and a concurrent 25-image job. If the initial profile exceeds the agreed budget, qualify a compatible quantized build or a smaller approved model before release. Treat any reuse of the CPU-only Azure VM as a separate target with its own measured profile. [Transformers text inference](https://huggingface.co/docs/transformers/model_doc/gemma4#gemma4forcausallm) · [Gemma weight files](https://huggingface.co/google/gemma-4-E2B-it/tree/main)

## 3. Architecture and data flow

```mermaid
flowchart LR
    Browser["One workspace<br/>Inspection and Chat"]
    API["FastAPI<br/>validation and access"]
    DB[("PostgreSQL<br/>jobs, results, messages, help index")]
    Files[("Private files<br/>originals and overlays")]
    Worker["Inspection worker<br/>RF-DETR Nano"]
    Chat["Chat service<br/>Gemma 4 E2B-it candidate"]
    Docs["Reviewed help and defect docs"]
    Browser <-->|"Uploads, status, images, text"| API
    API <-->|"Job records, help search, messages"| DB
    API <-->|"Store and serve authorized artifacts"| Files
    DB <-->|"Claim item, record outcome"| Worker
    Files <-->|"Read original, write overlay"| Worker
    API <-->|"Question, passages, answer"| Chat
    Docs -->|"Versioned indexing"| DB
```

The browser uses the application API for both workflows. The worker owns detector execution, and the chat service generates text from the context supplied by the API. PostgreSQL is the source of truth for progress, detections, and chat history. The private volume holds the images. The model services are reachable only through the application’s private service boundary.

### Inspection data flow

1. The defect catalog describes the surface and the supported class. The API resolves the selected type to an immutable profile with the model digest, class mapping, preprocessing, threshold, and output format.
2. The API receives an ordered collection of 1–25 files. It validates the request, stages bounded image bytes in private storage, and assigns server-generated file identities. It durably commits the batch and its image records before returning an accepted job ID. Each valid image starts queued. An accepted file-level error has its own failed record.
3. The worker claims one queued item with a short database transaction. It reads the original, decodes it, runs RF-DETR, keeps detections for the selected class at the pinned threshold, and maps boxes back to the orientation and coordinates of the original viewer.
4. The worker writes the verified overlay under an immutable, attempt-specific key. It commits the detections and publishes the overlay reference only while its attempt still owns the item. Batch totals are calculated from saved outcomes. The browser reads those outcomes through the API.

### Chat data flow

**Project Manager decision, 7 December 2026.** Use retrieval-augmented generation (RAG) for v2 Chat and omit the Model Context Protocol (MCP). FastAPI handles retrieval and calls the local chat model directly.

1. The API accepts a text message for an authorized conversation. The application limits input length and uses a bounded block of recent conversation history.
2. The API searches the approved help index and gathers relevant published passages. If the evidence is insufficient, it returns a short, explicit fallback. Questions about a particular inspection direct the user to the results area.
3. The private chat service receives the user text, recent context, and selected passages. The API reserves room for the answer within the model’s context budget. It buffers the model output, checks that any returned source references came from the selected passages, and saves the result with the help, model, and prompt versions.
4. The browser renders the answer as escaped plain text. The service receives no uploaded image or inspection record. A chat timeout returns a recoverable error and leaves the inspection session available.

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
            API-->>Web: Accepted with current item state
        end
    else Request exceeds count or capacity limits
        API-->>Web: Validation error and correction details
        Web-->>User: Keep selected files available to edit
    end
```

The UI polls while items are queued or running and stops at a terminal state. Refreshing reopens the same saved batch. An identical submission retry with the same key returns the same batch. The API returns a conflict if the same caller reuses the key with different files or a different selection.

### Ask and follow up

```mermaid
sequenceDiagram
    actor User
    participant Web as Workspace chat panel
    participant API as FastAPI
    participant DB as Help index and conversation store
    participant Chat as Local chat service
    User->>Web: Type a question or follow-up
    Web->>API: POST text message
    API->>DB: Save turn and retrieve approved help and recent history
    alt Relevant documentation is available
        API->>Chat: Request a bounded answer
        Chat-->>API: Candidate text and source references
        API->>API: Check output and source references
        API->>DB: Save final answer or recoverable failure
    else Evidence is insufficient
        API->>DB: Save a short abstention
    end
    API-->>Web: Render final plain-text outcome
```

The API identifies each message attempt so a client retry can recover the saved response and avoid duplicate turns. The first release returns checked text as a complete response. Streaming can be revisited if measured waiting time warrants it.

## 5. Data contracts and failure behavior

| Record | Key data |
|---|---|
| `inspection_profiles` | Surface, defect ID and display description, model and weights digest, class ID, preprocessing and output format versions, threshold, validation reference, and active status. |
| `batches` | Batch ID, owner, profile ID and version, submission key and payload fingerprint, creation time, and number submitted. |
| `batch_items` | Batch ID, stable item ID, submission order, display filename, original file reference where accepted, status, retry eligibility, and public failure reason. |
| `inspection_attempts` | Item ID, attempt ID and number, lease expiry, start and finish times, model execution outcome, and selected result reference. |
| `detections` and artifact metadata | Item and completed attempt IDs, class, score, bounding box, original dimensions, and references and checksums for the original and marked-up image. |
| `conversations` and `messages` | Owner, ordered text turns, stable message ID, outcome, selected help references, model and prompt versions, and timing. |
| `help_documents` and `help_passages` | Reviewed document, stable section ID, published revision, source title, passage text, and search data. |

### Inspection states and counts

- `queued + running + succeeded + failed = submitted`. **Processed** counts successful items. **Finished** counts successful and failed items, so progress can read **12 of 25 finished** while separately showing any failures.
- **Images with detections** counts successfully processed images with at least one retained box. **Total detections** sums retained boxes across successful images. Processing success with zero boxes contributes to **Processed** and displays **No detections found**.
- A batch is **complete** when every item has a terminal state. The summary distinguishes all succeeded, partial failure, and all failed. An accepted retry can reopen the batch. The UI shows that the selected item is retrying and derives current counts from its new state.
- The worker atomically claims work with a lease and an attempt ID. Inference runs outside the claim transaction. Expired claims can be recovered within a bounded attempt limit. A late worker may publish a result only if its attempt still owns the item. Store a file durably before publishing a database reference to it, and clean unreferenced staging objects after interrupted submissions or attempts.
- An operator retry targets one recoverable failed item, uses the same original image and profile, and queues a new attempt. It permits no duplicate active attempt or duplicate successful result. A duplicate retry request resolves to the same accepted attempt.

### API surface

| Endpoint | Expected behavior |
|---|---|
| `GET /api/v1/defect-types` | Lists active supported options and surface descriptions. |
| `POST /api/v1/batches` | One supported defect type and 1–25 ordered file parts. `202` returns the durable batch ID. `422` reports selection, count, or other validation errors. The over-count error includes `remove_count`. `413` reports a byte limit. `409` reports conflicting idempotency-key reuse. |
| `GET /api/v1/batches/{id}` | Returns current counts, progress, and a completion outcome. |
| `GET /api/v1/batches/{id}/items` | Lists ordered items with their saved statuses, detections, available artifacts, and retry eligibility. |
| `GET /api/v1/batches/{id}/items/{item_id}/original` and `GET /api/v1/batches/{id}/items/{item_id}/overlay` | Serve the authorized original or marked-up image when available. Reading a result never triggers inference. |
| `POST /api/v1/batches/{id}/items/{item_id}/retry` | Queues that recoverable failed image. Returns the new state or the reason retry is unavailable. |
| `POST /api/v1/conversations` and `GET /api/v1/conversations/{id}` | Open a conversation and reload its saved history. |
| `POST /api/v1/conversations/{id}/messages` | Accepts text only. Returns the checked answer, an abstention, or a recoverable error. |

### Limits, privacy, and recovery

- Use JPEG and PNG as the proposed initial formats. Confirm maximum bytes per file, aggregate request bytes, and decoded pixels in M1. Enforce compatible body limits at ingress and the API. Derive type from the decoded content. Store files under generated IDs and use the original filename only as display metadata.
- In single-user local mode, bind the application to loopback. A shared pilot requires authenticated access and owner-scoped batch, file, retry, and conversation queries. Keep the database, model service, and artifact volume private. Apply bounded request sizes and generation concurrency to keep both workflows responsive.
- Record request IDs, queue delay, processing and answer latency, failure codes, and model and help versions. Keep uploaded images, prompts, and answers out of routine logs. The release checklist includes a retention policy for artifacts and conversations.
- Deploy v2 separately from v1, with its own volumes and credentials. Keep a versioned backup of database, model and configuration manifests, and referenced artifacts. Verify a scratch restore by reopening a saved batch and a conversation. For rollback, verify compatibility with the current data first and preserve user writes.

## 6. Development milestones

See the local task-level development plan for dependencies, engineer deliverables, and independent QA checks. M1 qualifies the model profiles with direct harnesses. M2 and M3 verify the application workflows.

| Milestone | Tasks in execution order | Acceptance evidence |
|---|---|---|
| **M1 · Product foundation and model qualification** | **T1** Confirm the first surface, defect scope, allowed data and weights, initial file limits, host, and product quality and latency budgets. Choose the first profile from the local v2 dataset specification. **T2** Create the fresh v2 project, dependency locks, Compose development setup, schema conventions, and fixtures. **T3** Qualify RF-DETR Nano and Gemma E2B on the intended host. Record the selected runtime and precision. | Fresh setup starts from its documented revision. The inspection candidate shows per-class precision and recall and a clean-image false-alarm rate on representative labeled data. Chat answers supported and follow-up questions, and declines an unsupported question. Record elapsed time for 25 images, chat latency, and peak memory while both run. The Project Manager approves the selected model profiles and targets. |
| **M2 · Batch inspection** | **T1** Implement defect selection and file review with accepted upload limits. **T2** Implement durable submission, idempotency, and per-item processing. **T3** Implement progress, summary, original and overlay views, refresh recovery, and per-image retry. | A real 25-image job completes and 26 files are rejected with actionable feedback. A mixed batch shows a detection, a successful zero-detection image, and a failed image. Interrupt and recover a worker in a disposable environment and verify saved results and consistent counts. |
| **M3 · Chat in the unified workspace** | **T1** Publish the approved help corpus and indexed retrieval. **T2** Integrate the local chat service, bounded follow-ups, and plain-text output. **T3** Add the chat panel and mobile tab behavior, and handle unavailable evidence and temporary model failures. | A supported question and follow-up receive grounded answers. An unsupported question receives a clear abstention. Verify text-only input, conversation reload, and inspection availability while chat is unavailable. |
| **M4 · Open-source release** | **T1** Run acceptance on a clean v2 installation with a pinned model manifest and supported deployment profile. **T2** Verify access isolation where applicable, backups, and recovery. **T3** Publish setup instructions, licenses and notices, cleared samples, and the first release after Project Manager approval. | A new operator can set up v2 and complete both workflows using the published instructions. Record same-revision CI, real-model smoke and combined-load results, and a scratch restore. Any hosted pilot and associated costs require a separate Project Manager decision. |

Keep model selection work focused on product acceptance. Set the required precision, recall, clean-image false-alarm, elapsed time, chat quality, latency, and peak memory targets in M1. Use separate representative examples for release acceptance after tuning. A vendor benchmark informs the shortlist. VisionQ’s release decision uses its own selected surface and target hardware. Verify checkpoint, image, annotation, and distribution terms before bundling. The v1 source record leaves public redistribution of NEU-DET unresolved.

## 7. Team workflow and lean QA

| Role | Responsibility |
|---|---|
| **Project Manager** | Approves product scope, milestones, model and license choices, acceptance targets, hosting, costs, and release. Decides any exception. |
| **System Designer and Architect** | Presents options, tradeoffs, and a recommendation for decisions. Defines interfaces and acceptance criteria, reviews cross-component changes, and records Project Manager decisions. |
| **Software Engineer agent(s)** | Implement the approved milestone tasks, perform developer checks, provide a handoff for each task, and fix reported failures. Assign one accountable engineer per task. |
| **QA Engineer agent** | Independently verifies each completed task against its criteria, records evidence, and rechecks affected behavior after fixes. Reports milestone and release readiness to the Project Manager. |

1. The Project Manager approves the milestone and its acceptance criteria. The Architect provides the approved design and task boundaries to the engineer(s).
2. Work one active task through implementation and independent QA. QA typically uses **one to three focused checks**, covering the changed behavior and the meaningful boundary or failure. Reuse existing checks where they cover the requirement.
3. Record the revision, scenario, expected and observed results, and **Pass**, **Fail**, or **Blocked** for each required check. Fix failures in the current task and repeat the affected checks. Escalate scope or acceptance changes to the Project Manager.
4. At milestone closure, run a representative workflow across the affected components. At release, add target-host measurements, recovery proof, and real-model smoke. The Project Manager accepts the milestone or release based on the evidence.

## 8. Decisions for Project Manager approval

| Decision | Options | Recommendation |
|---|---|---|
| First surface | Hot-rolled steel strip, cold-rolled steel plate, or timber | Qualify hot-rolled strip if NEU-DET rights and clean examples support the release. Evaluate CR7-DET if cold-rolled plate is the target. VNWoodKnot is the recommended first public profile if steel rights remain unresolved. |
| Model openness | Apache-licensed model weights with published documentation, or models with stronger training provenance | Confirm the project’s requirement before freezing the model bill of materials. Use Gemma E2B for chat on the open-weight route and Apertus 4B for stronger training provenance. Audit detector training and checkpoint lineage separately. |
| Product licensing | Permissive application license or a copyleft route | Prefer a permissive application license for fresh v2 code after reviewing every bundled dependency and asset. Record the exact terms for weights, training data, and sample media independently. |
| Initial host and audience | Local self-hosting, private pilot, or a public upload service | Release the local self-hosted profile first. Approve any hosted pilot after measuring capacity, verifying authentication and recovery, and agreeing on retention and cost. |
| Acceptance targets | Select thresholds before qualification or accept measured limits as the product target | Set explicit minimum quality and maximum latency and memory values with the Project Manager, then evaluate the release candidate against them. |

**First milestone for approval** · M1. The model selections and deployment profiles are proposals to qualify during development.
