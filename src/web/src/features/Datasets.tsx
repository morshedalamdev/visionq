import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { DatasetSummary } from "../api/types";
import { EmptyState, ErrorState, LoadingState } from "../components/AsyncState";

import { usePage } from "../api/usePage";
import { PageControls } from "../components/PageControls";

const rules: Record<string, string> = {
  DQ01: "Unreadable image",
  DQ02: "Image format or orientation",
  DQ03: "Missing or invalid labels",
  DQ04: "Unrecognized defect category",
  DQ05: "Invalid marked region",
  DQ06: "Image and annotation dimensions differ",
  DQ07: "Duplicate images",
  DQ08: "Image shared across dataset groups",
  DQ09: "Image changed since review",
  DQ10: "Image collection differs from its reference",
  review_quarantine: "Excluded following review",
};
export function Datasets() {
  const datasets = usePage(api.datasets);
  const [selection, setSelection] = useState("");
  const id =
    datasets.items.find((item) => item.id === selection)?.id ??
    datasets.items[0]?.id;
  const [selected, setSelected] = useState<DatasetSummary | null>(null);
  const [error, setError] = useState<unknown>();
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    let active = true;
    setSelected(null);
    setError(null);
    if (id)
      api.dataset(id).then(
        (data) => {
          if (active) setSelected(data);
        },
        (reason) => {
          if (active) setError(reason);
        },
      );
    return () => {
      active = false;
    };
  }, [id, revision]);

  return (
    <section>
      <header className="page-header">
        <div>
          <span className="eyebrow">Catalog</span>
          <h1>Dataset quality</h1>
          <p>
            Review checks on the frozen research images. Operator uploads are
            kept separately.
          </p>
        </div>
      </header>
      <PageControls page={datasets} label="datasets" />
      {id && !error && selected?.dataset.id !== id && <LoadingState />}
      {error ? (
        <ErrorState
          error={error}
          retry={() => setRevision((value) => value + 1)}
        />
      ) : null}
      {!datasets.loading && !datasets.error && !datasets.items.length ? (
        <EmptyState>No research image collections are available yet.</EmptyState>
      ) : null}
      <div className="quality-work">
        {datasets.items.length > 0 && (
          <label>
            Research image collection
            <select value={id} onChange={(e) => setSelection(e.target.value)}>
              {datasets.items.map((d) => (
                <option value={d.id} key={d.id}>
                  {d.dataset_name} · Release {d.version}
                </option>
              ))}
            </select>
          </label>
        )}
        {selected && selected.dataset.id === id ? (
          <>
            <div className="panel">
              <div className="panel-heading">
                <div>
                  <h2>
                    {selected.dataset.dataset_name} v{selected.dataset.version}
                  </h2>
                </div>
              </div>
              <div className="stats-row">
                <div>
                  <strong>{selected.dataset.asset_count}</strong>
                  <span>Research images</span>
                </div>
                <div>
                  <strong>{selected.dataset.error_quality_issue_count}</strong>
                  <span>Errors</span>
                </div>
                <div>
                  <strong>
                    {selected.dataset.warning_quality_issue_count}
                  </strong>
                  <span>Warnings</span>
                </div>
              </div>
            </div>
            <div className="quality-columns">
              <section className="panel">
                <h3>Image groups</h3>
                <p>
                  How this collection is divided for training and evaluation.
                </p>
                <div className="bar-list">
                  {Object.entries(selected.splits).map(([split, count]) => (
                    <div key={split}>
                      <span>{split}</span>
                      <strong>{count}</strong>
                      <progress
                        aria-label={split}
                        value={count}
                        max={Math.max(1, ...Object.values(selected.splits))}
                      />
                    </div>
                  ))}
                  {!Object.keys(selected.splits).length ? (
                    <p>Split membership unavailable.</p>
                  ) : null}
                </div>
              </section>
              <section className="panel">
                <h3>Quality checks</h3>
                <p>
                  Errors flag problems with a record. Warnings identify images
                  that need review. One image can have several findings.
                </p>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Rule</th>
                        <th>Severity</th>
                        <th>Findings</th>
                        <th>Affected images</th>
                      </tr>
                    </thead>
                    <tbody>
                      {selected.quality_by_rule.map((row) => (
                        <tr key={`${row.rule_id}-${row.severity}`}>
                          <td>{rules[row.rule_id] ?? "Image quality check"}</td>
                          <td>{row.severity}</td>
                          <td>{row.count}</td>
                          <td>{row.asset_count}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            </div>
          </>
        ) : null}
      </div>
    </section>
  );
}
