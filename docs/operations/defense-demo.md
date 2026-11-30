# Private defense demonstration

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
