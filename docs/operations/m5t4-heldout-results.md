# M5.T4 held-out results, failure analysis and conclusion

Status: frozen held-out run complete and analysed; **inconclusive research outcome**. Formal M5 closure has not been declared and needs the owner's approval. No further model execution has been authorized. Per-question gold, the ledger and the human-review packet are Mac-local and ignored by Git.

## 1. Design and what was run

Three arms over the same 48 held-out questions, Qwen3-4B-Instruct-2507 (`cdbee75f…0af0554`) on the private Azure VM (Standard_E4as_v4, 4 vCPU, FP32, vLLM 0.15.1 CPU, `--max-model-len 2048`, one sequence at a time):

- B1: document RAG only (top-4 passages, one answer call).
- B2: planner chooses MCP tools and/or retrieval, then one answer call. No verification.
- P: the verifier and at most one repair are applied to the **same saved B2 draft and evidence**. P has no independent generation.

Fixed settings: temperature 0, plan ≤500 tokens, answer/repair ≤240 tokens, 120 s deadline per arm. The freeze (`3e4b15e0…636b9f`, profile `e6374f38…474257`) was sealed before any held-out query. Ledger: `held-out.sqlite`, SHA-256 `2b7c49eb5bb44a6da26dae92221e4febb835186c501de531fbb4cb3fdc18010e` (re-verified by the analysis script before every run).

Development (12 questions) ran twice (r1, r2). r2 followed a planner-prompt revision based only on tool contracts and development evidence. In development B2 chose a tool on 10 of 12 questions, P never rejected a claim, and one B2 arm timed out. B1 development latency was already 88–104 s against the 120 s deadline.

## 2. Held-out outcome (primary, 48 questions)

| Measure | B1 | B2 | P |
|---|---|---|---|
| Delivered a draft | 15 (31.3%) | 14 (29.2%) | 14 (29.2%) |
| Execution failures | 33 | 34 | 34 (all inherited from B2) |
| Substantive answer (answered/partial with ≥1 claim) | 2 (4.2%) | 0 | 0 |
| Abstained | 13 | 14 | 14 |
| Action matches gold `expected_action` | 8 (16.7%) | 4 (8.3%) | 4 (8.3%) |
| – expected answer (35) | 2 | 0 | 0 |
| – expected abstain (7) | 6 | 4 | 4 |
| – expected clarify (3) / partial (3) | 0 / 0 | 0 / 0 | 0 / 0 |
| Required-fact recall, end-to-end (51 gold facts in answer/partial questions) | 2/51 (pending review) | 0/51 | 0/51 |
| Numeric accuracy; unsupported numeric-claim rate | not evaluable (0 numeric claims in any arm) | | |
| Document claims; verifier-valid citations | 2; 2/2 | 0 | 0 |
| Verifier rejections / repairs attempted | – | – | 0 / 0 |
| Median latency of delivered drafts | 86.0 s | 42.2 s | not recorded separately (filter is deterministic) |

Failure types: B1 33 TimeoutError. B2 18 GenerationError, 8 ValueError, 5 TimeoutError, 3 ValidationError. P inherits exactly B2's 34; it has **no verifier-originated failure** (no claim was ever presented to it). Every scheduled question stays in the denominator; failures count as incorrect. Abstention is graded against the gold action: it is correct for 4–6 of the 7 expected-abstain questions and wrong elsewhere.

Sensitivity (46 questions, excluding T03 and T46): same pattern. B1 8/46 action-correct (17.4%), B2 and P 4/46 (8.7%), two substantive B1 answers, no B2/P claims. Conclusions are unchanged.

Paired action-correct difference (question-level bootstrap, 10,000 resamples, seed 20261201): B2−B1 −0.083 (95% CI −0.167 to −0.021); P−B1 identical; P−B2 exactly 0 (CI 0 to 0). B1 was correct where B2 was not on 4 questions (two substantive answers, two expected-abstain questions where B2 raised an evidence-stage exception); B2 was never correct where B1 was not. The differences are driven by execution failures, not answer quality, and must not be read as evidence about the verifier. P equals B2 wherever B2 delivered (14/14).

## 3. Failure root causes

Evidence: the ledger (stages, timings, plans), `mcp.log`, the vLLM generator log, source code paths, and tokenizing the saved prompts with the served Qwen tokenizer. Failure rows record only the exception type; messages and HTTP bodies were not persisted.

| Failures | Cause | Status |
|---|---|---|
| 18 B2 GenerationError | The answer request exceeded the 2048-token context and vLLM returned HTTP 400. Saved prompts for these 18 are 4,425–5,263 tokens. Every request that completed was ≤1,526 tokens. The generator log shows exactly 18 HTTP 400 responses in the held-out window and none earlier; the client maps any non-200 to GenerationError. All 18 are get_batch_metrics-led plans (12–14 facts). | Confirmed by convergent evidence (count, token separation, code path). The 400 body was not captured. The earlier "12 HTTP 400" count was an undercount from a partial log read; corrected here. |
| 33 B1 TimeoutError | Generation exceeded the 120 s client deadline. The prompts were 965–1,529 tokens, the same range as the 15 B1 successes (938–1,526), so prompt size does not separate them. The service never queued a request (waiting = 0 in all 543 log intervals). Successful B1 drafts took 62–108 s (median 86 s, correlation with prompt tokens 0.65). B1 was therefore close to the deadline on every question and 33 fell past it. | Mechanism confirmed (deadline expiry with no queueing). Root cause, CPU FP32 throughput, is a well-supported hypothesis, not separately measured. |
| 5 B2 TimeoutError | Same mechanism: search_documents evidence with 965–1,305 prompt tokens plus a plan call inside the 120 s arm budget. | Same as above. |
| 8 B2 ValueError | Two kinds. T34/T38/T43: planner selected compare_batches on a single-scope ("whole") snapshot; `arguments_for` raises "comparison scope missing" before any evidence exists. T13/T16/T17/T19: compare_batches on a pair snapshot builds evidence above the 20,000-byte projection limit ("evidence projection exceeds limit"), a condition also seen when the harness crashed during T13 pre-enumeration (for a tool combination). T18 is the deliberately incompatible-scope question; the tool refused it. | Code path and ledger (no evidence stage, 12–19 s) consistent; the T13 enumeration message was recorded in `freeze-supplement.md` at the time (the original `errors.log` was overwritten on resume, a limitation); all other assignments are code-path inferences. |
| 3 B2 ValidationError | T14/T15/T20: plan get_batch_metrics + compare_batches on pair snapshots after planning succeeded. Bundle accepts at most 24 facts; two tools together are likely to exceed that. | Hypothesis (consistent with code; not reproduced). |

Other observed behaviour (not failures): when B2 did produce a draft it always abstained (`missing_evidence`), including on 5 questions where tools returned evidence; B1 abstained on 13 of 15 delivered drafts, including 2 (T21, T23) where the retrieved passage appears to contain the answer (optional human spot-check). This is a model-behaviour finding at 4B/FP32/2048, separate from the infrastructure failures.

The failures are not one defect: three independent limits (context window, deadline vs CPU latency, evidence-size/shape limits and planner misrouting) each broke a different subset. The context limit explains 18, not all.

## 4. Application functionality versus experimental performance

The deployed application works: the detector, analytics, dashboard, MCP tools, RAG and agent pass their software acceptance checks, and the synthetic and development experiments exercised the full pipeline. The held-out result measures something different: whether this model configuration, at a 2048-token context and a 120 s budget on CPU, can answer these 48 questions end to end. It cannot, and the shortfall is dominated by execution constraints, not by the verification idea.

## 5. Conclusions and limits

1. The study cannot show that P outperforms B1 or B2. P filtered 14 abstentions that contained no claims, rejected nothing and repaired nothing; its only measurable difference from B2 is zero by construction (same draft, nothing to filter). The verifier's value remains untested on real held-out drafts.
2. B1 produced the only substantive answers, 2 of 48, but at 4.2% coverage and 31% execution success this does not demonstrate B1 is adequate either.
3. The primary finding is empirical: a 4B FP32 CPU configuration within 2048 tokens and 120 s cannot run the planned agent on the held-out set. Honest low quality is distinct from a failing software check.
4. The original frozen run is retained unmodified as the primary result.

Limitations and deviations: (a) The freeze package did not pin verifier/code hashes, container images, vLLM arguments or embedding prefixes; these were reconstructed after the run (`freeze-supplement.md`, `identity-raw.txt`). (b) T13: after T01–T12 the runner crashed in its grant pre-enumeration, before any T13 model call or ledger write. Only the harness was patched (skip on that ValueError during enumeration). Pre-patch runner SHA `9fac5495aaa7c969fa73d52e821f5a06d4634fd71a2c3689e30e38fac82fceca`; post-patch `384945349177297b224a3daccdfd2d0f67c69d9b6a5371d24fb81605191d4468`. T01–T12 ran under the pre-patch runner and were not rerun; the experiment protocol, prompts, verifier and model settings were unchanged. (c) T03 and T46 have documented operational exposure; the 46-question sensitivity analysis excludes them. (d) Exception messages and HTTP bodies were not persisted. (e) One human review remains (two B1 answers, see the local packet). (f) Latency was measured on the VM at the application client, one sequence at a time; P has no separate timing. (g) Single run, no repetition; failure types are not independent samples.

Dev-versus-held-out divergence: no HTTP 400 occurred before the held-out window, including in development. Development evidence size was not compared with held-out size (hypothesis: smaller); whether development covered the pair-snapshot comparisons that failed on held-out was not checked. This was a gap in development coverage and a deadline-risk signal (88–104 s B1) that should have been raised before freezing.

## 6. Recommendations

- Treat context length, deadline and evidence size as pre-registered, development-validated parameters, with a development gate: every development arm must finish inside the deadline with margin, and the largest-evidence development case must stay under the context limit.
- Persist exception messages, HTTP status and body (redacted) and per-stage timings, including P's filter time.
- Pin verifier/code hashes, images, vLLM arguments and embedding prefixes in the freeze.
- Add a planner/tool-shape guard (only valid tool-snapshot combinations) validated on development.
- Cap fact counts and projection size by design rather than by exception.

## 7. Optional follow-up proposal (not authorized; no run without explicit approval)

Any rerun on the existing held-out questions is a **post-hoc exploratory experiment** and must say so; the frozen result above stays primary.

| Item | Proposal |
|---|---|
| Context limit | `--max-model-len 8192` (largest saved prompt 5,263 tokens plus 240 output) |
| Deadline | 300 s per arm (B2 answer prompts of ~4.4–5.3k tokens need roughly 150–250 s at the observed ~0.04 s per prompt token plus ~20 s overhead; development-verify before use) |
| Memory | FP32 KV cache ≈ 0.3 MB per token ≈ 2.4 GB at 8192 tokens, on top of the observed 17.7 GB for the generator. This fits the 24 GB container cap and 31 GB VM, with the embedder using 4 GB. A restart is required. |
| Time | Estimate 4.5–5 h; worst case about 8 h (48 × 2 × 300 s plus planning). Plus ~1 h of development-only checks. |
| Cost | Retail Standard_E4as_v4 East Asia is $0.334/h, so about $1.7–2.7 for the run plus about $0.4 for checks (estimate before student credit; deallocate afterward). |
| Required changes | The vLLM flag, the runner deadline, the generator's 120 s check (`generation.py` caps timeouts at 120 s), the planner/tool-shape guard, a raised fact/projection limit or compact projection, persisted error bodies, and a complete freeze package. Each change must be validated on the 12 development questions only. |
| Development checks | Largest development prompt below the limit with margin; all development arms within the deadline; compare_batches pair and whole cases reproduced and fixed deterministically; no use of held-out outcomes to tune. |
| Methodological implications | The held-out questions have been exposed, so results are exploratory, not confirmatory. Confirmatory evidence needs fresh questions or a new untouched split. A better option is a smaller or quantized model with a faster generator, which is a new, separately approved profile. |

## 8. M5 acceptance review (for owner decision; formal closure not declared)

| Requirement | State |
|---|---|
| M5.T1 bounded agent, persisted evidence | Closed earlier |
| M5.T2 benchmark, gold, rubric, freeze | Met locally; hashes recorded |
| M5.T3 B1/B2/P with same-draft ablation and a frozen profile | Met; freeze omissions disclosed |
| M5.T4 real execution of all arms, 48 questions | Met as an executed, recorded run; outcome degenerate |
| Grading of numeric and document claims | Automated parts complete; 2 human judgments pending; numeric not evaluable |
| Paired analysis, primary and sensitivity | Complete; shows no valid comparison between B2 and P |
| Failure audit | Complete; some causes are hypotheses |
| Citations, abstention, retrieval, latency | Reported; retrieval metrics beyond passage presence not computed |
| Independent review availability and limits disclosed | Disclosed; no independent reviewer used |
| Evidence the proposed agent outperforms baselines | **Not met and cannot be claimed** |

Closable with an inconclusive outcome: T1–T3 and the T4 execution, failure audit and analysis once the two B1 items are judged. Unmet: any claim about the verifier's effect, confirmatory model-quality conclusions, and independent review. The owner decides whether to close M5 as "executed, inconclusive" or to authorize the exploratory follow-up.
