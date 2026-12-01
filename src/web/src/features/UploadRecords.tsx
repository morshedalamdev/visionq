import { useEffect, useState } from "react";
import { api, type InspectionRecord } from "../api/client";
import type { UploadRequest } from "../api/types";
import { usePage } from "../api/usePage";
import { PageControls } from "../components/PageControls";
import { Badge } from "../components/AsyncState";
import { UploadInspection } from "./UploadInspection";

// Fetch details only for the visible ten-image page.
const loadImages = (offset: number) => api.uploads(offset, 10);
function ImageOutcome({ id }: { id: string }) {
  const [row, setRow] = useState<InspectionRecord | null>();
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let active = true;
    api
      .inspections(id)
      .then((r) => {
        if (active) setRow(r.items[0] ?? null);
      })
      .catch(() => {
        if (active) setFailed(true);
      });
    return () => {
      active = false;
    };
  }, [id]);
  if (failed) return <span>Result unavailable</span>;
  if (row === undefined) return <span>Loading…</span>;
  if (!row) return <span>Awaiting inspection</span>;
  return (
    <>
      <Badge value={row.status} />
      {row.result && (
        <small>{row.result.detection_count} potential defects</small>
      )}
    </>
  );
}
export function UploadHistory() {
  const uploads = usePage(loadImages);
  return (
    <section>
      <header className="page-header">
        <h1>Uploaded images</h1>
        <p>
          Reopen an operational image to see its inspection attempts and
          results.
        </p>
      </header>
      <UploadRecords uploads={uploads} />
    </section>
  );
}

export function UploadRecords({
  uploads,
}: {
  uploads: ReturnType<typeof usePage<UploadRequest>>;
}) {
  const [choice, setChoice] = useState("");
  const [query, setQuery] = useState("");
  const visible = uploads.items.filter((item) =>
    item.original_filename.toLowerCase().includes(query.toLowerCase().trim()),
  );
  const selected = uploads.items.find((item) => item.id === choice);
  if (selected)
    return (
      <div>
        <button onClick={() => setChoice("")}>← Back to images</button>
        <h2>{selected.original_filename}</h2>
        <UploadInspection key={selected.id} uploadId={selected.id} />
      </div>
    );
  return (
    <div className="panel">
      <h2>Image library</h2>
      <PageControls page={uploads} label="uploads" />
      {!uploads.loading && !uploads.error && !uploads.items.length && (
        <p>No upload requests yet.</p>
      )}
      {uploads.items.length > 0 && (
        <>
          <label>
            Find an image on this page
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Filename"
            />
          </label>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Image</th>
                  <th>Inspection result</th>
                  <th>Uploaded</th>
                </tr>
              </thead>
              <tbody>
                {visible.map((item) => (
                  <tr key={item.id}>
                    <td>
                      <button onClick={() => setChoice(item.id)}>
                        {item.original_filename}
                      </button>
                      <small>
                        {item.width} × {item.height} pixels
                      </small>
                    </td>
                    <td>
                      <ImageOutcome id={item.id} />
                    </td>
                    <td>{new Date(item.created_at).toLocaleDateString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!visible.length && <p>No matching images on this page.</p>}
        </>
      )}
    </div>
  );
}
