// Browser-only synthetic responses. Never import these into the application.
const { createHash, randomUUID } = require("node:crypto");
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
  dataset_name: "Steel surface study (sample)",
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
      evidence_kind: "restricted-local",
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
            title: "Surface inspection guide",
            section_title: "Review",
          },
        },
      ],
    },
  },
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
// The review stores the exact uploaded bytes. Only detector findings are simulated.
function imageSize(data, type) {
  if (
    type === "image/png" &&
    data.length >= 24 &&
    data.subarray(0, 8).equals(Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]))
  )
    return [data.readUInt32BE(16), data.readUInt32BE(20)];
  if (type === "image/jpeg" && data[0] === 255 && data[1] === 216) {
    for (let i = 2; i + 9 < data.length && data[i] === 255; ) {
      const marker = data[i + 1],
        length = data.readUInt16BE(i + 2);
      if (
        [
          192, 193, 194, 195, 197, 198, 199, 201, 202, 203, 205, 206, 207,
        ].includes(marker)
      )
        return [data.readUInt16BE(i + 7), data.readUInt16BE(i + 5)];
      if (length < 2) break;
      i += length + 2;
    }
  }
  return null;
}
function fixture(dist, { exerciseFailures = false } = {}) {
  const files = new Map();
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
      p = u.pathname.slice("/api/operator".length),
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
            rule_id: "DQ06",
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
      const bytes = req.postDataBuffer();
      if (!bytes || bytes.length > 20_010_000)
        return json({ detail: "Image too large" }, 413);
      const form = await new Response(bytes, {
        headers: { "Content-Type": req.headers()["content-type"] },
      }).formData();
      const file = form.get("file");
      if (!file || !["image/png", "image/jpeg"].includes(file.type))
        return json({ detail: "Unsupported image" }, 422);
      const data = Buffer.from(await file.arrayBuffer());
      const size = imageSize(data, file.type);
      if (!size) return json({ detail: "Invalid image" }, 422);
      if (state.uploads.length >= 25)
        return json(
          { detail: "Restart the local review to clear its sample library" },
          409,
        );
      const id = randomUUID();
      const record = {
        id,
        original_filename: file.name,
        width: size[0],
        height: size[1],
        media_type: file.type,
        byte_count: data.length,
        content_sha256: createHash("sha256").update(data).digest("hex"),
        created_at: new Date().toISOString(),
        status: "ready",
        inference_state: "not_started",
        dataset_version_id: null,
        batch_id: null,
        artifact_url: "/app/uploads/" + id + "/image",
        failure_reason: null,
      };
      state.uploads.unshift(record);
      files.set(id, data);
      return json(record);
    }
    if (p === "/app/uploads") {
      const offset = Number(u.searchParams.get("offset") || 0),
        limit = Number(u.searchParams.get("limit") || 100);
      return json({
        items: state.uploads.slice(offset, offset + limit),
        page: {
          offset,
          limit,
          has_more: state.uploads.length > offset + limit,
        },
      });
    }
    if (p === "/app/artifacts/sample")
      return route.fulfill({ path: path.join(dist, "surface-study.webp") });
    const parts = p.split("/");
    const upload = state.uploads.find((item) => item.id === parts[3]);
    if (upload && parts[2] === "uploads" && parts[4] === "image")
      return route.fulfill({
        body: files.get(upload.id),
        contentType: upload.media_type,
      });
    if (upload && parts[2] === "inspections") {
      const saved = state.records.find((item) => item.upload_id === upload.id);
      if (!parts[4]) return json({ items: saved ? [saved] : [] });
      if (parts[4] === modelId && post) {
        if (saved?.status === "succeeded") return json(saved);
        state.attempt++;
        const failed = exerciseFailures && state.attempt === 1,
          zero = exerciseFailures && state.attempt === 3;
        const box = [
          0.36 * upload.width,
          0.34 * upload.height,
          0.65 * upload.width,
          0.66 * upload.height,
        ];
        const row = {
          id: saved?.id || randomUUID(),
          upload_id: upload.id,
          model_id: modelId,
          status: failed ? "failed" : "succeeded",
          attempts: (saved?.attempts || 0) + 1,
          last_error: failed ? "Simulated detector timeout" : null,
          provenance: { checkpoint_sha256: digest },
          result: failed
            ? null
            : {
                detection_count: zero ? 0 : 1,
                detections: zero ? [] : [{ cls: 5, conf: 0.84, box }],
              },
        };
        state.records = [
          row,
          ...state.records.filter((item) => item.upload_id !== upload.id),
        ];
        return failed
          ? json({ detail: "Simulated timeout" }, 503)
          : json({ items: [row] });
      }
      if (parts[4] === "overlay" && parts[5] === saved?.id && saved?.result) {
        const rects = saved.result.detections
          .map(
            ({ box: [x, y, x2, y2] }) =>
              `<rect x="${x}" y="${y}" width="${x2 - x}" height="${y2 - y}" fill="none" stroke="red" stroke-width="3"/>`,
          )
          .join("");
        return route.fulfill({
          contentType: "image/svg+xml",
          body: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${upload.width} ${upload.height}" width="${upload.width}" height="${upload.height}"><image width="100%" height="100%" href="data:${upload.media_type};base64,${files.get(upload.id).toString("base64")}"/>${rects}</svg>`,
        });
      }
    }
    if (p === "/agent/questions")
      return json({
        evidence_kind: "restricted-local",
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
              evidence: {
                coverage: { evidence_status: "synthetic" },
                metrics,
                evaluation_links: {
                  available: true,
                  scope: "SIMULATED_PRIVATE",
                  items: [
                    {
                      sha256: digest,
                      kind: "evaluation",
                      evidence_class: "synthetic-development",
                      selection: {},
                      limitations: [],
                      results: {
                        ap_evaluation: { map50: 0.7, map50_95: 0.5 },
                        coverage: { evaluated_images: 10 },
                        operating_evaluation: {
                          result: {
                            micro: { precision: 0.75, recall: 0.6, f1: 2 / 3 },
                            macro_f1: 0.6,
                          },
                        },
                        environment: { host: "SIMULATED_PRIVATE" },
                      },
                    },
                  ],
                },
              },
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
