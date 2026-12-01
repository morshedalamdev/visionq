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
  const [source, setSource] = useState("");
  const [size, setSize] = useState<[number, number]>([1, 1]);
  const [error, setError] = useState<unknown>(null);
  useEffect(() => {
    let active = true;
    let url = "";
    setSource("");
    setError(null);
    api
      .artifactUrl(`/app/uploads/${uploadId}/image`)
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
  }, [uploadId]);
  if (!row.result) return null;
  return (
    <figure>
      <figcaption>Inspection image</figcaption>
      <button aria-pressed={showBoxes} onClick={() => setShowBoxes(!showBoxes)}>
        {showBoxes ? "Hide detection boxes" : "Show detection boxes"}
      </button>
      {error ? <ErrorState error={error} /> : null}
      {source && (
        <div style={{ position: "relative", width: "100%", lineHeight: 0 }}>
          <img
            src={source}
            alt="Original inspection image"
            style={{ width: "100%", display: "block" }}
            onLoad={(event) =>
              setSize([
                event.currentTarget.naturalWidth,
                event.currentTarget.naturalHeight,
              ])
            }
          />
          {showBoxes && (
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
      <ol>
        {row.result.detections.map((d, i) => (
          <li
            key={i}
            style={{
              borderLeft: `4px solid ${colors[i % colors.length]}`,
              paddingLeft: 8,
            }}
          >
            {names[d.cls]} · confidence {d.conf.toFixed(3)} · box{" "}
            {d.box.map((v) => v.toFixed(1)).join(", ")}
          </li>
        ))}
      </ol>
      <p>
        Labels are listed outside the image to avoid overlap. Saved predictions
        and overlays are unchanged.
      </p>
    </figure>
  );
}
