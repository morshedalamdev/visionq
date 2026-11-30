# Private Azure deployment, November 30, 2026

## Operator entry point

Open [VisionQ](http://127.0.0.1:18100/) through the existing SSH forward on the Mac. React, FastAPI, PostgreSQL, MCP, retrieval, Qwen3-4B, EmbeddingGemma and YOLO11n execute on the same Azure VM. Only the API publishes a host port, bound to VM loopback. The Mac provides the browser and private transport. The forward command is in [the operations runbook](defense-demo.md).

In **Image upload**, choose a PNG or JPEG, create the request, then select **Inspect image / retry failed inspection**. The dashboard supplies released model ID `48c57c53-4b08-5a26-b429-ffe7bf3d2b43`. Registration badges describe the request's research registration state. The separate inspection record shows execution status, predictions and overlay. In **Analytics**, select NEU-DET v1 and run `fe274f2d`, then capture the snapshot. In **Agent evidence**, the two NEU-DET questions use a released snapshot or a cited performance document. Existing application-manual questions retain their original policy and history.

## Release and data

The active API/MCP mount is `/home/azureuser/visionq-full-m6-r1`. VisionQ serves the released 1,797-image catalog. The private source directory `/home/azureuser/visionq-detector-build/source` retains all 1,800 original JPEG and 1,800 XML files. Each file matched the M2 extracted-source inventory. The original inventory also lists one macOS metadata file excluded from the data archive. Do not add excluded source cases to the frozen release.

| Evidence | Verified Azure identity or result |
|---|---|
| Catalog | 1,797 assets, 4,182 annotations, 7,408 verified catalog objects in the migration |
| Research inference | 252 processed, 553 detections, 20 zero-detection images, 252 overlays |
| Checkpoint SHA-256 | `34754401c0f2becaa5c3ed12ce9d1d2c082471f77dd0ad167bde26d0e9db23d0` |
| Evaluation seal | `216bcf12491b92ed94511894ccb68a6130b41c43c17d983ccb16e63218d7e77b` |
| Performance seal | `c9625f52019aa1ebac03ee77f33e901f5b887e9b133a5679b5ab6778254dea4a` |
| Brave analytics snapshot | `915b7e26-b59c-53b3-adff-bb44da497dcb`, 252 processed and 553 boxes |
| Live MCP metrics answer | `54a09bdb-4e22-47ca-af3e-a5f2928b4a90`, verified 553, 77.25 s |
| Live RAG answer | `0993ebcc-a987-4cd0-8c79-941eab316bf0`, cited the Apple MPS measurement, 89.27 s |
| Brave operational upload | `17.png`, request `cc93d6b1-e6a1-4a9d-83cd-a13cd8f3bd35`, inspection `4f67fd89-877b-481c-875c-6889ae88a89a`, two rolled-in-scale detections, confidence 0.553 and 0.465 |
| Empty result | Inspection `744a40c6-3bfa-4d79-a669-52011fcb9294`, succeeded, empty detection list and displayed overlay |

An initial count question timed out at 120 s. The operational question now sends the primary scope alias and denominator in the model-facing claim. The immutable snapshot and MCP trace retain the full identifiers and filters. Eight exact request grants bind the private generation/embedding operations. The M5 experimental projection remains distinct.

## Concurrent measurement

One fresh upload with real YOLO execution, one document query through MCP/EmbeddingGemma, and one verified Qwen answer started concurrently. Over 81 samples the host retained at least 9,798.8 MiB available memory. The live request durations were 1.215 s for upload plus zero-detection inspection, 1.215 s for retrieval and 78.868 s for the agent. Inspection `61f6c689-8569-418f-b5b6-019267c7ead4` succeeded on its first attempt. The agent saved answer `c5f1ceb4-9ded-488b-8eaa-d91f21bdb830`.

| Service | Peak cgroup memory, MiB | Peak CPU, cores |
|---|---:|---:|
| API and detector | 719.5 | 1.44 |
| MCP | 130.7 | 0.16 |
| Qwen | 22,392.4 | 1.96 |
| EmbeddingGemma | 4,240.2 | 0.29 |
| PostgreSQL | 294.5 | 0.17 |

Memory includes memory charged to each cgroup, including file cache. Peaks occurred at different sample times. These are one-run deployment observations. Sealed model evaluation and MPS latency measurements retain their original hardware and provenance.

## Rollback and recovery

For application rollback use `/home/azureuser/visionq-defense-585d851a`, the preceding detector-enabled release. In `/opt/visionq/app` on the VM, run the following when rollback is required.

```sh
release=/home/azureuser/visionq-defense-585d851a
sudo env VISIONQ_DEFENSE_DIR="$release" docker compose \
  -f compose.yaml -f /opt/visionq/compose.azure.yaml \
  -f /opt/visionq/compose.models.yaml -f "$release/overlay.yaml" \
  up -d --no-deps --wait --wait-timeout 100 mcp api
```

To return to the integrated release use the same command with the active release directory above. This switches API/MCP while retaining the database and model services. The original pre-import application and database backup is `/home/azureuser/visionq-before-full-migration`. Database recovery should first target a separate database to preserve newer operator history.

The post-migration backup is `/home/azureuser/visionq-full-r1-backup`. It contains a PostgreSQL custom dump, active catalog and upload artifacts, application release, original source-data archive and SHA-256 manifest. The private Mac copy is `artifacts/m6-full-azure/post-migration-recovery`. All four archive hashes matched on both hosts. An isolated restore into `visionq_m6_integrated_recovery` passed frozen-run reconciliation, evaluation artifact hashes, snapshot readback, saved-answer/stage checks, uploaded image hashes and inspection overlay hashes. At capture, the backup included 13 answers, 21 stages, six analytics snapshots and four inspection records. Subsequent writes belong to later recovery points. Prior SSD and Blob recovery packages remain separate.

The serving image is `visionq-detector:m6-v2`. The build recipe is [deploy/Dockerfile.detector](../../deploy/Dockerfile.detector). Corresponding application source is available to the private operator at `/home/azureuser/visionq-detector-build/application-source.tgz`. Runtime image identifiers and model configuration fingerprints are in the private evidence directory `artifacts/m6-full-azure`. This backup uses the existing VM’s base services and cached model weights. Fresh offline restart of both model servers stays under the post-defense exception.

## Verification and outstanding work

427 Python unit/integration tests passed with mandatory PostgreSQL tests and two disposable clusters at revision `0010_inspections`. All 17 React tests passed and TypeScript/Vite produced the production build. On Brave, the authenticated Azure dashboard showed NEU-DET, both positive and empty inspections, the frozen analytics counts, and the saved agent citation. The original private tunnel was absent and was re-established on loopback port 18100. No VM resize or additional paid resource was needed.

M6.T1 deployment engineering and browser verification are complete under the existing offline-recovery exception. M5 real-data comparative acceptance remains open. Benchmark package review, scheduled development, experimental freeze and held-out grading have their own gates in [the M5 benchmark record](m5t2-benchmark.md).
