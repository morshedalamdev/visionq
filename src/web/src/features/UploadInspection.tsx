import { useEffect, useState } from "react";
import { api, type InspectionRecord } from "../api/client";
import { InspectionPresentation } from "./InspectionPresentation";
import { ErrorState } from "../components/AsyncState";

export function UploadInspection({ uploadId }: { uploadId: string }) {
  const [available, setAvailable] = useState(false);
  const [reason, setReason] = useState("Checking detector availability…");
  const [model, setModel] = useState("");
  const [rows, setRows] = useState<InspectionRecord[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [expanded, setExpanded] = useState(false);
  const [overlay, setOverlay] = useState("");
  useEffect(() => {
    let active = true;
    api
      .inspectionCapability()
      .then((value) => {
        if (active) {
          setAvailable(value.available);
          setModel(value.default_model_id ?? "");
          setReason(value.reason ?? "Detector available");
        }
      })
      .catch(setError);
    api
      .inspections(uploadId)
      .then((value) => {
        if (active) setRows(value.items);
      })
      .catch(setError);
    return () => {
      active = false;
    };
  }, [uploadId]);
  useEffect(() => {
    const row = rows[0]?.status === "succeeded" ? rows[0] : undefined;
    setOverlay("");
    if (!row) return;
    let active = true;
    let url = "";
    api
      .artifactUrl(`/app/inspections/${uploadId}/overlay/${row.id}`)
      .then((value) => {
        url = value;
        if (active) setOverlay(value);
        else URL.revokeObjectURL(value);
      })
      .catch(setError);
    return () => {
      active = false;
      if (url) URL.revokeObjectURL(url);
    };
  }, [rows, uploadId]);
  async function execute() {
    setBusy(true);
    setError(null);
    try {
      await api.inspect(uploadId, model);
    } catch (failure) {
      setError(failure);
    } finally {
      try {
        setRows((await api.inspections(uploadId)).items);
      } catch (failure) {
        setError(failure);
      }
      setBusy(false);
    }
  }
  return (
    <div>
      <p>
        {reason}. Operational inspection is separate from research evaluation.
      </p>
      {error ? <ErrorState error={error} /> : null}
      {available && (
        <>
          <details open={!model}>
            <summary>Detector settings</summary>
            <label>
              Registered YOLO11n model ID
              <input
                value={model}
                onChange={(event) => setModel(event.target.value)}
              />
            </label>
          </details>
          <button
            className="action"
            disabled={busy || !model}
            onClick={execute}
          >
            {busy ? "Running inspection…" : "Inspect image / retry"}
          </button>
        </>
      )}
      {rows.length > 1 && (
        <button onClick={() => setExpanded(!expanded)}>
          {expanded
            ? "Show latest inspection"
            : `Show all ${rows.length} inspections`}
        </button>
      )}
      {(expanded ? rows : rows.slice(0, 1)).map((row) => (
        <div key={row.id}>
          <p>
            <strong>{row.status}</strong> · Attempts {row.attempts}
          </p>
          <details>
            <summary>Inspection identity</summary>
            <p>{row.id}</p>
            <code>Checkpoint: {row.provenance.checkpoint_sha256}</code>
          </details>
          {row.last_error && <p role="alert">{row.last_error}</p>}
          {row.result && (
            <>
              <p>
                {row.result.detection_count === 0
                  ? "Completed successfully: no detections above the configured threshold. This does not certify the image as defect-free."
                  : `${row.result.detection_count} detections`}
              </p>
              {row.result.detections.map((d, i) => (
                <p key={i}>
                  {[
                    "crazing",
                    "inclusion",
                    "patches",
                    "pitted surface",
                    "rolled-in scale",
                    "scratches",
                  ][d.cls] ?? `Class ${d.cls}`}{" "}
                  · confidence {d.conf.toFixed(3)} · box{" "}
                  {d.box.map((value) => value.toFixed(1)).join(", ")}
                </p>
              ))}
            </>
          )}
        </div>
      ))}
      {rows[0]?.result && (
        <InspectionPresentation uploadId={uploadId} row={rows[0]} />
      )}
      {overlay && (
        <details>
          <summary>Original persisted overlay (labels may overlap)</summary>
          <img
            className="upload-preview"
            src={overlay}
            alt="Persisted inspection overlay"
          />
        </details>
      )}
    </div>
  );
}
