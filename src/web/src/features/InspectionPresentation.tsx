import { useEffect, useState } from "react";
import { api, type InspectionRecord } from "../api/client";
import { ErrorState } from "../components/AsyncState";

const names = [
  "crazing",
  "inclusion",
  "patches",
  "pitted surface",
  "rolled-in scale",
  "scratches",
];
const colors = [
  "#ff5555",
  "#00e5ff",
  "#ffe600",
  "#ff7aff",
  "#77ff55",
  "#ffad44",
];

export function InspectionPresentation({
  uploadId,
  row,
}: {
  uploadId: string;
  row: InspectionRecord;
}) {
  const [showBoxes, setShowBoxes] = useState(true);
  const [saved, setSaved] = useState(false);
  const [source, setSource] = useState("");
  const [size, setSize] = useState<[number, number]>([1, 1]);
  const [error, setError] = useState<unknown>(null);
  useEffect(() => {
    let active = true;
    let url = "";
    setSource("");
    setError(null);
    api
      .artifactUrl(
        saved
          ? `/app/inspections/${uploadId}/overlay/${row.id}`
          : `/app/uploads/${uploadId}/image`,
      )
      .then((value) => {
        url = value;
        if (active) setSource(value);
        else URL.revokeObjectURL(value);
      })
      .catch((failure) => {
        if (active) setError(failure);
      });
    return () => {
      active = false;
      if (url) URL.revokeObjectURL(url);
    };
  }, [uploadId, saved, row.id]);
  if (!row.result) return null;
  return (
    <div className="result-grid">
      <figure className="panel result-photo">
        <figcaption>Inspection image</figcaption>
        <button
          disabled={saved}
          aria-pressed={showBoxes}
          onClick={() => setShowBoxes(!showBoxes)}
        >
          {showBoxes ? "Hide detection boxes" : "Show detection boxes"}
        </button>
        {error ? <ErrorState error={error} /> : null}
        {source && (
          <div style={{ position: "relative", width: "100%", lineHeight: 0 }}>
            <img
              src={source}
              alt={
                saved
                  ? "Persisted inspection overlay"
                  : "Original inspection image"
              }
              style={{ width: "100%", display: "block" }}
              onLoad={(event) =>
                setSize([
                  event.currentTarget.naturalWidth,
                  event.currentTarget.naturalHeight,
                ])
              }
            />
            {showBoxes && !saved && (
              <svg
                role="img"
                aria-label="Detection boxes in original image coordinates"
                viewBox={`0 0 ${size[0]} ${size[1]}`}
                style={{
                  position: "absolute",
                  inset: 0,
                  width: "100%",
                  height: "100%",
                }}
              >
                {row.result.detections.map((d, i) => (
                  <rect
                    key={i}
                    x={d.box[0]}
                    y={d.box[1]}
                    width={d.box[2] - d.box[0]}
                    height={d.box[3] - d.box[1]}
                    fill="none"
                    stroke={colors[i % colors.length]}
                    strokeWidth="2"
                    vectorEffect="non-scaling-stroke"
                  >
                    <title>{`${i + 1}: ${names[d.cls]} ${d.conf.toFixed(3)}`}</title>
                  </rect>
                ))}
              </svg>
            )}
          </div>
        )}
      </figure>
      <section className="panel findings">
        <p className="kicker">Inspection complete</p>
        <h2>
          {row.result.detection_count
            ? "Potential defects"
            : "No defects detected in this image."}
        </h2>
        <strong className="big-number">{row.result.detection_count}</strong>
        <p>Detected regions</p>
        <ol>
          {row.result.detections.map((d, i) => (
            <li
              key={i}
              style={{
                borderLeft: `4px solid ${colors[i % colors.length]}`,
                paddingLeft: 8,
              }}
            >
              <strong>{names[d.cls] ?? "Unknown category"}</strong>
              <span>{(d.conf * 100).toFixed(1)}% confidence</span>
            </li>
          ))}
        </ol>
        <p>
          Review the marked areas before making a quality decision. A model
          prediction cannot guarantee material integrity.
        </p>
        <details>
          <summary>Technical details</summary>
          <button onClick={() => setSaved(!saved)}>
            {saved ? "Return to image" : "View archived overlay"}
          </button>
          <pre>{JSON.stringify(row, null, 2)}</pre>
        </details>
      </section>
    </div>
  );
}
