// Browser-only synthetic responses. Never import these into the application.
const path = require("node:path");
const date = "2026-11-28T09:00:00Z";
const digest = "a".repeat(64);
const ids = Array.from(
  { length: 9 },
  (_, i) => `00000000-0000-4000-8000-${String(i + 1).padStart(12, "0")}`,
);
const [
  datasetId,
  batchId,
  modelId,
  runId,
  uploadId,
  inspectionId,
  snapshotId,
  answerId,
  assetId,
] = ids;
const dataset = {
  id: datasetId,
  dataset_name: "Surface study · fixture",
  version: 1,
  evidence_kind: "synthetic",
  asset_count: 12,
  batch_count: 1,
  error_quality_issue_count: 0,
  warning_quality_issue_count: 1,
  release_manifest_sha256: digest,
  created_at: date,
};
const run = {
  id: runId,
  dataset_version_id: datasetId,
  batch_id: batchId,
  model_id: modelId,
  status: "succeeded",
  evidence_kind: "synthetic",
  architecture: "YOLO11n",
  model_sha256: digest,
  expected_items: 1,
  succeeded_items: 1,
  failed_items: 0,
  pending_items: 0,
  running_items: 0,
  created_at: date,
  started_at: date,
  finished_at: date,
  config: {},
};
const names = ["scratches", "patches", "inclusion"];
const detections = names.map((name, i) => ({
  ordinal: i,
  class_name: name,
  class_id: [5, 2, 1][i],
  confidence: 0.84 - i * 0.04,
  box_xmin: 24 + i * 40,
  box_ymin: 18 + i * 30,
  box_xmax: 66 + i * 40,
  box_ymax: 56 + i * 30,
}));
const image = {
  asset_id: assetId,
  status: "succeeded",
  image_sha256: digest,
  width: 960,
  height: 640,
  detection_count: 3,
  detections,
  image_url: "/app/artifacts/sample",
};
const question = "Which findings are supported by this inspection?";
const answer = {
  id: answerId,
  evidence_sha256: digest,
  evidence: {
    question,
    bundle: {
      evidence_kind: "development-fixture",
      trace: [{ tool: "read_metrics" }],
    },
  },
  stages: {
    original: { draft: {} },
    final: {
      status: "partial",
      verification_status: "Numeric checks passed · source cited",
      numeric_claims: [
        { metric_name: "predicted_box_count", value: 3, unit: "regions" },
      ],
      document_claims: [
        {
          excerpt: "Surface markings require operator review.",
          citation: {
            title: "Fixture inspection guide",
            section_title: "Review",
          },
        },
      ],
    },
  },
};
const upload = {
  id: uploadId,
  original_filename: "surface-sample.png",
  status: "ready",
  inference_state: "not_started",
  width: 960,
  height: 640,
  byte_count: 6400,
  media_type: "image/png",
  content_sha256: digest,
  created_at: date,
  updated_at: date,
};
const metrics = [
  ["batch_image_count", 1],
  ["processed_image_count", 1],
  ["predicted_box_count", 3],
  ["processing_coverage", 1],
].map(([metric_name, value]) => ({
  metric_name,
  value,
  unit: metric_name === "processing_coverage" ? "fraction" : "count",
  value_type: "integer",
  evidence_status: "synthetic",
  reason: null,
}));
const list = (items) => ({
  items,
  page: { limit: 100, offset: 0, has_more: false },
});
function fixture(dist, { exerciseFailures = false } = {}) {
  const state = {
    calls: 0,
    unexpected: [],
    uploads: [],
    records: [],
    saved: [],
    failCapture: exerciseFailures,
    attempt: 0,
  };
  async function respond(route) {
    const req = route.request(),
      u = new URL(req.url()),
      p = u.pathname.slice(4),
      post = req.method() === "POST";
    const json = (body, status = 200) => route.fulfill({ json: body, status });
    state.calls++;
    if (req.headers().authorization !== "Bearer visitor-fixture")
      return json({ detail: "Invalid operator token" }, 401);
    if (p === "/app/datasets") return json(list([dataset]));
    if (p === "/app/datasets/" + datasetId)
      return json({
        dataset,
        splits: { train: 8, validation: 2, test: 2 },
        quality_by_rule: [
          {
            rule_id: "Image dimensions",
            severity: "warning",
            count: 1,
            asset_count: 1,
          },
        ],
      });
    if (p === "/app/batches")
      return json(list([{ id: batchId, split: "test", member_count: 1 }]));
    if (p === "/app/runs")
      return json(list(u.searchParams.get("status") === "failed" ? [] : [run]));
    if (p === "/app/runs/" + runId)
      return json({
        ...run,
        dataset_name: dataset.dataset_name,
        dataset_release: 1,
        batch_split: "test",
      });
    if (p === "/app/runs/" + runId + "/images") return json(list([image]));
    if (p === "/app/inspections/capability")
      return json({
        available: true,
        uploads_available: true,
        reason: null,
        default_model_id: modelId,
      });
    if (p === "/app/uploads" && post) {
      state.uploads = [upload];
      return json(upload);
    }
    if (p === "/app/uploads") return json(list(state.uploads));
    if (p === "/app/inspections/" + uploadId)
      return json({ items: state.records });
    if (p === "/app/inspections/" + uploadId + "/" + modelId && post) {
      state.attempt++;
      const failed = exerciseFailures && state.attempt === 1,
        zero = exerciseFailures && state.attempt === 3;
      state.records = [
        {
          id: inspectionId,
          model_id: modelId,
          status: failed ? "failed" : "succeeded",
          attempts: state.attempt,
          last_error: failed ? "Fixture detector timed out" : null,
          provenance: { checkpoint_sha256: digest },
          result: failed
            ? null
            : {
                detection_count: zero ? 0 : 1,
                detections: zero
                  ? []
                  : [{ cls: 5, conf: 0.84, box: [345, 215, 625, 425] }],
              },
        },
      ];
      return failed
        ? json({ detail: "Inspection could not finish. Try again." }, 503)
        : json({ items: state.records });
    }
    if (
      p.startsWith("/app/inspections/" + uploadId + "/overlay/") &&
      state.records[0]?.result?.detection_count
    )
      return route.fulfill({
        path: path.join(__dirname, "sample-overlay.webp"),
      });
    if (
      p === "/app/artifacts/sample" ||
      p === "/app/uploads/" + uploadId + "/image" ||
      p.startsWith("/app/inspections/" + uploadId + "/overlay/")
    )
      return route.fulfill({ path: path.join(dist, "surface-study.webp") });
    if (p === "/agent/questions")
      return json({
        evidence_kind: "development-fixture",
        questions: [{ id: "study", question }],
      });
    if (p === "/agent/answers" && post) {
      await new Promise((r) => setTimeout(r, 450));
      state.saved = [
        { id: answerId, question, status: "partial", created_at: date },
      ];
      return json(answer);
    }
    if (p === "/agent/answers") return json({ items: state.saved });
    if (p === "/agent/answers/" + answerId) return json(answer);
    if (p === "/app/agent-fixture")
      return json({
        id: "example",
        evidence_kind: "development-fixture",
        status: "partial",
        question: "Example question",
        answer: "Illustrative evidence only.",
        citations: [],
        numeric_claims: [],
        tool_trace: [],
        verification_status: "illustrative",
      });
    if (p === "/analytics/context-snapshots" && post) {
      if (state.failCapture) {
        state.failCapture = false;
        return json({ detail: "Fixture snapshot unavailable" }, 503);
      }
      return json({
        id: snapshotId,
        payload_sha256: digest,
        payload: {
          scope_set: [
            {
              role: "primary",
              evidence: { coverage: { evidence_status: "synthetic" }, metrics },
            },
          ],
        },
      });
    }
    state.unexpected.push(p);
    return json({ detail: "Unknown fixture route" }, 404);
  }
  return { state, respond, question };
}
module.exports = { fixture };
