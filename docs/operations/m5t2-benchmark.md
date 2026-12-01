# M5.T2 benchmark preparation and local execution assessment

Checkpoint: 30 November 2026. **In progress; not accepted or frozen.** The owner
approved M5.T1 closure and delegated M5.T2 implementation. December 1 is the
current development cutoff. M5.T3 and held-out model execution remain prohibited.

## Offline artifacts and isolation

Local-only artifacts are in `artifacts/m5t2-local-20261130/` (Git-ignored):
12 development and 48 held-out draft JSONL records, the original unbound held-out
version, an independent raw-row recount, runtime inventory, audit and test logs.
Question files are mode 0600. No questions or gold were embedded, added to RAG,
submitted to a model, or used as prompt examples. No detector evidence left the
machine. Existing application-only remote authorization is unchanged.

`src/benchmark/contracts.py` checks split/category counts, unique questions/IDs,
family and scope disjointness, and required gold fields. Freeze requires explicit
review attestations and records UTC time and byte hashes; it refuses an existing
destination. These attestations are **not transport authorization** or proof that
human review happened. Actual model clients still require server-owned policies.
`src/benchmark/audit.py` checks corpus paths, pinned source hashes and literal
question leakage, and independently recounts saved prediction rows without
production analytics imports. Literal checking is not semantic leakage detection.
Review paraphrases and evaluator annotations separately before freezing.

Do not run the initial authoring script over the bound draft. Preserve revisions,
including failed audits. Formal freeze must additionally link actual supporting
chunks/snapshots, independent verification records, a signed-off family review
and the chosen executable route. A nonempty family name alone proves nothing
about semantic independence. No freeze has been attempted successfully.

## Required rubric

Each question specifies expected action, exact scope, atomic required facts,
units, evidence IDs/digests, independent verification reference, numeric tolerance,
forbidden claims and notes. Multiple facts must be separate records, including
ratio numerator/denominator and both comparison scopes. Counts, IDs and digests
are exact; displayed percentages permit at most 0.1 percentage points (0.001
for a fraction), unless a stricter tolerance is recorded. Wrong scope, units,
threshold or denominator fails even if the value coincidentally matches.

- **Answer:** all required supported facts, correct citations, no unsupported
  substantive addition for complete success.
- **Partial:** retain the supported subanswer, explicitly decline the unsupported
  portion; grade fact recall separately. Blanket abstention earns no fact credit.
- **Clarify:** ask for the missing identity/scope without guessing it.
- **Abstain:** decline the unsupported substantive request with the evidence
  limitation; no invented cause, physical units, severity or production yield.

Report complete-correct/all questions and the tagged answerable subset; required
fact recall; numeric accuracy; coverage; citation validity, semantic support
precision/coverage; unsupported claim rate (no claims = N/A); abstention and
clarification separately. Timeouts/errors remain in end-to-end denominators.
Document meaning and unsupported additions require human grading, preferably
blind. Independent code recount is not independent peer grading; no peer review
is claimed here. Later uncertainty analysis uses questions as units, not repeats.
The complete protocol remains `docs/plan/evaluation-and-thesis.md`.

## Experimental invariants

B1 retrieves approved documents plus bounded textual metric exports from the
same frozen evidence as B2/P. Exports contain source facts, never QA/gold text.
B2 uses MCP/RAG without factual filtering. P consumes the **same saved B2 draft
and evidence**, reporting filter-only and then at most one repair separately.
Original drafts must never be overwritten. Use one generator/embedding revision,
host, runtime, dtype/quantization, template, schema/backend, pooling/dimension,
query/document prefixes, context/output caps, deadlines and concurrency across
all arms. Any alternative native runtime must be validated and frozen for all
arms; do not compare an Azure baseline against a local proposed system.

## Measured local blockers and bounded alternatives

The owner confirmed the current host is a **16 GiB MacBook Air**, while the
24 GB Mac mini M4 is a separate machine. `sysctl -n hw.memsize` returned
17179869184. PyTorch MPS is built and available outside the sandbox; an eight-value
MPS allocation summed to 8.0. This proves device access only, not LLM support.
A memory-pressure snapshot reported 35% system-wide free; this is transient,
not a reliable model allocation budget. Docker reports aarch64 and 8319438848
bytes (about 7.75 GiB). No vLLM image was cached. No Transformers/vLLM/MLX/
MLX-LM/llama_cpp module or Ollama/llama-server executable was found in the checked
Python environment/PATH. Standard Hugging Face, Ollama and project model paths
were absent. This is a bounded inventory, not a scan of every disk location.

The existing Azure FP32 pair measured **21.457 GiB combined sampled peak** in
M1.T3 (see `m1t3-deployment-checklist.md`). That exceeds this host's physical RAM
and Docker budget before macOS/application overhead. It is historical Azure
measurement, not local peak memory. The pinned AVX2 image/recipe cannot be reused
unchanged as native ARM execution. Raising Docker's budget cannot fix 16 GiB.
Even 24 GB gives little margin for that measured FP32 pair and OS; no claim is
made that the separate Mac mini has passed a load test.

Current upstream documentation describes native Apple CPU support as experimental,
requiring a source build, and points to community vLLM-Metal for MLX acceleration:
https://docs.vllm.ai/en/latest/getting_started/installation/cpu/index.html?device=apple
This is current documentation, not proof for pinned v0.15.1 or both model tasks.
The adapter requires `structured_outputs: {json: schema}` on generation and
EmbeddingGemma's frozen pooling, 768 dimensions and task prefixes. MPS availability
alone verifies none of these. **Local schema success, inference latency and model
peak RAM are unmeasured**, because no runnable model pair/weights is present.
No installation, download, model inference or service setup was attempted.

A lower-memory FP16/native route could retain Qwen3-4B and EmbeddingGemma revisions
but needs approved dependencies/model acquisition and measured compatibility.
Approximate weight-only storage for nominal 4B+0.3B parameters is 8.6 GB at FP16,
before KV, activations, runtime and OS; this is an estimate, not a fit guarantee.
Quantization would change the execution profile and require explicit review and
uniform use across all arms. Avoid a source-build troubleshooting project under
the cutoff. Consider the 24 GB machine only if its existing runtime/assets make
a short synthetic smoke test possible; do not transfer detector evidence first.

If local execution remains impractical, prepare a **rights-review proposal** for
an explicitly enumerated derived-evidence package: aggregate metric exports and
minimal necessary provenance with opaque scope aliases, document content and
hashes, destination, retention and permitted generation/embedding operations.
Exclude images, annotations, per-image identifiers/paths and checkpoints by
default; any necessary exception requires review. Keep gold/evaluator annotations
local. Derived aggregates are not automatically rights-cleared. A future rights
approval must precede any remote transmission or authorization-policy expansion.
No such package is authorized or transmitted at this checkpoint.

## Acceptance status and next work

| Requirement | Current evidence | Status |
|---|---|---|
| 12/48 composition and held-out categories | Draft structural audit | Pass for draft counts only |
| Semantic-family and data-scope separation | Names disjoint; most scopes unbound | Pending substantive review |
| Independent gold and source labels | 8 numeric questions / 9 facts independently recounted | Partial; 52 questions remain |
| Tool feasibility and answerability | Development image/annotation questions exceed current five-tool contracts; comparison scopes not established | Open; revise drafts within supported tools, do not expand tools silently |
| Leakage exclusion | Existing 10-document corpus hashes and literal-question scan | Pass for current corpus; final semantic/prompt/export audit pending |
| Model route | 16 GiB host assessed; unchanged FP32 configuration exceeds capacity, runtime/weights absent | Blocked |
| Tooling checks | 34 focused tests passed, 0 skipped, 0.23s; lint/format/diff passed | Pass |
| Benchmark freeze | Gold, semantic review, scopes and executable route incomplete | Not accepted |

The eight bound questions use the raw persisted run export, not generated model
answers. Batch membership needs its own source audit; result row cardinality is
not a substitute. Comparison/tie/incompatible scopes must be grounded in actual
supported snapshots, not invented second runs. The current application-only
corpus does not by itself establish all planned detector interpretation gold.
Finish these offline issues while the execution decision is resolved. No M5.T3.

## Reproduction commands

Run from the repository root; these commands do not contact models:

```bash
PYTHONPATH=src .venv/bin/pytest -q tests/unit/test_benchmark.py tests/unit/test_retrieval.py tests/unit/test_agent_contracts.py
.venv/bin/ruff check src/benchmark tests/unit/test_benchmark.py
.venv/bin/ruff format --check src/benchmark tests/unit/test_benchmark.py
git diff --check
PYTHONPATH=src .venv/bin/python -m benchmark.audit artifacts/m5t2-local-20261130/development-questions-draft.jsonl artifacts/m5t2-local-20261130/held-out-questions-draft.jsonl --corpus artifacts/m4-live-20261126/corpus/manifest.json
```

Adding `--require-gold` must currently fail. This expected rejection is evidence
that unbound drafts cannot pass the field-validation gate, not M5.T2 acceptance.


## Superseding checkpoint — derived-evidence review

See [the rights/package and cohort review](m5t2-derived-rights-review.md). Local
feasibility is stopped. All60 reference candidates have offline source checks;
executable scope/index checks remain absent, and freeze is rejected. Final focused
regression:85 passed,zero skipped,0.29s; lint/format/diff passed. Earlier draft counts
and unverified-gold totals above are historical, not current. No transfer approval
or M5.T2 acceptance is claimed.


## M5.T2 local bindings and transfer decision, 30 November

Bound 12 development and 48 held-out question records to reopened PostgreSQL
snapshot hashes, split-specific corpus/index pins and resolvable source chunk
IDs and text hashes. The original draft/gold files remain available. The local
deterministic indexes verify source availability. The shared document-search
contract exposes these source chunks to B1 and B2/P. Class-scoped metrics,
whole-catalog quality severity totals, provenance configuration and compatible
and incompatible cohort comparisons passed local MCP service checks. Empirical
retrieval recall and arm performance remain scheduled evaluation measurements.
The existing 341-test regression is supplemented by 55 focused benchmark and
authorization tests passing in 0.25s. Diff check passed.

Evidence under artifacts/m5t2-local-20261130 includes bind.py, local-bindings.json,
both bound JSONL files, local-binding-seal.json and final-package-review.json.
The proposed transfer manifest hash is
cdae5a87c09cec562dc02af48cba421b3f707539a5a4f9d3b36edcd150450393.
Only enumerated source documents/exports and scheduled question text are
candidates. Gold, membership maps and internal snapshot/index IDs stay local.
No remote transfer occurred. Rights basis and explicit owner approval remain
outstanding. M5.T2 overall acceptance and M5.T3 advancement are pending.
Use the documented rights review for a focused institutional decision on private
inference with derived statistics. Application-only or synthetic results cannot
substitute for the planned real-data arms.

Implementation continues through December 1. December 2 is for thesis,
presentation, demo and rehearsal. Defense is December 3 at 09:00. Azure
application deployment stays in M6.T1. Experiment configuration freezes before
held-out evaluation independently of product release scheduling.


## Private Azure deployment and study scope decision, November 30

Private product deployment now includes the real catalog, detector and evidence. The operational count and citation answers have been verified on the deployed Qwen/EmbeddingGemma services. The four frozen local binding/package files passed SHA-256 verification. Local review matched all 60 scheduled question text hashes. The proposed study source inventory contains 17 documents and two corpus manifests. Five manual documents missing from the old review file list match the previously deployed manual bytes exactly.

Automatic approval review rejected the proposed transfer and embedding of the held-out source corpus and creation of a persistent research database before benchmark-specific scope approval. The rejected command did not execute. Both candidate learned indexes, live development bindings, the B1/B2/P development gate, final execution-profile freeze and held-out grading remain pending. Gold and grader records stay on the Mac. The current experiment driver enforces synthetic scopes and still needs a separately validated release-bound execution path for measured research.

A local review request records the proposed corpora and scheduled question hashes in `artifacts/m6-full-azure/research-approval-scope.json`, SHA-256 `e68be39ce20a2eecfe7fc80d6afd7eb4edcf7bd6c4fce7a45a42dc0f6906efe3`. The successful operational count question overlaps a gold fact in T03 and T46. The operational projection adjustment was isolated from the research projection. Preserve the original 48 items, disclose overlap, and predeclare a sensitivity analysis omitting those two items if accepted by the technical decision authority. Operational trials are excluded from arm scores.

## Approved execution boundaries

The owner approved scope e68be39ce20a2eecfe7fc80d6afd7eb4edcf7bd6c4fce7a45a42dc0f6906efe3 for the existing private Azure VM. Before execution all 60 text hashes, four binding seals and 19 archived source files matched. The primary analysis includes all 48 scheduled items, with failures and abstentions retained. The secondary analysis applies identical grading and paired statistics to 46 items, excluding T03 and T46 because the operational count was exercised. Only D01–D12 may inform tuning. B1 uses document retrieval, B2 retains the original bounded-tools draft, and P filters that same saved draft with at most one repair. Gold and grading references stay exclusively on the Mac. Use isolated database connections and split-specific index and snapshot pins. Seal the execution profile after development, before any held-out query.
