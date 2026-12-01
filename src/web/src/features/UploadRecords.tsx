import { useState } from "react";
import { api } from "../api/client";
import type { UploadRequest } from "../api/types";
import { usePage } from "../api/usePage";
import { PageControls } from "../components/PageControls";
import { Badge } from "../components/AsyncState";
import { UploadInspection } from "./UploadInspection";

export function UploadHistory() {
  const uploads = usePage(api.uploads);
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
  preferredId,
}: {
  uploads: ReturnType<typeof usePage<UploadRequest>>;
  preferredId?: string;
}) {
  const [choice, setChoice] = useState("");
  const [query, setQuery] = useState("");
  const visible = uploads.items.filter((item) =>
    item.original_filename.toLowerCase().includes(query.toLowerCase().trim()),
  );
  const selected =
    visible.find((item) => item.id === (choice || preferredId)) ?? visible[0];
  return (
    <div className="panel">
      <h2>Image records</h2>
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
                  <th>Status</th>
                  <th>Uploaded</th>
                </tr>
              </thead>
              <tbody>
                {visible.map((item) => (
                  <tr
                    key={item.id}
                    className={selected?.id === item.id ? "selected-row" : ""}
                  >
                    <td>
                      <button
                        aria-pressed={selected?.id === item.id}
                        onClick={() => setChoice(item.id)}
                      >
                        {item.original_filename}
                      </button>
                    </td>
                    <td>
                      <Badge value={item.status} />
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
      {selected && (
        <article className="upload-detail">
          <h3>Image details</h3>
          <p>
            {selected.width} × {selected.height} pixels ·{" "}
            {(selected.byte_count / 1024).toFixed(1)} KiB
          </p>
          <details>
            <summary>File identity and intake status</summary>
            <code>{selected.content_sha256}</code>{" "}
            <Badge value={selected.inference_state} />
          </details>
          <UploadInspection key={selected.id} uploadId={selected.id} />
        </article>
      )}
    </div>
  );
}
