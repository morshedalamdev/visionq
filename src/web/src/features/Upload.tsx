import { inspectUpload } from "../api/inspectUpload";
import { useEffect, useState } from "react";
import { api, type InspectionRecord } from "../api/client";
import { Icon } from "../components/Brand";
import { InspectionPresentation } from "./InspectionPresentation";
const maxBytes = 20_000_000;

export function validateImageFile(file: File): string | null {
  if (!["image/png", "image/jpeg"].includes(file.type)) {
    return "Only PNG and JPEG images are accepted.";
  }
  if (!file.size || file.size > maxBytes) {
    return "Image must be between 1 byte and 20 MB.";
  }
  return null;
}

export function Upload() {
  const [model, setModel] = useState("");
  const [unavailable, setUnavailable] = useState("");
  const [revision, refresh] = useState(0);
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState("");
  const [uploadId, setUploadId] = useState("");
  const [result, setResult] = useState<InspectionRecord | null>(null);
  const [progress, setProgress] = useState("");
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    setUnavailable("");
    api
      .inspectionCapability()
      .then((c) => {
        if (!active) return;
        if (c.available && c.uploads_available && c.default_model_id)
          setModel(c.default_model_id);
        else
          setUnavailable(
            "Image inspection is unavailable on this host. Contact your workspace operator.",
          );
      })
      .catch(() => {
        if (active) setUnavailable("Could not check inspection availability.");
      });
    return () => {
      active = false;
    };
  }, [revision]);
  useEffect(() => {
    if (!file) {
      setPreview("");
      return;
    }
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);
  function select(next: File | null) {
    if (progress) return;
    const issue = next && validateImageFile(next);
    setError(issue || "");
    setFile(issue ? null : next);
    setUploadId("");
    setResult(null);
  }
  async function inspect() {
    if (!file || progress || !model) return;
    setError("");
    try {
      let id = uploadId;
      if (!id) {
        setProgress("Uploading image…");
        id = (await api.upload(file)).id;
        setUploadId(id);
      }
      setProgress("Inspecting the surface…");
      const row = await inspectUpload(id, model);
      setResult(row);
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Inspection failed. Try again.",
      );
    } finally {
      setProgress("");
    }
  }
  return (
    <section className="inspect-work">
      <header className="page-header">
        <h1>{result ? "Inspection results" : "New inspection"}</h1>
        <p>
          {result
            ? file?.name
            : "Upload a surface image to identify potential defects."}
        </p>
      </header>
      {result ? (
        <>
          <InspectionPresentation uploadId={uploadId} row={result} />
          <button className="action" onClick={() => select(null)}>
            Inspect another image
          </button>
        </>
      ) : (
        <div className="panel intake">
          {unavailable ? (
            <div role="status">
              {unavailable}{" "}
              <button onClick={() => refresh(revision + 1)}>Check again</button>
            </div>
          ) : !model ? (
            <p role="status">Checking availability…</p>
          ) : (
            <>
              <label
                className="file-drop"
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  select(e.dataTransfer.files[0] ?? null);
                }}
              >
                <Icon name="Upload" />
                <strong>
                  {file ? "Change image" : "Drag and drop your image"}
                </strong>
                <span>PNG or JPEG · Up to 20 MB</span>
                <span className="browse-files">Browse files</span>
                <input
                  className="file-picker"
                  disabled={!!progress}
                  aria-label="Select PNG or JPEG"
                  type="file"
                  accept="image/png,image/jpeg"
                  onChange={(e) => select(e.target.files?.[0] ?? null)}
                />
              </label>
              {file && (
                <div className="file-ready">
                  <img src={preview} alt="Selected upload preview" />
                  <div>
                    <strong>{file.name}</strong>
                    <small>Ready for inspection</small>
                  </div>
                </div>
              )}
              {error && (
                <p className="state-card state-error" role="alert">
                  {error}
                </p>
              )}
              <button
                className="action"
                onClick={inspect}
                disabled={!file || !!progress}
              >
                <Icon name="ScanLine" />
                {progress || "Inspect image"}
              </button>
              {progress && (
                <span className="sr-only" role="status">
                  {progress}
                </span>
              )}
            </>
          )}
        </div>
      )}
    </section>
  );
}
