import { useCallback, useState } from "react";
import { api } from "../api/client";
import type { Comparison, ContextSnapshot, InferenceRun } from "../api/types";
import { Badge, ErrorState, LoadingState } from "../components/AsyncState";
import { ResearchMetrics } from "../components/ResearchMetrics";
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
    <section>
      <header className="page-header">
        <div>
          <span className="eyebrow">Run performance</span>
          <h1>Analytics</h1>
          <p>
            Choose a dataset and run to capture a repeatable snapshot. Add a
            second run to compare results.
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
        Primary / left run
        <select
          value={primary?.id ?? ""}
          onChange={(event) => setChoice(event.target.value)}
        >
          {runs.items.map((run) => (
            <option key={run.id} value={run.id}>
              {run.id.slice(0, 8)} · {run.architecture} · {run.status}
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
        Optional right run
        <select
          value={right?.id ?? ""}
          onChange={(event) =>
            setRight(runs.items.find((item) => item.id === event.target.value))
          }
        >
          <option value="">No comparison</option>
          {right && !runs.items.some((run) => run.id === right.id) && (
            <option value={right.id}>{right.id}</option>
          )}
          {runs.items
            .filter((run) => run.id !== left.id)
            .map((run) => (
              <option key={run.id} value={run.id}>
                {run.id.slice(0, 8)} · {run.architecture} · {run.status}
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

  const scoped = snapshot?.payload.scope_set ?? [];

  return (
    <>
      <button className="action" onClick={capture} disabled={loading}>
        Capture snapshot
      </button>
      {loading ? (
        <LoadingState label="Capturing repeatable-read evidence" />
      ) : null}
      {error ? <ErrorState error={error} /> : null}
      {snapshot ? (
        <>
          <details className="snapshot-identity">
            <summary>Snapshot identity</summary>
            <div className="evidence-banner">
              <Badge value="immutable snapshot" />
              <code>{snapshot.id}</code>
              <span>SHA-256 {snapshot.payload_sha256}</span>
            </div>
          </details>
          {scoped.map((scope) => (
            <div className="panel" key={scope.role}>
              <div className="panel-heading">
                <h2>{scope.role}</h2>
                <Badge
                  value={String(scope.evidence.coverage.evidence_status)}
                />
              </div>
              <MetricGrid metrics={scope.evidence.metrics} />
              <ResearchMetrics evidence={scope.evidence.evaluation_links} />
            </div>
          ))}
          {comparisons.length ? (
            <div className="panel">
              <h2>Paired-run comparison</h2>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Metric</th>
                      <th>Left</th>
                      <th>Right</th>
                      <th>Change (right − left)</th>
                      <th>Relative change</th>
                      <th>Percentage points</th>
                    </tr>
                  </thead>
                  <tbody>
                    {comparisons.map((comparison) => (
                      <tr key={comparison.metric_name}>
                        <td>
                          {comparison.metric_name.replaceAll("_", " ")} (
                          {comparison.unit})
                        </td>
                        <td>{comparison.left.value ?? "Unavailable"}</td>
                        <td>{comparison.right.value ?? "Unavailable"}</td>
                        <td>{comparison.absolute_delta ?? "Unavailable"}</td>
                        <td>
                          {comparison.relative_delta === null
                            ? comparison.relative_delta_reason?.replaceAll(
                                "_",
                                " ",
                              )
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
