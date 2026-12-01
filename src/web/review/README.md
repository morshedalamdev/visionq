# VisionQ UI V2 implementation review

Local review on 1 December 2026. Branch `ui-v2` starts at committed main `78c4121`. The implementation, review fixtures and screenshots live under `src/web`. The original checkout stayed on main. This work made no Azure requests, deployment changes, research changes or backend contract changes.

## What changed

| Experience | Before | UI V2 |
|---|---|---|
| Public entry | Operator-token form was the first screen | Public product introduction, illustrative inspection preview, detector evaluation, workflow, project information and footer. Protected data loads only after the dashboard entry. |
| Overview | Dataset quality opened in a dark sidebar shell | Five top-level destinations, a release KPI, inspection entry, class distribution, recent runs and assistant entry. Counts come from the selected release and displayed image-results page. |
| Inspection | Upload and stored overlays occupied separate destinations | Drop or select a file, preview it, press **Inspect image** once and see the returned findings. Reopen an image, toggle its display boxes, read confidence percentages and compare the original photograph with the saved annotation. Uploaded photos, history details and grouped images use the same findings view. |
| AI Assistant | Development form, raw evidence and example output shared the page | Supported-question composer, user question and supported answer, partial and abstained states, readable source excerpts and a dedicated saved-answer library. |
| Analytics | Separate scope controls and nested metrics | Run analytics and dataset quality share a destination. Snapshot KPIs, percentages, split bars, scoped comparisons and evaluation evidence retain their source units and labels. |
| History | Run cards and disconnected answer buttons | Searchable, sortable run records, operational image history and saved answers. Reopening a record reuses existing results. |

The public evaluation strip uses the recorded 252-image frozen evaluation, AP50 of 72.8% and operating recall of 66.4%. The brushed-steel product preview is an original illustration. [Detector evaluation record](../../../docs/research/m3t2-real-evaluation.md)

## Brand and accessibility

The supplied PNG serves as the favicon and appears with VisionQ in the landing header, access header, dashboard navigation and landing footer. Its bytes match the supplied original, SHA-256 `d5bbb9fc2bb8444d49c2e5e618df2c0a748707102214ab985e76088a3760d976`. The landing page uses the owner’s revised open-source wording. Inter and the selected Lucide icons are local assets with their license notices.

| Use | Values |
|---|---|
| Primary, hover, pressed | `#E31C25`, `#B31220`, `#90121C` |
| Subtle, soft, brand border | `#FFF6F6`, `#FDE8E9`, `#F2B9BC` |
| Canvas, surface, text | `#F5F5F3`, `#FFFFFF`, `#18181B` |
| Error and error surface | `#861444`, `#FFF1F6` |

White text on primary, hover and pressed colors measures **4.71:1**, **6.94:1** and **9.17:1**. Small accent text on the canvas uses the darker accent at **6.36:1**. Error text on its tinted surface measures **8.72:1**. Success and warning text on their respective surfaces measure **6.35:1** and **6.95:1**. Status text, labeled chart values, active-navigation semantics, keyboard focus rings and selected-row indicators supplement color. The active navigation foreground and background switch together after browser testing caught transient low contrast.

## Verification

- Vitest passed **23 of 23** tests across eight files. Coverage includes auth-bearing artifact requests, pagination races, scope changes, upload validation and retries, zero detections, unavailable capabilities, paired comparisons, citations, saved answers and abstention.
- TypeScript project checks and the Vite production build passed. No package or lockfile change was needed.
- Chrome passed the complete synthetic visitor journey at **1440 × 960**, **820 × 1180** and **375 × 812**. Each opened the public site, followed navigation, rejected an invalid token, signed in, uploaded an image, recovered from detector failure, toggled overlays, inspected a zero-result record, generated a partial answer, reviewed a cited source, reopened saved records, filtered history, retried analytics and signed out. Direct navigation after sign-out returned to operator access.
- Axe 4.14.0 reported zero WCAG 2/2.1 A/AA violations across all **54 revised UI captures**. The harness checked keyboard skip-link focus, page-wide overflow, broken rendered images, JavaScript errors and unexpected API calls. The exercised 401 and 503 responses covered invalid access, failed detection and a failed analytics request. These checks cover the exercised Chrome states. Screen-reader user testing, other browser engines and live inference acceptance remain outside this verification.
- A separate Chrome smoke test signed into the running loopback review launcher, uploaded a photograph, opened the saved annotation and received a cited example answer.

## Operator workflow and data boundaries

The new inspection page submits only the selected file. It uses the registered default from the authenticated capability endpoint, retains the upload ID for retries, and handles both successful execution response shapes. A host without an enabled detector and configured default must expose that capability before it can offer one-button inspection. There is no fallback to a guessed model or research dataset.

The assistant presents the server's supported questions. A reset clears the local exchange. Saved answers reopen through a read operation. Citations and final supported findings are visible in the conversation. The operator presentation reads final supported claims, their units and denominators, relevant defect filters, verification outcome and quoted source text. It omits drafts, internal references and execution stages. Source text that resembles a technical payload or connection instruction is withheld as a whole to preserve quotation accuracy. The existing service retains the full evidence and verification record.

Image history opens as a searchable library. It reads inspection summaries for up to ten images per API page. Opening one shows a dedicated result and available earlier inspections. Group history retains scope, date and status filters. Analytics shows processing outcomes and defect distribution directly from group and image records. View analytics and Compare results capture the immutable evidence required for reproducible metrics. The distribution explicitly counts the current page of images. Exact release-wide exclusion lists are unavailable from the dataset summary endpoint. Errors and warnings are reported as findings rather than treated as exclusions.

## Final information-boundary review

| Information | Operator experience |
|---|---|
| Workflow | Upload a photo, inspect it, reopen results by filename or group date, ask a supported question, and compare inspection groups. Group navigation uses browser history state so the address bar contains a readable route. Existing bookmarked group links still open. |
| Supporting evidence | Numbered regions match the findings list. Each finding shows its category and confidence. A successful empty result shows the integrity limitation without directions to review marks. The assistant distinguishes verification outcomes and presents quoted sources separately from measured findings. Model evaluation exposes labeled accuracy measurements, category results and processing times. |
| Engineering and research | The frontend no longer renders generic response objects, coordinates, checksums, raw failures, database identifiers, model registration, manifests, snapshot identities, tool traces or draft output. API calls still carry the identifiers and geometry needed to retrieve records and draw overlays. |

**Image identity.** The inspection action uses the stored upload filename and validates the upload and detector references on the returned result. The browser test uploaded two different images, exercised a failed attempt and retry, reopened both from history and compared the exact photograph bytes with each stored upload. It also followed a saved inspection group and reloaded its clean address. Grouped research image records lack a filename in the current contract, so those images use a numbered selector within the dated group.

**Regression checks.** At each capture the browser suite inspected page text, including closed details, plus accessible labels, titles and placeholders for internal metadata. It rejected raw code blocks, tested navigation, checked for overflow and broken images, and ran axe. In addition to the mock visitor journeys, component tests supplied an incorrect upload reference, a private source passage, a structured excerpt, internal error text and research environment metadata. The frontend omitted those fields while retaining readable evidence. These checks cover the exercised data and interactions.

**Backend approval item.** Source inspection confirmed bearer-token checks on the dashboard, inspection, analytics and agent routes used here. The public landing page made zero protected requests. The same authorized operator token can still receive complete inspection rows, research configuration and hashes, full snapshot evidence, and agent evidence with prompts, generator details and raw verification stages. Client-side formatting cannot restrict inspection of those network responses. This review found excess data for signed-in operators. It did not establish anonymous access or evaluate the deployed service.

The smallest server change is to apply an operator-specific response schema and authorization scope to the existing reads **and** the corresponding creation responses. Return display fields, opaque references needed for navigation, geometry, final verified claims, and source excerpts explicitly approved for operators. Filter known development questions and saved records on the server, including history summaries. Require a separate privileged scope for full evidence retrieval and engineering fixtures. Keep the underlying evidence and snapshots intact. This proposal requires owner approval. This frontend revision makes no backend change.

## Screenshots

[Original entry](screenshots/desktop-before-entry.png) · [Original dashboard](screenshots/desktop-before-dashboard.png). All operational screenshots below use synthetic fixtures.

| Page or interaction | Desktop | Tablet | Mobile |
|---|---|---|---|
| Public landing | [Desktop](screenshots/desktop-landing.png) | [Tablet](screenshots/tablet-landing.png) | [Mobile](screenshots/mobile-landing.png) |
| Access rejection | [Desktop](screenshots/desktop-access.png) | [Tablet](screenshots/tablet-access.png) | [Mobile](screenshots/mobile-access.png) |
| Overview | [Desktop](screenshots/desktop-overview.png) | [Tablet](screenshots/tablet-overview.png) | [Mobile](screenshots/mobile-overview.png) |
| New inspection | [Desktop](screenshots/desktop-inspection.png) | [Tablet](screenshots/tablet-inspection.png) | [Mobile](screenshots/mobile-inspection.png) |
| Invalid file | [Desktop](screenshots/desktop-invalid-upload.png) | [Tablet](screenshots/tablet-invalid-upload.png) | [Mobile](screenshots/mobile-invalid-upload.png) |
| Failed detector attempt | [Desktop](screenshots/desktop-failed-inspection.png) | [Tablet](screenshots/tablet-failed-inspection.png) | [Mobile](screenshots/mobile-failed-inspection.png) |
| Detection result | [Desktop](screenshots/desktop-result.png) | [Tablet](screenshots/tablet-result.png) | [Mobile](screenshots/mobile-result.png) |
| Successful zero detections | [Desktop](screenshots/desktop-zero-detections.png) | [Tablet](screenshots/tablet-zero-detections.png) | [Mobile](screenshots/mobile-zero-detections.png) |
| Reopened stored run | [Desktop](screenshots/desktop-stored-run.png) | [Tablet](screenshots/tablet-stored-run.png) | [Mobile](screenshots/mobile-stored-run.png) |
| Assistant entry | [Desktop](screenshots/desktop-assistant.png) | [Tablet](screenshots/tablet-assistant.png) | [Mobile](screenshots/mobile-assistant.png) |
| Partial answer and verification | [Desktop](screenshots/desktop-verified-partial.png) | [Tablet](screenshots/tablet-verified-partial.png) | [Mobile](screenshots/mobile-verified-partial.png) |
| Captured analytics | [Desktop](screenshots/desktop-analytics.png) | [Tablet](screenshots/tablet-analytics.png) | [Mobile](screenshots/mobile-analytics.png) |
| Dataset quality | [Desktop](screenshots/desktop-quality.png) | [Tablet](screenshots/tablet-quality.png) | [Mobile](screenshots/mobile-quality.png) |
| Run history | [Desktop](screenshots/desktop-history.png) | [Tablet](screenshots/tablet-history.png) | [Mobile](screenshots/mobile-history.png) |
| Operational upload history | [Desktop](screenshots/desktop-uploaded-history.png) | [Tablet](screenshots/tablet-uploaded-history.png) | [Mobile](screenshots/mobile-uploaded-history.png) |
| Reopened saved answer | [Desktop](screenshots/desktop-saved-answer.png) | [Tablet](screenshots/tablet-saved-answer.png) | [Mobile](screenshots/mobile-saved-answer.png) |
| Image library | [Desktop](screenshots/desktop-image-library.png) | [Tablet](screenshots/tablet-image-library.png) | [Mobile](screenshots/mobile-image-library.png) |
| Saved answer list | [Desktop](screenshots/desktop-answer-library.png) | [Tablet](screenshots/tablet-answer-library.png) | [Mobile](screenshots/mobile-answer-library.png) |

## Local review

From the dedicated worktree, run the following commands. The current worktree already contains the frontend dependencies.

```sh
cd /Users/morshedalam/.codex/worktrees/visionq-ui-v2/visionq/src/web
npm test
npm run build
PORT=43723 node test-browser/preview.cjs
```

Open [the local review site](http://127.0.0.1:43723/) and enter the synthetic token `visitor-fixture`. The launcher keeps fixture state in memory and binds only to loopback. The interactive review retains up to 25 uploaded photographs in memory per process and returns illustrative findings against each photograph. Assistant answers replay a fixed example. Failure and zero-detection scenarios are enabled separately by the visitor test harness. Restart the launcher to reset the sequence. Stop it with Ctrl-C.

To rerun the visitor suite, use `node test-browser/visitor.cjs` from the same directory with an existing Playwright and Chrome installation. `PLAYWRIGHT_MODULE` can point to the installed module, `CHROME_PATH` to the browser executable and `AXE_SCRIPT` to an installed axe-core browser script. Set `UI_BEFORE_DIST` to a baseline build for the optional before screenshots. The suite intercepts all browser requests and persists its screenshots under `review/screenshots`.

## Contract boundaries

The assistant accepts configured question IDs and reopens individual saved answers. Free-form conversation would need a new backend capability. Class counts describe the currently displayed page of run images. Run search and sorting explicitly apply to the current API page, and saved-answer search covers the records returned by the history endpoint. Global cross-page aggregates or full-text server search would require an approved API extension. Publication and external repository visibility remain separate owner decisions.
