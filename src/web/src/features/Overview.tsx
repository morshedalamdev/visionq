import { useCallback } from "react";
import { api } from "../api/client";
import { usePage } from "../api/usePage";
import { PageControls } from "../components/PageControls";
import { Badge } from "../components/AsyncState";
import { Icon } from "../components/Brand";

export function Overview() {
  const catalog = usePage(api.datasets);
  const dataset = catalog.items[0];
  const runs = usePage(
    useCallback(
      (offset: number) => api.runs(dataset?.id, undefined, undefined, offset),
      [dataset?.id],
    ),
    Boolean(dataset),
  );
  const latest = runs.items[0];
  const images = usePage(
    useCallback(
      (offset: number) => api.runImages(latest!.id, offset),
      [latest?.id],
    ),
    Boolean(latest),
  );
  const counts = new Map<string, number>();
  for (const image of images.items) {
    for (const detection of image.detections)
      counts.set(
        detection.class_name,
        (counts.get(detection.class_name) ?? 0) + 1,
      );
  }
  const classes = [...counts.entries()].sort((a, b) => b[1] - a[1]);
  const total = classes.reduce((sum, [, n]) => sum + n, 0);
  return (
    <section>
      <header className="page-header">
        <div>
          <p className="kicker">Inspection workspace</p>
          <h1>Overview</h1>
          <p>Your dataset, latest inspection results and next actions.</p>
        </div>
      </header>
      <div className="overview-grid">
        <section className="panel catalog-card">
          <div className="panel-heading">
            <h2>
              <Icon name="Layers" /> Dataset assets
            </h2>
            {dataset && <Badge value={dataset.evidence_kind} />}
          </div>
          <strong className="big-number">
            {dataset?.asset_count?.toLocaleString() ?? "—"}
          </strong>
          <p>
            {dataset
              ? `${dataset.dataset_name} · Release ${dataset.version}`
              : "No release selected"}
          </p>
          {dataset && (
            <div className="dataset-facts">
              <span>
                <b>{dataset.batch_count}</b> batches
              </span>
              <span>
                <b>{dataset.warning_quality_issue_count}</b> warnings
              </span>
              <span>
                <b>{dataset.error_quality_issue_count}</b> errors
              </span>
            </div>
          )}
          <PageControls page={catalog} label="releases" />
          <a href="#app/analytics/quality">Explore dataset quality →</a>
        </section>
        <section className="panel new-inspection">
          <Icon name="ScanLine" />
          <h2>New inspection</h2>
          <p>Upload a surface image and review the detector’s findings.</p>
          <a className="action" href="#app/inspection">
            <Icon name="Upload" />
            Upload image
          </a>
        </section>
        <section className="panel distribution">
          <h2>
            <Icon name="ChartNoAxesColumn" /> Defect distribution
          </h2>
          <p>
            Predictions on this results page of the{" "}
            {runs.offset ? "first run on the selected page" : "latest run"}.
          </p>
          {classes.length > 0 && (
            <>
              <strong className="big-number">{total}</strong>
              <small>Detected regions</small>
              {classes.map(([name, n]) => (
                <div className="bar" key={name}>
                  <span>{name.replaceAll("_", " ")}</span>
                  <strong>{n}</strong>
                  <progress value={n} max={classes[0][1]} aria-label={name} />
                </div>
              ))}
            </>
          )}
          {!classes.length && !images.loading && !images.error && (
            <p className="state-card">No recorded predictions in this scope.</p>
          )}
          <PageControls page={images} label="results" />
        </section>
        <section className="panel recent">
          <div className="panel-heading">
            <h2>
              <Icon name="History" /> Inspection runs
            </h2>
            <a href="#app/history">View history →</a>
          </div>
          <PageControls page={runs} label="inspection runs" />
          {runs.items.slice(0, 4).map((run) => (
            <a
              className="recent-row"
              key={run.id}
              href={`#app/inspection/run/${run.id}`}
            >
              <span>
                <strong>{run.architecture}</strong>
                <small>
                  {run.succeeded_items} of {run.expected_items} images processed
                </small>
              </span>
              <Badge value={run.status} />
            </a>
          ))}
          {!runs.items.length && !runs.loading && !runs.error && (
            <p>No recorded runs in this scope.</p>
          )}
        </section>
        <a className="panel assistant-shortcut" href="#app/assistant">
          <div>
            <Icon name="MessagesSquare" />
            <h2>Ask VisionQ</h2>
            <p>Explore inspection evidence with a supported question.</p>
          </div>
          <Icon name="ArrowUpRight" />
        </a>
      </div>
    </section>
  );
}
