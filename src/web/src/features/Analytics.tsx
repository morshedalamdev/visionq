import { DefectDistribution } from "../components/DefectDistribution";
import { useCallback, useState } from "react";
import { api } from "../api/client";
import type { Comparison, ContextSnapshot, InferenceRun } from "../api/types";
import { ErrorState, LoadingState } from "../components/AsyncState";
import { ResearchMetrics } from "../components/ResearchMetrics";
import { metricLabel, metricValue } from "../components/metricLabels";
import { MetricGrid } from "../components/MetricGrid";

import { usePage } from "../api/usePage";
import { PageControls } from "../components/PageControls";

const metricNames = [
  "batch_image_count",
  "processed_image_count",
  "failed_image_count",
  "pending_image_count",
  "running_image_count",
  "predicted_box_count",
  "images_with_prediction",
  "prediction_image_ratio",
  "boxes_per_processed_image",
  "processing_coverage",
  "quarantined_image_count",
  "quality_issue_count",
];

export function Analytics() {
  const datasets = usePage(api.datasets);
  const [choice, setChoice] = useState("");
  const datasetId =
    datasets.items.find((item) => item.id === choice)?.id ??
    datasets.items[0]?.id;
  return (
    <section className="analytics-work">
      <header className="page-header">
        <div>
          <span className="eyebrow">Run performance</span>
          <h1>Analytics</h1>
          <p>
            See how many images were inspected, where processing failed and how
            results compare.
          </p>
        </div>
      </header>
      <label>
        Dataset
        <select
          value={datasetId ?? ""}
          onChange={(event) => setChoice(event.target.value)}
        >
          {datasets.items.map((item) => (
            <option key={item.id} value={item.id}>
              {item.dataset_name} v{item.version}
            </option>
          ))}
        </select>
      </label>
      <PageControls page={datasets} label="datasets" />
      {!datasets.loading && !datasets.error && !datasetId && (
        <p className="state-card">
          No dataset releases are available for analysis.
        </p>
      )}
      {datasetId && <RunScopes key={datasetId} datasetId={datasetId} />}
    </section>
  );
}

function RunScopes({ datasetId }: { datasetId: string }) {
  const runs = usePage(
    useCallback(
      (offset: number) => api.runs(datasetId, undefined, undefined, offset),
      [datasetId],
    ),
  );
  const [choice, setChoice] = useState("");
  const primary = runs.items.find((run) => run.id === choice) ?? runs.items[0];
  return (
    <>
      <label>
        Inspection group
        <select
          value={primary?.id ?? ""}
          onChange={(event) => setChoice(event.target.value)}
        >
          {runs.items.map((run) => (
            <option key={run.id} value={run.id}>
              {run.expected_items}{" "}
              {run.expected_items === 1 ? "image" : "images"} ·{" "}
              {new Date(run.created_at).toLocaleString()} · {run.status}
            </option>
          ))}
        </select>
      </label>
      <PageControls page={runs} label="primary runs" />
      {!runs.loading && !runs.error && !primary && (
        <p className="state-card">No inspection runs for this dataset.</p>
      )}
      {primary && (
        <ComparisonScope
          key={primary.id}
          datasetId={datasetId}
          left={primary}
        />
      )}
    </>
  );
}

type Scope = { datasetId: string; left: InferenceRun };

function ComparisonScope(scope: Scope) {
  const { datasetId, left } = scope;
  const runs = usePage(
    useCallback(
      (offset: number) => api.runs(datasetId, undefined, undefined, offset),
      [datasetId],
    ),
  );
  const [right, setRight] = useState<InferenceRun>();
  return (
    <>
      <label>
        Compare with
        <select
          value={right?.id ?? ""}
          onChange={(event) =>
            setRight(runs.items.find((item) => item.id === event.target.value))
          }
        >
          <option value="">No comparison</option>
          {right && !runs.items.some((run) => run.id === right.id) && (
            <option value={right.id}>
              {new Date(right.created_at).toLocaleString()} · {right.status}
            </option>
          )}
          {runs.items
            .filter((run) => run.id !== left.id)
            .map((run) => (
              <option key={run.id} value={run.id}>
                {run.expected_items}{" "}
                {run.expected_items === 1 ? "image" : "images"} ·{" "}
                {new Date(run.created_at).toLocaleString()} · {run.status}
              </option>
            ))}
        </select>
      </label>
      <PageControls page={runs} label="comparison runs" />
      <Snapshot key={right?.id ?? "primary"} {...scope} right={right} />
    </>
  );
}

function Snapshot({
  datasetId,
  left,
  right,
}: Scope & { right?: InferenceRun }) {
  const [snapshot, setSnapshot] = useState<ContextSnapshot | null>(null);
  const [comparisons, setComparisons] = useState<Comparison[]>([]);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(false);

  const capture = () => {
    const scopes = right ? [left, right] : [left];
    setError(null);
    setComparisons([]);
    setSnapshot(null);
    setLoading(true);
    api
      .snapshot(datasetId, scopes, metricNames)
      .then(async (created) => {
        setSnapshot(created);
        if (right) {
          const comparison = await api.compare(created.id, metricNames);
          setComparisons(comparison.metrics);
        } else {
          setComparisons([]);
        }
      })
      .catch(setError)
      .finally(() => setLoading(false));
  };

  const outcomes = [
    ["Completed", left.succeeded_items],
    ["Failed", left.failed_items],
    ["Waiting", left.pending_items],
    ["Processing", left.running_items],
  ] as const;
  const scoped = snapshot?.payload.scope_set ?? [];

  return (
    <>
      <section className="panel processing">
        <div>
          <p className="kicker">Selected inspection group</p>
          <h2>Image processing</h2>
          <strong className="big-number">{left.expected_items}</strong>
          <small>Images in this group</small>
        </div>
        <div>
          {outcomes.map(([label, count]) => (
            <div className="bar" key={label}>
              <span>{label}</span>
              <strong>{count ?? "Unavailable"}</strong>
              {typeof count === "number" && (
                <progress
                  aria-label={label}
                  value={count}
                  max={Math.max(1, left.expected_items)}
                />
              )}
            </div>
          ))}
        </div>
      </section>
      <DefectDistribution runId={left.id} />
      <button className="action" onClick={capture} disabled={loading}>
        {right ? "Compare results" : "View analytics"}
      </button>
      {loading ? (
        <LoadingState label="Preparing inspection statistics" />
      ) : null}
      {error ? <ErrorState error={error} /> : null}
      {snapshot ? (
        <>
          {scoped.map((scope) => (
            <div className="panel" key={scope.role}>
              <div className="panel-heading">
                <h2>
                  {scope.role === "right"
                    ? "Comparison group"
                    : "Inspection summary"}
                </h2>
              </div>
              <MetricGrid metrics={scope.evidence.metrics} />
              <details>
                <summary>Model evaluation performance</summary>
                <ResearchMetrics evidence={scope.evidence.evaluation_links} />
              </details>
            </div>
          ))}
          {comparisons.length ? (
            <div className="panel">
              <h2>Inspection group comparison</h2>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Metric</th>
                      <th>First group</th>
                      <th>Second group</th>
                      <th>Difference (second − first)</th>
                      <th>Relative change</th>
                      <th>Percentage points</th>
                    </tr>
                  </thead>
                  <tbody>
                    {comparisons
                      .filter((comparison) =>
                        metricLabel(comparison.metric_name),
                      )
                      .map((comparison) => (
                        <tr key={comparison.metric_name}>
                          <td>{metricLabel(comparison.metric_name)}</td>
                          <td>
                            {metricValue(
                              comparison.left.value,
                              comparison.unit,
                            )}
                          </td>
                          <td>
                            {metricValue(
                              comparison.right.value,
                              comparison.unit,
                            )}
                          </td>
                          <td>
                            {comparison.unit === "fraction" &&
                            comparison.absolute_delta !== null
                              ? metricValue(
                                  comparison.absolute_delta * 100,
                                  "percentage_points",
                                )
                              : metricValue(
                                  comparison.absolute_delta,
                                  comparison.unit,
                                )}
                          </td>
                          <td>
                            {comparison.relative_delta === null
                              ? "Unavailable"
                              : `${(comparison.relative_delta * 100).toFixed(1)}%`}
                          </td>
                          <td>{comparison.percentage_point_delta ?? "—"}</td>
                        </tr>
                      ))}
                  </tbody>
                </table>
              </div>
            </div>
          ) : null}
        </>
      ) : null}
    </>
  );
}
