import { useEffect, useState } from "react";
import { api, type InspectionRecord } from "../api/client";
import { inspectUpload } from "../api/inspectUpload";
import { ErrorState } from "../components/AsyncState";
import { InspectionPresentation } from "./InspectionPresentation";
export function UploadInspection({ uploadId }: { uploadId: string }) {
  const [rows, setRows] = useState<InspectionRecord[] | null>(null),
    [index, select] = useState(0),
    [revision, reload] = useState(0);
  const [busy, setBusy] = useState(false);
  const [model, setModel] = useState("");
  useEffect(() => {
    let active = true;
    api
      .inspectionCapability()
      .then((c) => {
        if (active && c.available) setModel(c.default_model_id ?? "");
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);
  const [error, setError] = useState<unknown>();
  useEffect(() => {
    let active = true;
    setError(null);
    api
      .inspections(uploadId)
      .then((r) => {
        if (active) setRows(r.items);
      })
      .catch((e) => {
        if (active) setError(e);
      });
    return () => {
      active = false;
    };
  }, [uploadId, revision]);
  if (error)
    return <ErrorState error={error} retry={() => reload(revision + 1)} />;
  if (!rows) return <p role="status">Loading inspection…</p>;
  const row = rows[index];
  async function retry() {
    setBusy(true);
    try {
      await inspectUpload(uploadId, model);
      select(0);
      reload((v) => v + 1);
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  }
  const action = model && (
    <button className="action" disabled={busy} onClick={retry}>
      {busy ? "Inspecting…" : "Inspect image"}
    </button>
  );
  if (!row)
    return (
      <>
        <p>This image has no recorded inspection.</p>
        {action}
      </>
    );
  return (
    <>
      {rows.length > 1 && (
        <label>
          Inspection result
          <select
            value={index}
            onChange={(e) => select(Number(e.target.value))}
          >
            {rows.map((r, i) => (
              <option key={r.id} value={i}>
                {i === 0 ? "Latest inspection" : "Earlier inspection"} ·{" "}
                {r.status}
              </option>
            ))}
          </select>
        </label>
      )}
      {row.status === "succeeded" && row.result ? (
        <InspectionPresentation row={row} uploadId={uploadId} />
      ) : (
        <>
          <p role="status">
            Inspection {row.status}. {row.last_error}
          </p>
          {row.status === "failed" && action}
        </>
      )}
    </>
  );
}
