import { useCallback, useState } from "react";
import { api } from "../api/client";
import { usePage } from "../api/usePage";
import { PageControls } from "../components/PageControls";

import { Badge, EmptyState } from "../components/AsyncState";

export function History({ onInspect }: { onInspect: (runId: string) => void }) {
  const [datasetId, setDatasetId] = useState("");
  const [batchId, setBatchId] = useState("");
  const [status, setStatus] = useState("");
  const [modelId, setModelId] = useState("");
  const [createdAfter, setCreatedAfter] = useState("");
  const [createdBefore, setCreatedBefore] = useState("");
  const [search, setSearch] = useState("");
  const [order, setOrder] = useState("newest");
  const datasets = usePage(api.datasets);
  const batches = usePage(
    useCallback(
      (offset: number) => api.batches(datasetId || undefined, offset),
      [datasetId],
    ),
  );
  const runs = usePage(
    useCallback(
      (offset: number) =>
        api.runs(
          datasetId || undefined,
          batchId || undefined,
          { status, modelId, createdAfter, createdBefore },
          offset,
        ),
      [datasetId, batchId, status, modelId, createdAfter, createdBefore],
    ),
  );

  const visible = runs.items
    .filter((run) =>
      [run.id, run.architecture, run.status, run.evidence_kind].some((value) =>
        value?.toLowerCase().includes(search.trim().toLowerCase()),
      ),
    )
    .sort((a, b) =>
      order === "newest"
        ? b.created_at?.localeCompare(a.created_at)
        : a.created_at?.localeCompare(b.created_at),
    );

  return (
    <section>
      <header className="page-header">
        <div>
          <span className="eyebrow">Persistent records</span>
          <h1>Run history</h1>
        </div>
      </header>
      <div className="filters panel">
        <PageControls page={batches} label="batches" />
        <PageControls page={datasets} label="datasets" />
        <label>
          Dataset
          <select
            value={datasetId}
            onChange={(event) => {
              setDatasetId(event.target.value);
              setBatchId("");
            }}
          >
            <option value="">All datasets</option>
            {datasetId &&
              !datasets.items.some((item) => item.id === datasetId) && (
                <option value={datasetId}>{datasetId}</option>
              )}
            {datasets.items.map((d) => (
              <option key={d.id} value={d.id}>
                {d.dataset_name} v{d.version}
              </option>
            ))}
          </select>
        </label>
        <label>
          Batch
          <select
            value={batchId}
            onChange={(event) => setBatchId(event.target.value)}
          >
            <option value="">All batches</option>
            {batchId && !batches.items.some((item) => item.id === batchId) && (
              <option value={batchId}>{batchId}</option>
            )}
            {batches.items.map((b) => (
              <option key={b.id} value={b.id}>
                {b.split ?? b.kind} · {b.member_count}
              </option>
            ))}
          </select>
        </label>
        <label>
          Status
          <select
            value={status}
            onChange={(event) => setStatus(event.target.value)}
          >
            <option value="">All states</option>
            {["pending", "running", "succeeded", "partial", "failed"].map(
              (value) => (
                <option key={value}>{value}</option>
              ),
            )}
          </select>
        </label>
        <label>
          Model
          <select
            value={modelId}
            onChange={(event) => setModelId(event.target.value)}
          >
            <option value="">All models</option>
            {modelId && !runs.items.some((run) => run.model_id === modelId) && (
              <option value={modelId}>{modelId}</option>
            )}
            {Array.from(
              new Map(runs.items.map((run) => [run.model_id, run])).values(),
            ).map((run) => (
              <option key={run.model_id} value={run.model_id}>
                {run.model_id.slice(0, 8)} · {run.architecture}
              </option>
            ))}
          </select>
        </label>
        <label>
          Created after
          <input
            type="date"
            value={createdAfter}
            onChange={(event) => setCreatedAfter(event.target.value)}
          />
        </label>
        <label>
          Created before
          <input
            type="date"
            value={createdBefore}
            onChange={(event) => setCreatedBefore(event.target.value)}
          />
        </label>
      </div>
      <PageControls page={runs} label="runs" />
      {!runs.loading && !runs.error && !runs.items.length && (
        <EmptyState>No runs match these filters.</EmptyState>
      )}
      <div className="panel history-table">
        <div className="table-tools">
          <label>
            Search this page
            <input
              type="search"
              value={search}
              placeholder="Run, model or status"
              onChange={(e) => setSearch(e.target.value)}
            />
          </label>
          <label>
            Sort this page
            <select value={order} onChange={(e) => setOrder(e.target.value)}>
              <option value="newest">Newest first</option>
              <option value="oldest">Oldest first</option>
            </select>
          </label>
        </div>
        <div className="table-wrap">
          <table>
            <caption className="sr-only">Inspection runs</caption>
            <thead>
              <tr>
                <th>Run</th>
                <th>Model</th>
                <th>Status</th>
                <th>Processed</th>
                <th>Created</th>
                <th>Details</th>
              </tr>
            </thead>
            <tbody>
              {visible.map((run) => (
                <tr key={run.id}>
                  <td>
                    <h2>{run.id.slice(0, 8)}</h2>
                    <Badge value={run.evidence_kind} />
                  </td>
                  <td>
                    {run.architecture}
                    <details>
                      <summary>Identity</summary>
                      <code>{run.id}</code>
                      <p>Model checksum</p>
                      <code>{run.model_sha256}</code>
                    </details>
                  </td>
                  <td>
                    <Badge value={run.status} />
                  </td>
                  <td>
                    {run.succeeded_items} / {run.expected_items}
                    <small>
                      {run.pending_items} pending · {run.failed_items} failed
                    </small>
                  </td>
                  <td>
                    {run.created_at
                      ? new Date(run.created_at).toLocaleDateString()
                      : "—"}
                  </td>
                  <td>
                    <button onClick={() => onInspect(run.id)}>
                      Reopen inspection
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {runs.items.length > 0 && !visible.length && (
          <p>No records match this search.</p>
        )}
      </div>
    </section>
  );
}
