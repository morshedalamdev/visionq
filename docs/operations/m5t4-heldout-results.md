# M5.T4 held-out results, failure analysis and conclusion

Status: frozen held-out run executed, graded and analysed. **Outcome: executed but inconclusive. M5 was formally closed by the owner on 1 December 2026 under the six accepted exceptions in §11. Closure is not validation of the research hypothesis.** No further model execution is authorized. Per-question gold, the ledger, the grading file and generator logs are Mac-local and Git-ignored; this document and the aggregate tables and figures contain no gold values.

## 1. Research design and what was run

Intended comparison, over the same 48 held-out questions (35 expected-answer, 7 expected-abstain, 3 expected-clarify, 3 expected-partial), with Qwen3-4B-Instruct-2507 (`cdbee75f…0af0554`) on the private Azure VM (Standard_E4as_v4, 4 vCPU, FP32, vLLM 0.15.1 CPU, `--max-model-len 2048`, one sequence at a time):

- **B1:** document RAG only (top-4 passages, one answer call).
- **B2:** a planner chooses MCP tools and/or retrieval, then one answer call. No verification.
- **P:** the evidence verifier and at most one repair applied to the **same saved B2 draft and evidence**. P has no independent generation.

Fixed settings: temperature 0, plan ≤500 tokens, answer/repair ≤240 tokens, 120 s deadline per arm. The freeze (`3e4b15e0…636b9f`, profile `e6374f38…474257`) was sealed before any held-out query. Primary analysis: all 48 questions. Predefined sensitivity analysis: 46 questions, excluding T03 and T46 (documented operational exposure). Every scheduled question stays in the end-to-end denominator.

Development (12 questions) ran twice (r1, r2); r2 followed a planner-prompt revision made from tool contracts and development evidence only. No held-out result informed any change. In development B2 chose a tool on 10 of 12 questions, P rejected nothing, one B2 arm timed out, and B1 latency was already 88–104 s against the 120 s deadline.

Review provenance: grading of the two substantive answers and the abstentions was done by the owner (single author) on evidence presented by the AI engineering agent, with condition labels visible. It is **AI-assisted review with owner approval, not independent peer grading and not blinded**. The generating LLM was not a judge. Numeric and identifier comparisons are deterministic against Mac-local gold.

## 2. Held-out results

### 2.1 Primary analysis (48 questions)

| Measure | B1 | B2 | P |
|---|---|---|---|
| Response delivery rate (execution success) | 15/48 (31.3%) | 14/48 (29.2%) | 14/48 (29.2%) |
| Execution failures | 33 | 34 | 34 (all inherited from B2) |
| Answer coverage, 35 expected-answer questions (**protocol primary definition**) | 2/35 (5.7%) | 0/35 | 0/35 |
| Coverage, 38 questions with answerable content (35 answer + 3 partial; secondary) | 2/38 (5.3%) | 0/38 | 0/38 |
| Coverage of the 3 expected-partial questions (reported separately) | 0/3 | 0/3 | 0/3 |
| **Complete-correct responses / all 48** (substantive answers plus correct abstentions) | 8/48 (16.7%) | 4/48 (8.3%) | 4/48 (8.3%) |
| – complete substantive answers / 48 | 2/48 (4.2%) | 0/48 | 0/48 |
| – correct abstentions / 48 | 6/48 (12.5%) | 4/48 | 4/48 |
| Complete-correct, answerable subset (35 expected-answer) | 2/35 (5.7%) | 0/35 | 0/35 |
| Complete-correct, expected-abstain subset (7) | 6/7 (85.7%) | 4/7 | 4/7 |
| **Expected-action agreement**, all questions | 8/48 (16.7%) | 4/48 (8.3%) | 4/48 (8.3%) |
| Agreement: expected answer / abstain / clarify / partial | 2/35, 6/7, 0/3, 0/3 | 0/35, 4/7, 0/3, 0/3 | same as B2 |
| Correct-abstention precision (correct / delivered abstentions) | 6/13 (46.2%) | 4/14 (28.6%) | 4/14 (28.6%) |
| Correct-abstention recall (expected-abstain questions) | 6/7 (85.7%) | 4/7 (57.1%) | 4/7 (57.1%) |
| Clarification accuracy | 0/3 | 0/3 | 0/3 |
| Required-fact recall, all answerable facts | 2/48 (4.2%) | 0/48 | 0/48 |
| – required numeric fields | 0/31 | 0/31 | 0/31 |
| – required identifier fields | 1/5 | 0/5 | 0/5 |
| – required text fields | 1/12 | 0/12 | 0/12 |
| Emitted numeric-claim accuracy | N/A (no numeric claim emitted) | N/A | N/A |
| Document claims emitted; machine-valid citations | 2; 2/2 | 0; N/A | 0; N/A |
| Citation semantic support (human) | 2/2 | N/A | N/A |
| Unsupported-claim rate | 0/2 (0%) | N/A (no claims) | N/A (no claims) |
| Verifier rejections / repairs | N/A | N/A | 0 / 0 |
| Median latency, delivered drafts | 86.0 s | 42.2 s | N/A (not timed separately) |
| Median latency, all questions (failures censored at failure time) | 120.1 s | see Fig. 2 | N/A |

Key distinctions:

- **Expected-action agreement is not correctness.** It records only whether the arm's status matched the gold action. Complete correctness additionally needs every required fact, correct citations and no unsupported addition. Here the counts coincide (8, 4, 4) only because every action agreement was either a human-graded complete answer (B1: 2) or a correct abstention (B1: 6; B2 and P: 4). Correct abstentions are credited under the rubric (decline with the evidence limitation, no invented cause, units, severity or yield): the drafts contain only the fixed `missing_evidence` flag and no free text, so the rubric check is deterministic, not an individual human judgment. Complete substantive answers are reported separately from correct abstentions above.
- **Required numeric-field recall is not numeric-claim accuracy.** No arm emitted any numeric claim, so accuracy of emitted claims is N/A, while recall of the 31 required numeric fields is 0/31 for every arm.
- **Required-fact denominators (48 vs 51).** The gold holds 61 atomic fact records: 45 in expected-answer questions, 6 in the 3 expected-partial questions, 7 in expected-abstain and 3 in expected-clarify questions. Fact recall uses the **48** facts on answerable content (45 + the 3 supported sub-answer facts of the partial questions). The 3 "unsupported subpart" facts in the partial questions (making 51 with the 48) describe what must be declined, not facts to recall; they are scored by partial-handling (T46 and T47 never delivered; T48 was a blanket abstention, so no credit). Abstain and clarify records are scored by action, not recall.

### 2.2 Sensitivity analysis (46 questions, excluding T03 and T46)

Same pattern. Delivery 15/46, 14/46, 14/46. Coverage on 34 expected-answer questions 2/34 (5.9%), B2 and P 0/34; on 36 questions with answerable content 2/36. Complete-correct responses 8/46 (B1), 4/46 (B2, P), of which complete substantive answers 2/46, 0, 0. Action agreement 8/46 (17.4%) vs 4/46 (8.7%). Fact recall 2/46, 0, 0 (all-arm numeric 0/29). Full table: [m5t4-thesis-tables.md](./m5t4-thesis-tables.md).

### 2.3 Paired comparison (descriptive only)

Question-level paired bootstrap of **expected-action agreement**, 10,000 resamples, seed 20261201:

| Pair | 48 questions | 46 questions |
|---|---|---|
| B2 − B1 | −0.083 (95% CI −0.167 to −0.021) | −0.087 (−0.174 to −0.022) |
| P − B1 | −0.083 (−0.167 to −0.021) | −0.087 (−0.174 to −0.022) |
| P − B2 | 0.000 (0 to 0) | 0.000 (0 to 0) |

These differences are **not evidence about the verifier or about architectural superiority.** B1 agreed where B2 did not on 4 questions: T22 (B2 abstained without calling a tool), T36 (B2 timed out), and the expected-abstain questions T18 and T38 (B2 raised a ValueError). B2 never agreed where B1 did not. The gap is explained mainly by B2 execution failures and planner routing, not by answer quality. P equals B2 on all 14 drafts it received because it had nothing to verify.

### 2.4 Statement on P

P processed 14 B2 drafts. All 14 were abstentions with no claims. It made 0 rejections and 0 repairs, and its status equals B2's in 14/14 cases. Substantive verification and repair effectiveness could not be evaluated, because no draft containing a substantive claim reached it. The 34 B2 failures are inherited, not verifier failures.

### 2.5 Human grading record

| Item | Decision | Basis |
|---|---|---|
| T22, B1 (expected answer) | **PASS**: fact correct, citation supported, complete, no unsupported addition | The cited passage states the required identity for the scope. A key-value fragment is an adequate answer. |
| T36, B1 (expected answer) | **PASS**: fact correct, citation supported, complete, no unsupported addition | Verbatim supported sentence establishing the required statement. An explicit "No" is not required. |
| T21, T01, T28, B1 | Inappropriate abstention | The required value is present in the retrieved passages. |
| T23, B1 | Inappropriate abstention | Alias mapping verified from existing records: the frozen gold maps the requested release identity to the same alias that the passages label "dataset" and the quality scope; the architecture defines the dataset version as the released, immutable dataset. No benchmark change. |
| T25, B2 and P | Inappropriate abstention | The returned quarantine fact has the required key, unit and scope. P inherits it from B2. |

Response-quality limitation, recorded separately: both PASS drafts carry the limitation flag `missing_evidence` although they are supported answers. The frozen rubric has no rule by which a limitation flag changes completeness, so the verdict is not overridden. Fine-grained limitation-flag consistency is not part of the primary metrics.

Abstention classification of delivered abstentions (primary):

| Class | B1 (13) | B2 (14) | P (14) |
|---|---|---|---|
| Correct abstention (expected abstain) | 6 | 4 | 4 |
| Inappropriate: answer was in the evidence (human-confirmed) | 4 | 1 | 1 |
| Wrong action, answer expected; evidence sufficiency **not human-reviewed** (the 8 B2 cases had no evidence or evidence in which the required value is absent by string match; T09, T21, T22 and T23 made no tool call) | 0 | 8 | 8 |
| Abstention where clarification was expected | 2 (T42, T44) | 0 | 0 |
| Blanket abstention on the expected-partial question T48 | 1 | 1 | 1 |

The other expected-clarify question (T43) and two expected-partial questions (T46, T47) produced no delivered draft in any arm: B1 timed out and B2 failed (T43 ValueError, T46 and T47 GenerationError), and P inherited those failures. T42 and T44 failed in B2 (GenerationError).

## 3. Failure analysis

Method: ledger stages and timings, `mcp.log`, the vLLM generator log for the held-out window, the source code paths, and tokenizing the saved prompts with the served Qwen tokenizer. Failure rows record only the exception type; messages and HTTP response bodies were **not persisted**. Each finding is classified as **confirmed** (directly recorded or deterministically reproducible), **strongly supported** (convergent evidence, but the direct record is missing) or **unverified hypothesis**.

| Failure | Finding | Classification |
|---|---|---|
| 18 B2 GenerationError | The client maps any non-200 response to GenerationError. The generator log shows exactly 18 HTTP 400 responses in the held-out window and none before it. The 18 saved B2 answer prompts are 4,425–5,263 tokens, against `--max-model-len 2048`; every request that completed was ≤1,526 tokens. | **Confirmed:** the 18 HTTP 400 count and the 4,425–5,263 token prompt lengths. **Strongly supported:** that these 400s are context-overflow rejections of those 18 requests. The individual 400 bodies were not retained, and the per-question pairing rests on count and size separation. |
| 33 B1 TimeoutError | The 120 s client deadline expired (`seconds` ≈ 120 on every case). The service never queued a request (waiting = 0 in all 543 log intervals). Timed-out prompts (965–1,529 tokens) overlap the sizes of the 15 successes (938–1,526); successful B1 drafts took 62–108 s. | **Confirmed:** deadline expiry without queueing. **Unverified hypothesis:** the underlying cause is CPU FP32 generation throughput; not separately measured. |
| 5 B2 TimeoutError | The same deadline mechanism, with a plan call plus a retrieval-based answer call. | Confirmed (deadline); cause as above (hypothesis). |
| 8 B2 ValueError | T34, T38, T43: `compare_batches` on a single-scope snapshot, which the code rejects with "comparison scope missing" before evidence exists. T13, T16, T17, T19: pair-snapshot evidence beyond the 20,000-byte projection limit. T18: the deliberately incompatible-scope question, which the tool refused. | **Confirmed for T13 only:** the pre-enumeration error message is recorded in `freeze-supplement.md`. **Strongly supported:** T34, T38, T43 and T18 (code path plus timing and the absence of an evidence stage). **Unverified hypothesis:** the projection-limit cause for T16, T17, T19. The original `errors.log` was overwritten on resume. |
| 3 B2 ValidationError | T14, T15, T20: two tools on pair snapshots after successful planning. The Bundle accepts at most 24 facts. | **Unverified hypothesis:** the 24-fact cap was exceeded. Not reproduced. |

Other observations, not failures: every B2 draft was an abstention, including T25–T27 where the quality tool returned facts (T12 and T24 used the provenance tool and returned no facts or passages; T09, T21, T22 and T23 made no tool call). B1 abstained on 13 of 15 delivered drafts; for 4 of those (T01, T21, T23, T28) the required value was in the retrieved passages. This is a model-behaviour finding for a 4B FP32 model with 2048 tokens, separate from the infrastructure failures.

Several independent limits (context window, deadline versus CPU latency, evidence size and shape, planner routing) each broke a different subset. The context limit explains 18 of the 67 recorded B1 and B2 arm failures (33 + 34; P's 34 are inherited), not all. Development never produced an HTTP 400; whether development covered the failing pair-snapshot comparisons or evidence sizes was not checked, which was a development-coverage gap. B1's development latency (88–104 s) was already a deadline risk before the freeze.

## 4. Application functionality versus experimental performance

The deployed application works: detector, analytics, dashboard, MCP tools, RAG and agent pass their software acceptance checks, and the synthetic and development runs exercised the full pipeline. The held-out run measures a different question: whether this model profile (2048-token context, 120 s arm deadline, CPU FP32) can answer these 48 questions end to end. It could not, and the shortfall is dominated by execution constraints and routing errors, not by evidence about the verification idea.

## 5. Conclusion

M5.T4 is an **executed but inconclusive** comparative experiment.

1. The results do not establish that P outperforms B1 or B2, nor the reverse. P processed 14 B2 drafts, all abstentions; substantive verification and repair effectiveness could not be evaluated.
2. B1 produced the only substantive answers, 2 of 48 (5.7% of expected-answer questions), both graded complete-correct with supported citations. Including correct abstentions, complete-correct responses are 8/48 for B1 and 4/48 for B2 and P. With 31% delivery this does not show B1 is adequate.
3. The primary empirical finding is that the frozen profile could not run the planned comparison. Context overflow is strongly supported as the cause of 18 B2 failures; deadline expiry is confirmed for 38 timeouts; other causes are classified in §3.
4. The paired action-agreement differences reflect execution failures and are not evidence about the verifier or the architecture.
5. The original frozen run is retained unchanged as the primary result. The inconclusive outcome is reported as a legitimate empirical finding, not corrected by tuning.

## 6. Methodological limitations

- Single author; grading AI-assisted with owner approval; no independent peer grading, no blinding. Counts, IDs and digests are exact; document judgments are single-grader.
- 48 questions, one run, no repetition. Failure types are not independent samples.
- The freeze did not bind verifier and code hashes, container images, vLLM arguments or embedding prefixes. They were reconstructed afterwards (`freeze-supplement.md`, `identity-raw.txt`); this is weaker than a sealed identity.
- Exception messages and HTTP bodies were not persisted; some causes are inferred (§3).
- T03 and T46 have operational exposure; hence the sensitivity analysis.
- Retrieval metrics beyond passage presence were not computed. P timing was not recorded separately.
- The held-out questions are exposed. Any further use is exploratory.

## 7. Protocol deviations

| Deviation | Record |
|---|---|
| T13 harness crash | After T01–T12 the runner crashed in its grant pre-enumeration, before any T13 model call or ledger write. Only the harness was patched (skip on that ValueError during enumeration). T01–T12 ran under the pre-patch runner and were not rerun. Protocol, prompts, verifier and model settings were unchanged. Pre-patch runner SHA-256 `9fac5495aaa7c969fa73d52e821f5a06d4634fd71a2c3689e30e38fac82fceca`; post-patch `384945349177297b224a3daccdfd2d0f67c69d9b6a5371d24fb81605191d4468`. |
| Incomplete freeze identity | See §6; reconstructed after the run. |
| Persisted errors | Exception type only. The original error log was overwritten on resume. |
| Earlier statistical errors, corrected here | The first analysis used the all-48 denominator for coverage, stated that B2 abstained on five questions where tools returned evidence (only three returned facts), undercounted HTTP 400s as 12 (the log shows 18), and used a retrieval heuristic that ignored passages. All are corrected in this version; the superseded analysis outputs are retained locally. |

## 8. Reproducibility and artifact inventory

All under `artifacts/` (Git-ignored, Mac-local) unless stated.

| Artifact | Identity |
|---|---|
| Frozen ledger `m5-research/held-out-out/held-out.sqlite` | SHA-256 `2b7c49eb5bb44a6da26dae92221e4febb835186c501de531fbb4cb3fdc18010e` (verified by `analyze_final.py` on every run; unchanged) |
| Off-container ledger checkpoints | Private VM-side checkpoint directory (not published) |
| Freeze package `m5-research/held/` | freeze `3e4b15e0…636b9f`; profile `e6374f38…474257`; pre-patch runner `held/held_run.py`, post-patch runner `held_run.py` |
| Identity supplement | `m5-research/freeze-supplement.md`, `identity-raw.txt` |
| Gold (never transferred) | Mac-local gold file under `artifacts/` (not published) |
| Development ledgers | r1 `m6-full-azure/development/development.sqlite` (`6daf548c…935b`); r2 `m5-research/dev-r2-out/development.sqlite` (`b20e7320…b366cb`) |
| Generator log, held-out window | `m5-research/held-out-out/generator-window.log` (1,646 lines, SHA-256 `44df47e5…8a6d`, mode 600, no credentials) |
| Prompt token counts | `m5-research/analysis/prompt-token-counts.json` |
| Final analysis | `analysis/analyze_final.py`, `human-grades.json`, `results-final.json`, `tables.md`, `figures/` |
| Superseded analysis | `analysis/analyze.py`, `results.json`, `human-review-packet.md` |

Re-run: `PYTHONPATH=src .venv/bin/python artifacts/m5-research/analysis/analyze_final.py` (reads the ledger read-only, gold and `human-grades.json`; no model execution). The diagnostic temporary copies of prompts, tokenizer scripts and logs that I created on the Mac, the VM and the generator container were deleted. The VM was left running and unchanged.

## 9. Thesis figures and tables

- [Fig. 1 end-to-end outcome per arm](./figures/m5t4-outcomes.png)
- [Fig. 2 arm latency against the 120 s deadline](./figures/m5t4-latency.png)
- Tables: [m5t4-thesis-tables.md](./m5t4-thesis-tables.md) (aggregate only).

![Fig. 1](./figures/m5t4-outcomes.png)

![Fig. 2](./figures/m5t4-latency.png)

## 10. Recommendations for future experiments

- Pre-register context length, deadline and evidence-size limits and validate them on development: the largest-evidence development case under the context limit, every development arm inside the deadline with margin.
- Persist exception messages, HTTP status and redacted bodies, and per-stage timings including P's filter time.
- Pin verifier and code hashes, images, vLLM arguments and embedding prefixes in the freeze.
- Add a planner/tool-shape guard (valid scope and snapshot combinations only) and cap fact count and projection size by design.
- Use fresh or untouched questions for confirmatory work, a second grader and blinding, and a faster or quantized generator as a separately approved profile.

### Optional follow-up proposal (not authorized; no run without explicit approval)

Any use of the existing held-out questions is a **post-hoc exploratory experiment**; the frozen result stays primary.

| Item | Proposal |
|---|---|
| Context limit | `--max-model-len 8192` (largest saved prompt 5,263 tokens plus 240 output) |
| Deadline | 300 s per arm (development-verify first) |
| Memory | About 2.4 GB additional FP32 KV cache on top of the observed ~17.7 GB generator; fits the 31 GB VM; restart required |
| Time | About 4.5–5 h expected, 8 h worst case, plus about 1 h of development-only checks |
| Cost | About $1.7–2.7 for the run plus about $0.4 for checks at retail $0.334/h (estimate, before student credit) |
| Changes | vLLM flag, runner deadline, the generator client's 120 s cap, planner/tool-shape guard, fact/projection limit, persisted error bodies, complete freeze |
| Development checks | Largest prompt under the limit with margin, every arm inside the deadline, pair and whole comparisons reproduced and fixed deterministically, no held-out tuning |
| Implications | Exploratory, not confirmatory; fresh questions needed for confirmation |

## 11. M5 formal closure (owner approved 1 December 2026)

M5 is **formally closed as executed but inconclusive**, with the six accepted exceptions below. Closure records that the work was executed, graded and analysed. It does **not** validate the research hypothesis: the results do not establish that P outperforms B1 or B2, nor the effectiveness of substantive verification and repair.

| Task | State |
|---|---|
| M5.T1 bounded agent, persisted evidence | Closed (confirmed) |
| M5.T2 benchmark preparation and freeze | Closed; hashes recorded |
| M5.T3 comparative development verification, B1/B2/P, same-draft ablation | Closed; freeze identity incomplete (exception 3) |
| M5.T4 held-out execution, grading and analysis | Closed as executed but inconclusive |

Accepted exceptions:

1. The scientific objective of demonstrating verifier benefit was not achieved.
2. Grading was AI-assisted, owner-approved and single-author; it was not independent or blinded.
3. The freeze identity was not fully bound before execution (reconstructed afterwards).
4. The T13 harness deviation (§7).
5. Exception messages and HTTP response bodies were not persisted.
6. Retrieval metrics beyond passage presence and separate P timing were not collected.

Experimental changes that must not be promoted automatically into the production application: the expanded planner prompt used by the research profile, and the harness-only runner patch. The runner and freeze package live in the Git-ignored `artifacts/m5-research/` tree; the planner prompt is already on `main` (commit `78c4121`), and any change to it for the application needs a separate engineering decision.
