export type EvidenceKind = "synthetic" | "released";
export type RunStatus = "pending" | "running" | "succeeded" | "partial" | "failed";

export interface Page {
  limit: number;
  offset: number;
  has_more: boolean;
}

export interface Dataset {
  id: string;
  dataset_name: string;
  version: number;
  evidence_kind: EvidenceKind;
  created_at: string;
  asset_count: number;
  batch_count: number;
  latest_ingestion_status: string | null;
  error_quality_issue_count: number;
  warning_quality_issue_count: number;
}

export interface DatasetSummary {
  dataset: Dataset;
  splits: Record<string, number>;
  quality_by_rule: Array<{
    rule_id: string;
    severity: "warning" | "error";
    count: number;
    asset_count: number;
  }>;
}

export interface Batch {
  id: string;
  kind: string;
  split: string | null;
  member_count: number;
}

export interface InferenceRun {
  id: string;
  batch_id: string;
  model_id: string;
  status: RunStatus;
  evidence_kind: EvidenceKind;
  architecture: string;
  expected_items: number;
  succeeded_items: number;
  failed_items: number;
  pending_items: number;
  running_items: number;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
}

export interface RunDetail extends InferenceRun {
  batch_kind: string;
  batch_split: string | null;
  dataset_name: string;
  dataset_release: number;
}

export interface Detection {
  ordinal: number;
  class_id: number;
  class_name: string;
  confidence: number;
  box_xmin: number;
  box_ymin: number;
  box_xmax: number;
  box_ymax: number;
}

export interface ImageResult {
  asset_id: string;
  status: "pending" | "running" | "succeeded" | "failed";
  width: number;
  height: number;
  detection_count: number | null;
  image_url: string;
  overlay_url: string | null;
  detections: Detection[];
}

export interface Metric {
  metric_name: string;
  value: number | null;
  unit: string;
  denominator_name: string | null;
  denominator_value: number | null;
  reason: string | null;
}

export interface Comparison {
  left: { value: number | null };
  right: { value: number | null };
  metric_name: string;
  unit: string;
  absolute_delta: number | null;
  relative_delta: number | null;
  percentage_point_delta: number | null;
}

export interface ContextSnapshot {
  id: string;
  payload: {
    scope_set: Array<{
      role: "primary" | "left" | "right";
      evidence: {
        metrics: Metric[];
        evaluation_links?: ResearchEvidence;
      };
    }>;
  };
}

export interface UploadRequest {
  id: string;
  original_filename: string;
  byte_count: number;
  media_type: "image/png" | "image/jpeg";
  width: number;
  height: number;
  artifact_url: string;
  status: "pending" | "ready" | "failed";
  created_at: string;
}

export interface ApiList<T> {
  items: T[];
  page: Page;
}

export interface ResearchEvidence {
  available: boolean;
  items: Array<{
    kind: "evaluation" | "performance";
    evidence_class: string;
    results: Record<string, unknown>;
  }>;
}
