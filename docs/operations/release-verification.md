# Release verification

VisionQ v1 requires **two passing gates for the same Git SHA** before deployment approval. Record the SHA, GitHub run URL, local results and package checksums in the owner-held handover.

| Gate | Coverage |
|---|---|
| Public GitHub Actions | CLI parity, lint, formatting, unit tests, migrations, fixture seed/readback, two disposable PostgreSQL clusters, all public-safe integration cases, frontend tests, TypeScript and Vite build. Public Catalog explicitly deselects one private test by exact node ID. Skips in Catalog fail the job. |
| Restricted local acceptance | With the authorized detector artifacts available, run the entire suite on fresh disposable PostgreSQL clusters, including `tests/integration/test_upload_inspection.py::test_real_checkpoint_api_recovery`. The runner checks that the private test actually executed and every Python case passed. It also runs the frontend gate. |

For local acceptance use a clean checkout, Docker, Python 3.11.17 and the locked dependencies. Use `uv sync --locked --group train` in a fresh environment and `npm ci` under `src/web`. Recover the private checkpoint, model metadata and inspection sample from the authorized local backup. Run `bash deploy/test-release.sh` at the repository root. The strict suite exercises real CPU inference and persistence. The unit and browser fixtures supply synthetic inputs for reproducible UI and error checks.

The candidate frontend calls `/api/operator` through the existing private application entry point. Server-side response models project inspection geometry, confidence, scoped analytics, approved questions, verified findings and saved answers. Internal records remain in storage. Full evidence routes require a distinct engineering bearer credential. Leaving it unset disables access. The two registered NEU-DET questions are available in the operator assistant. Engineering fixtures remain accessible only to the engineering role.

Use `bash deploy/package-release.sh COMMIT NEW_DIRECTORY` to build the same-origin frontend and application overlay. Verify the package checksum and member manifest before installation. The private deployment runbook records target identities, backup restore evidence and the rollback command. Both CI gates precede the separate merge and deployment approvals. Live browser acceptance takes place against the deployed revision.
