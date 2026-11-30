# M5.T2 derived-evidence rights review and scope decision

30 November 2026. **REVIEW COMPLETE WITH UNRESOLVED RIGHTS; TRANSFER NOT AUTHORIZED.**
Local model-serving feasibility work is stopped at the owner's instruction.
This is an evidence review and a concrete proposal, not a declaration of a dataset
licence or an activated model policy. Owner approval is still required after the
rights basis and technical blockers below are resolved. No proposed data has
been transferred; no Azure service or infrastructure was changed.

## Rights findings

The [NEU publisher page](https://faculty.neu.edu.cn/songkechen/zh_CN/zdylm/263270/list/index.htm)
was checked again on November 30. It describes the collection, provides downloads
and requests citations. No explicit licence for private cloud processing or
transfer of derived aggregates was found on that page. The recorded local-copy
inventory found no bundled notice; acquisition URL/date remain unknown. Download
availability and citation instructions do not establish the missing permission.
This does not prove such processing is prohibited; its permission is **unresolved**.
Do not borrow a mirror's licence or infer rights from pseudonymization.

[Qwen's published licence](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/raw/main/LICENSE)
is Apache 2.0. [Gemma terms](https://gemma.ai/resources/terms/) govern use of the
existing embedder and put responsibility for outputs and their uses on the user.
Neither establishes permission for third-party dataset inputs. Existing model
hosting approval is retained; no weights are included in this proposal. No source
paper, publisher image or restricted passage is copied into the candidate corpus.

| Proposed payload | Rights/authorization assessment | Current disposition |
|---|---|---|
| Existing ten application-operation documents, unchanged hashes | Existing application-only approval | Existing scope only; no expansion |
| New project-authored generic interpretation paragraphs | No dataset samples or quotations; owner content review still needed | Candidate, not approved |
| Opaque aliases without lookup map | Do not reveal raw identities; still part of unapproved package | Candidate, not approved |
| Whole-run/cohort/class aggregate counts, rates and quality totals | Derived from restricted local records; no explicit cloud permission established | Block pending rights basis |
| Minimal configuration/selection aliases | Mixed project metadata and derived linkage; treat within same review boundary | Block pending rights basis |
| Future questions, evidence projections, repair drafts and embeddings containing those facts | Inherit the applicable input restrictions; transformations are not exemptions | Block pending rights basis and task gate |
| Raw images, XML/annotations, boxes, per-image predictions, weights, original IDs/hashes/paths, acquisition metadata, free-form finding details, gold/evaluator labels | Excluded from proposal | Always reject under this package |

Required evidence for clearance: a documented rightsholder permission or qualified
institutional determination covering the enumerated aggregates/configuration,
private processing on this owner-controlled Azure VM, generation **and embedding**,
retention, and any publication restrictions. An owner operational approval alone
cannot supply missing third-party rights. Preserve publisher citations in the
local thesis/reference record. Do not contact the publisher automatically.

## Exact candidate bytes and allowed fields

Local review manifest: `artifacts/m5t2-local-20261130/derived-review-manifest.json`.
It pins three files and explicitly records unresolved rights, absent owner approval
and `transfer_authorized: false`. Changes invalidate a future approval of its hash.
The package is not a deployment bundle and must not be uploaded wholesale.

1. `derived-package-candidate.json`: typed `AggregateScope` values for S01 (whole
   run), S02/S03 (analytical subsets). Allowed keys only: `scope`, `kind`, `model`,
   `dataset`, `processed_image_count`, `predicted_box_count`,
   `images_with_prediction`, `zero_detection_count`, `failed_image_count`,
   `pending_image_count`, `running_image_count`, `confidence_threshold`.
   Aliases are S01–S03, M01, D01. Numeric counts are nonnegative integers;
   threshold is a finite [0,1] number. Source-fact text exports are deterministic
   key/value renderings, not questions, answers or grading notes.
2. `supporting-fields-candidate.json`: only `scope`, `class_alias` (C01),
   `class_predicted_box_count`, `class_images_with_prediction`, `class_denominator`,
   `batch_member_count`, `dataset`, `model`, `selection` (SEL01), `image_size`,
   `nms_iou`, `ruleset` (m2t2-v1), `quality_scope` (D01-whole-catalog),
   `error_findings`, `warning_findings`, `non_null_error_asset_count`.
   These are the additional fields required by the revised class/provenance/quality
   questions. Whole-catalog quality must never be presented as cohort quality.
3. `detector-interpretation-source-candidate.md`: eight original generic statements
   about confidence/evaluation, unavailable scores, evaluation scope, overlays,
   yield, ratio units, failed versus successful zero detections, and calibration.
   They contain no numeric gold, question wording or external source excerpts.

Ratios/deltas are derivable from these counts. Proposed deterministic exports may
include numerator, denominator, fraction, right-minus-left absolute delta,
relative delta and percentage-point delta with explicit units and zero-baseline
unavailability. Any such additional export bytes must be hashed and added to the
review manifest **before** approval; they are not silently covered by this version.

Original run/model/release/selection/class mappings and cohort members are in
separate mode-0600 local maps. They must not enter model context, uploads, remote
logs or embeddings. The aliases are pseudonyms, not a guarantee of mathematical
anonymity or proof that aggregate data has no rights restrictions.

## Endpoints, operations and enforcement proposal

Use only the existing self-hosted services through the pinned SSH host key for
`azureuser@20.2.8.184`; no public HTTP model endpoint or managed model provider.

| Local request endpoint | Model alias | Proposed operations |
|---|---|---|
| `http://127.0.0.1:18080/v1/chat/completions` | `qwen3-4b-instruct-2507` | plan, answer, at most one repair |
| `http://127.0.0.1:18081/v1/embeddings` | `embeddinggemma-300m` | approved document exports and scheduled question queries |
| Corresponding `/v1/models` | Identity preflight only | No evidence body |

Tunnel destinations are existing private container port 8000, resolved at approved
execution time; private IPs are not assumed stable. Verify model revisions and
runtime profile, not aliases alone. Keep generator revision
`cdbee75f17c01a7cc42f958dc650907174af0554`, embedder revision
`57c266a740f537b4dc058e1b0cda161fd15afa75`, and the same serving configuration across
B1/B2/P. No extra endpoint, redirect, external embedding service or Blob upload.

Current authorizers remain application-only and reject this new route. Do not
relabel detector evidence as application documentation or mint application-only
exact-body grants for it. After approval, implement a separate server-owned
reviewed-derived policy, with a reviewed manifest hash, rights decision reference,
owner approval reference, expiry, permitted tasks/operations, model/endpoint pins
and closed nested schemas. Validate **before every** generation/embedding transport.
Require exact approved prompt/schema/document hashes, selected scope/metric enums,
finite numeric values matching the approved package, bounded context and output,
and scheduled development/held-out question allowlists. Unknown fields or missing,
expired or mismatched approval must reject before transport. No caller bypass flag.

Planning receives only the approved question and scope/tool aliases. B1 receives
bounded source exports through RAG; B2/P receive equivalent structured aggregates
plus the same corpus. P must reuse B2's exact saved draft/evidence. Repair may send
only the bounded original structured claims, approved evidence and fixed failure
codes: no arbitrary local trace/details. Preserve unverified drafts unchanged
locally. Keep the alias mapping at the trusted local adapter/verifier boundary.
Original draft transport must be checked for allowed keys/aliases, bounded scalar
values and approved excerpt provenance; generated free text is not automatically
approved evidence. Existing Bundle.basis dictionaries cannot be blindly forwarded.

Hold the existing 120-second question deadline, context/output limits and call
budgets unless separately reviewed; measure token fit before sending. Final
prompt projections and policies are not implemented/activated by this proposal.
The current candidate module has **no HTTP, model or embedding transport**.

## Proposed retention conditions—not yet verified on Azure

- No remote persistent corpus/index/database, files, Blob backups or training on
  proposed evidence. Embeddings and full experiment outputs persist locally.
- Disable request/response body logging, debug dumps and core dumps before the
  first approved transfer; verify effective running configuration, not defaults.
  The checked Compose model overlay has no explicit body-logging suppression flag.
- Remote content is permitted only for inference in process memory. Verify cache
  behavior and arrange purge of request/KV/prefix state at experiment-session end,
  no later than 24 hours after the last request. Do not promise immediate erasure
  merely because an HTTP response completed. Any needed controlled model restart
  for purge requires a separately agreed execution action; none was done here.
- Content-free operational logs may retain timestamps, operation, model, status,
  token counts and request digest for at most seven days, then verified deletion.
  Do not log question text, raw identifiers, evidence values or repair bodies.
- Local protected audit artifacts retain full originals/finals and hashes under
  the project's existing research-record policy; no automatic cloud backup.

These are proposed operational requirements, not terms found in the NEU page.
Activation remains blocked until they can actually be met. Existing VM/storage
retention plans do not authorize retaining newly proposed content.

## Cohort scope review requested by owner

Candidate S02/S03 are a deterministic partition of S01 by SHA-256 of the stored
input-image digest modulo two. Membership was fixed without looking at LLM
outputs; no inference was rerun. The private map records original identities.
Independent SQLite raw-row recount verifies both aggregates and a disjoint,
exhaustive partition. These are analytical subsets of **one run**, never new
production batches, distinct experiments, machines or time periods.

Required scope-contract change for System Designer review: add an immutable
analytical-cohort selector with source snapshot/run identity, locally pinned
membership hash and explicit scope kind. MCP and snapshot validation must check
subset membership and common source model/configuration; reject mixing whole-run
coverage denominators with subset numerators. Class filters must still agree for
compatible comparisons. Do not insert fictitious inference runs or change frozen
M2/M3 rows. Capture new cohort snapshots in a separate benchmark evidence store.

Current agent projection exposes only comparison absolute deltas, drops provenance
from model facts, and does not expose quality severity totals. Options for review:
add narrowly typed supported projection fields (including fraction/relative units
and undefined-zero reasons), or route these facts through identically available
source exports. Either requires executable acceptance checks before benchmark
freeze; labels and independent gold alone do not establish tool support.

## Focused decisions and current gate

1. **Rights:** provide the missing documented basis for the exact proposed derived
   fields. If no basis is available, retain the transfer block; do not manufacture
   permission from missing terms.
2. **Architecture:** approve or amend the analytical-cohort and bounded projection
   changes described above. Owner asked for this review; live scope changes have
   not been presumed approved.
3. **Operational approval:** after (1), reviewed final payload/export/prompt hashes
   and retention preflight, explicitly approve that exact package and task scope.
   No held-out execution before its scheduled task.

Offline reference candidates now cover all 60 questions, including independent
SQL counts, membership checks and source-based semantic reference review. This is
single-author verification, not peer approval. Development cases now concern
application access/upload/retrieval families; held-out cases concern detector
metrics, comparisons, provenance, interpretation and unsupported premises.
All 12 development cases are document-grounded: this is a coverage limitation,
not a claim that numeric prompt tuning has been performed. Numeric safety fixtures
remain separate from benchmark questions. Executable snapshot/chunk bindings,
cohort integration and route approval remain blocking. M5.T2 is not closed.

## Aggregate statistics and local executable checkpoint

Independently computed counts and ratios contain numerical facts and omit
source expression, sample rows and database arrangement. This distinguishes
the proposed inputs from redistribution of the dataset itself. WIPO's
[copyright guidance](https://www.wipo.int/en/web/copyright/faq-copyright)
explains the distinction between protected expression and mathematical concepts.
Its [database rights survey](https://www.wipo.int/edocs/mdocs/mdocs/en/db_im/db_im_2.html)
also distinguishes factual data from protection for compilations and extraction
in applicable regimes. Neither source establishes the applicable acquisition
terms or provides a decision for this package. The official NEU page contains
no express terms specific to independently derived statistics. Obtain a
documented institutional determination or permission for the exact processing
scope before requesting the owner's transfer approval.

The approved deterministic cohort selector is implemented in snapshot capture
and MCP scope validation. PostgreSQL captured and reopened a new snapshot on an
analytical copy using the original batch and run identifiers. Independent
SQLite counts matched both cohort denominators and the signed box delta.
A local deterministic index included the cohort metric and comparison exports.
Pinned MCP retrieval verified returned chunk digests. The agent projection
accepted the canonical percentage-point claim and rejected a changed denominator.

341 unit and focused PostgreSQL/MCP tests passed in 15.82 seconds. Ruff lint and
diff checks passed. Evidence lives in cohort-executable.json, local-chunk-check.json
and check-cohort.py under the local M5.T2 artifact directory. The first SQL copy
attempt rolled back when it looked for artifact bytes outside the analytical
requirements. The retry preserved digest values in the SQL copy without claiming
artifact recovery.

Benchmark-wide evidence bindings are incomplete. The executable check covers
three cohort metrics and generic pinned retrieval. It does not establish all
60 question-to-snapshot/chunk bindings or complete parity for provenance, class
and quality cases. The local corpus uses a deterministic test embedder. The
remote package remains pending rights clearance and explicit approval.
