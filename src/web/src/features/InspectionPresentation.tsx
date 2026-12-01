import { useEffect, useState } from "react";
import { api, type InspectionRecord } from "../api/client";
import { ErrorState, LoadingState } from "../components/AsyncState";

import { defectCategories } from "../api/defectCategories";
const colors = [
  "#ff5555",
  "#00e5ff",
  "#ffe600",
  "#ff7aff",
  "#77ff55",
  "#ffad44",
];

type Finding = { category: string; confidence: number; box: number[] };

function InspectionPhoto({
  path,
  findings,
}: {
  path: string;
  findings: Finding[];
}) {
  const [source, setSource] = useState("");
  const [size, setSize] = useState<[number, number]>();
  const [error, setError] = useState<unknown>();
  const [attempt, retry] = useState(0);
  useEffect(() => {
    let active = true;
    let allocated = "";
    setError(null);
    setSize(undefined);
    api.artifactUrl(path).then(
      (url) => {
        if (!active) return URL.revokeObjectURL(url);
        allocated = url;
        setSource(url);
      },
      (failure) => {
        if (active) setError(failure);
      },
    );
    return () => {
      active = false;
      if (allocated) URL.revokeObjectURL(allocated);
    };
  }, [path, attempt]);

  if (error)
    return (
      <ErrorState
        error={error}
        retry={() => {
          setSource("");
          retry((value) => value + 1);
        }}
      />
    );
  if (!source) return <LoadingState label="Loading inspection image" />;
  return (
    <div style={{ position: "relative", lineHeight: 0 }}>
      <img
        src={source}
        alt="Inspection photograph"
        onError={() => setError(new Error())}
        style={{ width: "100%", display: "block" }}
        onLoad={(e) =>
          setSize([e.currentTarget.naturalWidth, e.currentTarget.naturalHeight])
        }
      />
      {size && findings.length > 0 && (
        <svg
          role="img"
          aria-label="Marked defect regions"
          viewBox={`0 0 ${size[0]} ${size[1]}`}
          style={{
            position: "absolute",
            inset: 0,
            width: "100%",
            height: "100%",
          }}
        >
          {findings.map((d, i) => (
            <g key={i}>
              <rect
                x={d.box[0]}
                y={d.box[1]}
                width={d.box[2] - d.box[0]}
                height={d.box[3] - d.box[1]}
                fill="none"
                stroke={colors[i % colors.length]}
                strokeWidth="2"
                vectorEffect="non-scaling-stroke"
              >
                <title>
                  {d.category} · {(d.confidence * 100).toFixed(1)}% confidence
                </title>
              </rect>
              <text
                x={d.box[0] + 2}
                y={Math.max(14, d.box[1] - 3)}
                fontSize={Math.max(15, size[0] / 65)}
                fontWeight="bold"
                fill="white"
                stroke="#18181b"
                strokeWidth="3"
                paintOrder="stroke"
              >
                {i + 1}
              </text>
            </g>
          ))}
        </svg>
      )}
    </div>
  );
}

export function InspectionResult({
  imagePath,
  overlayPath,
  findings,
  count,
  status,
}: {
  imagePath: string;
  overlayPath?: string | null;
  findings: Finding[];
  count: number | null;
  status: string;
}) {
  const [view, setView] = useState<"marked" | "original" | "saved">("marked");
  const complete = status === "succeeded";
  const path = view === "saved" && overlayPath ? overlayPath : imagePath;
  return (
    <div className="result-grid">
      <figure className="panel result-photo">
        <figcaption>
          {view === "saved" ? "Saved annotated image" : "Inspection image"}
        </figcaption>
        {complete && findings.length > 0 && (
          <div className="actions">
            <button
              aria-pressed={view !== "original"}
              onClick={() =>
                setView(view === "original" ? "marked" : "original")
              }
            >
              {view === "original"
                ? "Show detection boxes"
                : "Hide detection boxes"}
            </button>
            {overlayPath && view !== "saved" && (
              <button onClick={() => setView("saved")}>
                View saved annotation
              </button>
            )}
          </div>
        )}
        <InspectionPhoto
          key={path}
          path={path}
          findings={complete && view === "marked" ? findings : []}
        />
      </figure>
      <section className="panel findings">
        <p className="kicker">
          {complete ? "Inspection complete" : "Inspection " + status}
        </p>
        {complete ? (
          <>
            <h2>
              {count === 0
                ? "No defects detected in this image."
                : "Potential defects"}
            </h2>
            <strong className="big-number">{count ?? findings.length}</strong>
            <p>Detected regions</p>
            {findings.length > 0 && (
              <ol>
                {findings.map((d, i) => (
                  <li
                    key={i}
                    style={{
                      borderLeft: `4px solid ${colors[i % colors.length]}`,
                      paddingLeft: 8,
                    }}
                  >
                    <strong>{d.category}</strong>
                    <span>{(d.confidence * 100).toFixed(1)}% confidence</span>
                  </li>
                ))}
              </ol>
            )}
            <p>
              {findings.length > 0 &&
                "Review the marked areas before making a quality decision. "}
              A model prediction cannot guarantee material integrity.
            </p>
          </>
        ) : (
          <p>
            {status === "failed"
              ? "The inspection did not finish. No result is available."
              : "Results will be available when the inspection finishes."}
          </p>
        )}
      </section>
    </div>
  );
}

export function InspectionPresentation({
  uploadId,
  row,
}: {
  uploadId: string;
  row: InspectionRecord;
}) {
  if (!row.result) return null;
  return (
    <InspectionResult
      key={row.id}
      status={row.status}
      imagePath={`/app/uploads/${uploadId}/image`}
      overlayPath={`/app/inspections/${uploadId}/overlay/${row.id}`}
      count={row.result.detection_count}
      findings={row.result.detections.map((d) => ({
        category: defectCategories[d.cls] ?? "Unclassified region",
        confidence: d.conf,
        box: d.box,
      }))}
    />
  );
}
