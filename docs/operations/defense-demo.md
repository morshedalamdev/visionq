# Private defense demonstration

**Current Azure deployment.** Use the [single-dashboard release and rollback runbook](full-azure-deployment.md). The hybrid instructions below document earlier recovery points.

The existing VM serves React at its loopback port 8000. The API is available
under /api, and the health endpoints remain reachable at /ready and /health.
Open an SSH forward from the presentation machine.

```sh
ssh -NT -o ExitOnForwardFailure=yes -o StrictHostKeyChecking=yes \
  -i ~/.ssh/visionq-ssh-key.pem -L 127.0.0.1:18100:127.0.0.1:8000 \
  azureuser@20.2.8.184
```

Open http://127.0.0.1:18100/ and enter the private operator token in the password
field. The React build contains no operator credential. The session keeps the
token in browser session storage. Close the tab after the demonstration.
Use the synthetic dataset and batch for dashboard inspection. Open the agent
history and select answer 6de2f8bb-78ef-4910-b730-6cd7705049ea. Its status is
answered. Display the original response, cited manual passage and tool trace.
The approved metrics question can also be submitted live. Allow the full
120-second question deadline. If generation times out, retain the failure and
show the saved answer with its recorded identity.

The live application release is under ~/visionq-defense-585d851a on the VM.
The API and MCP use its read-only source mount over their existing dependency
image. For future Compose operations include deploy/defense.compose.yaml
(deployed as overlay.yaml) after the two existing Azure overlays and set
VISIONQ_DEFENSE_DIR to that absolute release path. The remote pre-upgrade backup
is ~/visionq-pre-defense.dump, mode limited to its owner. A restore into the
separate visionq_defense_recovery_585d database recovered revision
0007_upload_requests, one inference run and one snapshot. The active database
is at 0009_agent. No local catalog import was used. The saved answer's canonical
JSON digest before and after an API/MCP restart was
f48b07aca1c0c95dff3b452bb4afc19e3021183775365d17e8c5191a57bb6d88.

The defense rehearsal should confirm the operator login and saved-answer view
on the actual presentation browser. Preserve the saved-answer demonstration
as a fallback alongside a clearly labeled recording. This deployment check
does not establish real-data research scores or fresh hybrid Blob recovery.

## Fresh recovery and two-part rehearsal, November 30

Fresh hybrid catalog recovery passed. Evidence is under artifacts/m6t1-fresh.
Six newly downloaded private Blob control files (3,615 bytes) selected the USB
SSD backup. A fresh PostgreSQL cluster at revision 0009_agent began with zero
dataset versions. Restore matched the original catalog and all 7,175 object
hashes. All six missing/corrupt control and offline-object checks rejected
damaged copies. The local recovered catalog includes 1,797 assets and 4,182
annotations. The backup predates inference, agent history and model-serving
assets. Full-project disaster recovery remains open for those later components.
The separate Azure rollback test restores the VM's synthetic database.

1. On the local Mac, display the frozen test-run evidence in
   artifacts/m3t3-real/report.md. The raw-row recount of prediction-snapshot.json
   reverified 252 successful images, 553 boxes and 20 successful images without
   predictions. Use the local dashboard or previously captured local screenshots
   for overlays. Keep this part entirely on the Mac.
2. Open the private tunnel described above. For the current rehearsal session
   the alternate forwarded port is 18110. Open http://127.0.0.1:18110/ while
   that forward is active. Sign in using the operator credential. Select the
   saved metrics question from history. Check its question, date, final status,
   readable cited statement, source, tools and unverified-original disclosure.
   Expand the evidence section and compare the stored evidence hash. Use the
   previously verified answer ID above if multiple entries share a question.
3. Confirm no Generate answer action is needed to reopen history. Check that the
   synthetic dashboard fixture remains labeled separately. Record the result on
   the presentation browser before considering the end-to-end visual gate passed.

The updated history and answer presentation were deployed through the private
application path. The production React build and 13 frontend tests passed.
Post-update browser acceptance is pending. A displayed source citation supports
audit of the claim and should be interpreted with the saved verification status.

## Post-catalog recovery supplement

On November 30 the Mac had 72 GiB free and the owner-selected USB SSD had
11 GiB free. A new private directory on each holds the supplement. Keep the
original USB catalog backup and its separately verified Blob anchor alongside it.
The SSD directory is /Volumes/250GB SSD/VisionQ-M6-recovery-x8kpdl7n.
The local copy is artifacts/m6t1-recovery-x8kpdl7n. In that directory run:

```sh
shasum -a 256 post-catalog.tar.gz azure-application.dump
```

Expected digests in order:
```text
b26639d5080dbf1e549442852f4001ff4ae2852e0a71e709a0ad61eee766abdf
afe5adad67248f75afc02f6acb7b2cf2594a803b2ea1c6d908fe4a6ab699ca17
```

Extract the verified archive into a new, empty private local directory. The
archive contains 5,186 files and receipt.json and members.json accompany it.
All extracted member digests matched. Recovery checks covered the selected
trained checkpoint, all 252 overlays, 553 saved detection rows, seven local
saved-answer payloads including their evidence and stages, and the M5 benchmark
seal. The raw-row recount succeeded without running the detector. The archive
preserves these files and research records. Rebuilding a single running local
application with all later rows and file references remains a separate check.

The second file is the CURRENT Azure application database at 0009_agent.
A fresh pg_restore --exit-on-error --no-owner into an isolated Azure database
recovered one answer and two stages. The saved evidence and stage table exports
matched the live database digest b3616fca23f7c46568c77e3a4e87489dc2dcd4708452d83d3c21eaab8fcb2817.
Keep the local research archive off Azure. Azure model container image ID
50a08e0381da7779a29f919db21cb47d7c64cbdc35130be71937d2dad8791b2a
was healthy for both services. The active model Compose file digest was
58a6646a41ea36035dbc3c9b4c240fffce272253809a0974eb8fa4b9456f268a.
The supplement retains the serving recipe, revisions and operations evidence.
The CPU runtime image, Qwen/EmbeddingGemma weight bytes, operator secrets and
cloud resources require separate recovery. Offline dual-model restart remains
unverified. Store the unencrypted SSD under physical control.


## Restored application integration and browser review

The owner reports successful private Azure presentation-browser inspection.
The System Designer reviewed both screenshots. Dashboard access, authentication,
metrics answer, readable claims, citations, verification status, MCP trace and
unverified-original labeling passed. The image lookup received an answer ID in
the inference-run field and rejected it as expected. No defect was recorded.

The USB supplement was reopened and verified against its recorded SHA-256.
The isolated restored catalog now contains the original inference and batch IDs,
model record, selected checkpoint bytes, 252 image results, 553 detections,
252 overlay records and their checked bytes. Seven historical local agent answers
were reconstructed under their original IDs and matched their exported payloads
through authenticated FastAPI reads. Database insertion timestamps for these
reconstructed agent rows are recovery timestamps. The recovered application
listed the real run's images and served an overlay matching its stored digest.
Unauthenticated access was denied. The file returned by that API is available
at artifacts/m6t1-fresh/recovered-demo-overlay.png for the local demonstration.

For the remaining visual checks, refresh the Azure dashboard and reopen the metrics
answer from history. Separately open the recovered overlay on the Mac and show
the real inference run ID fe274f2d-4def-575b-8aa1-a46c04f61624. The Azure saved
answer ID is 6de2f8bb-78ef-4910-b730-6cd7705049ea. Offline model-serving recovery
and the outstanding real-data research acceptance retain their previous status.


## November 30 — final defense demonstration checks

The System Designer accepted both screenshots. In Azure answer history,
application-only answer `6de2f8bb-78ef-4910-b730-6cd7705049ea` reopened as
`answered`, with the Metrics citation, search_documents trace, original draft
labeled unverified and immutable bundle hash visible. The earlier automated
API/MCP restart preserved its canonical answer JSON SHA-256
`f48b07aca1c0c95dff3b452bb4afc19e3021183775365d17e8c5191a57bb6d88`.

The recovered local run `fe274f2d-4def-575b-8aa1-a46c04f61624` displayed
the rolled_in_scale bounding box at confidence 0.55. Pillow comparison confirmed
all 200 × 200 RGB pixels in the reviewed overlay match the previously authenticated
recovered API response. That response's PNG SHA-256 is
`1953c5318d935deef95c83f31bb939877dd08d1d6e061d6a9b10382eaab2fabb`.
The two reviewed PNGs are retained locally in artifacts/m6t1-final-visual/.
Both visual gates are complete.

Offline dual-model serving remains open. The recorded FP32 pair peaked at
21.457 GiB on Azure. The 16 GiB MacBook Air allocated 7.75 GiB to Docker.
The recovery supplement covers the serving recipe and revisions. An isolated
compatible host with sufficient memory, the pinned CPU image and both authorized
weight sets is required to test a disconnected start, generation and embedding.
The separate 24 GB Mac mini has no verified headroom for this configuration.
Real-data M5 execution and final research acceptance remain pending.

## November 30 — application review and recovery decision

The System Designer accepted the visual demonstration and verified recovery
results. The owner deferred the outstanding disconnected Qwen and EmbeddingGemma
restart and inference test until after the defense. M5 real-data research
acceptance remains pending. December 1 is the final development day. December 2
is reserved for the report, presentation, demonstration preparation and rehearsal.

The locally tested dashboard revision adds operator sign-out for session
credentials, confines the build-time token fallback to development, shows the
saved answer ID, removes the inactive fixture question form and omits the repair
panel when no repair was persisted. The sidebar now describes evidence scope
accurately on either host. Inspection directs operators to Run history, and
paired analytics shows both source values, signed change and relative percent.
The comparison regression verified 8 to 6 renders as −25%. All 13 React tests
passed across six files. TypeScript and the production build passed, and a
synthetic build-time token was absent from the generated distribution.
These changes are local. The reviewed Azure release remains the defense baseline.


## M6 operational acceptance and Azure application update — 30 November 2026

Owner/System Designer visual acceptance correlated pixel-for-pixel with all six
persisted overlays. Files 1/2/3/4/5/9.png contain 1/1/3/3/2/1 detections across
all six classes, using checkpoint 34754401c0f2becaa5c3ed12ce9d1d2c082471f77dd0ad167bde26d0e9db23d0.
See artifacts/m6-inspection-acceptance/screenshot-correlation.json. Combined with
14 API/upload tests, actual process-kill/restart/retry, full research-table hashes
and accepted UI evidence, the single-image operational workflow is accepted.
This is software acceptance, not research accuracy. Existing disposable test
records with missing temporary overlays remain distinguishable from accepted
records; no frozen evidence was repaired or overwritten.

History now defaults to the latest inspection with an expand control, class
names and one-decimal box coordinates. All 15 frontend tests and production
build passed. Persisted overlay labels are unchanged; overlap improvement remains
open to avoid silently changing accepted overlay hashes.

Azure investigation found crazing_5.jpg, 23,226 bytes, checksum
efcdf6413c7265a1492cf9e9de37ae8b260061b60b06a0212dc9c9b840cb4ab2,
created 17:53:13 China time November 30. Owner explicitly authorized deletion.
One matching upload record was deleted and its staged bytes confirmed absent.
No image was downloaded during investigation. Local evidence remains untouched.

Application-only update deployed to the existing release mount. Prior release
is preserved at /home/azureuser/visionq-m6-before-update/release; database.dump
in that directory restored successfully into visionq_m6_update_rollback at
0009_agent with two evidence records and four stages. Migration 0010 applied.
Only API container recreated; model containers and tunnel left unchanged.
VISIONQ_LOCAL_INSPECTION=0 and VISIONQ_DISABLE_UPLOADS=1 on Azure. Ready, saved
answer reopening, unauthenticated denial and empty upload history passed.
API guard rejects further uploads. Rollback uses the preserved source release
with the same Compose overlays; additive 0010 remains backward compatible.
Do not restore the pre-update database over newer answers without review.
Browser post-deployment verification remains open: native Brave navigation timed
out while selecting the VisionQ window. Broader review and label improvement
remain open; M6 is not closed. No commit or push.


## M6.T1 final closure audit — 30 November 2026

This is the current closure decision; older task/status tables are historical.
No new features added in this audit. M6.T1 remains awaiting only the requested
post-deployment browser result; do not mark an unreported check passed. Once
that check passes, M6.T1 is eligible for closure under the already approved
hybrid recovery and deferred offline dual-model exceptions. M5 research
acceptance is not implied by M6.T1 closure.

| Original M6.T1 criterion | Evidence/status |
|---|---|
| Integrated deployed Compose stack and access isolation | Five Azure containers healthy; readiness, authenticated saved-answer retrieval and unauthenticated rejection passed on this audit |
| Failure recovery/history persistence | Previously verified actual local API kill/retry/restart, saved answers, detector results and overlays; retained evidence unchanged |
| Fresh hybrid recovery, counts/hashes and negative cases | Accepted cloud control plus independent USB recovery and supplement; catalog, detector and answer checks recorded in defense runbook |
| Rollback | Prior release and database.dump present; prior isolated restore verified; current schema 0010_inspections |
| Cloud operations/deallocation | Prior owner-verified deallocation on November 25; currently Standard_E4as_v4 running, intentionally left unchanged for the accepted demo; no new power action required |
| Cost/backup/cleanup runbook | Existing Azure operations plan and restored backup evidence reconciled; current cost totals below. Final retention/package ledger belongs to M6.T4 |
| Both models restart disconnected | Explicitly deferred until after defense; not passed |
| Latest deployed browser behavior | Specific manual request pending after repeated native Brave window-selection timeouts |

Final regression: 331 Python unit tests passed in 5.59s; 9 affected database/API
integration tests passed in 6.91s; 15 frontend tests passed; TypeScript and
production build passed; diff check passed. This is the relevant final regression,
not a claim that every historical restore suite was rerun. The database integration
uses the isolated local inspection database and real checkpoint where specified.
Latest label presentation changes are locally built only and are optional;
they are not a new M6.T1 deployment prerequisite.

Azure Cost Management ActualCost MonthToDate query returned USD 14.694428
(pre-tax): VM 11.973923714, Storage 2.0083574, Virtual Network
0.712138888888889, Bandwidth 0.000007810592651367. Evidence:
artifacts/m6-closure/cost.json. Reporting may lag. This supersedes the historical
November 25 $3.48 observed total, not the credit expiry. Remaining student credit
has not been independently queried; do not subtract this from stale credit and
label the result a verified balance. Credit expiry remains owner-confirmed
November 12, 2028; retention plan through November 13, 2027.

Current Azure restrictions reverified: detector disabled, uploads disabled,
empty upload history. Prior removed-image checksum absent from active artifact
store. No forensic purge of unknown caches/WAL/snapshots is claimed. Rollback
assets and verified recovery packages preserved.

Outstanding v1.0 requirements: M1–M4 and M5.T1 closed; M5.T2–T3 locally complete
under progression exception; M5.T4 real-data execution/grading/paired analysis
and formal M5 acceptance await rights clearance and final execution-profile
freeze. Synthetic experiments cannot satisfy that requirement. Offline serving
requires an authorized capable host and pinned runtime/weights after defense.
No new host, model, provisioning or data transfer is authorized by this audit.

Next executable planned task is M6.T2 report assembly from accepted module notes
and actual evidence. A complete report draft was not found in the reviewed docs
inventory (the original proposal is not the final report). Methods, architecture,
software verification and limitations can be written now. Final real-data LLM
results are genuinely blocked by the M5 rights/execution gate; record pending
results honestly. M6.T3 figure/citation/appendix/proofreading gate follows the
draft. M6.T4 final slides/recording/reproduction package, final resource ledger,
retention handoff and rehearsal remain. No task closure, thesis submission or
supervisor approval is invented. Development through December 1, writing/demo
preparation December 2, defense December 3 at 09:00 China time.


## M6.T1 capability defect correction — 30 November 2026

Owner withdrew full browser acceptance. M6.T1 remains OPEN/fix verification
pending, superseding closure eligibility statements. Added uploads_available to
authenticated inspection capability API. Frontend hides the entire upload form
until explicit true capability; capability failure stays closed. File selection
and submit handlers also guard availability. Backend upload enforcement remains
independent. Local authorized workflow retains its enabled path.

17 frontend tests passed, including disabled/failed capability no-controls and
no-submit regressions; TypeScript/build passed. Six upload unit tests passed,
including capability authentication and disabled backend rejection before image
decode/storage. Existing local enabled-upload flow regression passed.
Deployed application-only capability package with additional exact release copy
at /home/azureuser/visionq-before-capability-20261130. No schema/model change.
Azure API confirms uploads_available=false and available=false. New browser
visual confirmation requested specifically for hidden upload form/guidance;
not yet received. Existing auth, tunnel and rollback assets preserved.

Agent investigation: nine saved Azure records read without generating answers.
Five are answered with original/final stages; four are abstained with final
failure 'agent request did not complete'. Screenshot incomplete answer
62471aa4-aca0-4fc4-ab93-6a91c8f76e85 now has its final abstention persisted.
Thus incomplete display was transient, not permanent data loss. Historical
failure metadata does not distinguish timeout from other handled generation
errors; root cause remains unresolved. Do not reinterpret these failures as
successful answers or tune frozen research prompts. Continue diagnostics and
verify refreshed history behavior before closing the identified agent concern.
No commit or push.
