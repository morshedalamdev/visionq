import { useCallback } from "react";
import { api } from "../api/client";
import { usePage } from "../api/usePage";
import { PageControls } from "./PageControls";
import { Icon } from "./Brand";
export function DefectDistribution({ runId }: { runId?: string }) {
  const images = usePage(
    useCallback((offset: number) => api.runImages(runId!, offset), [runId]),
    Boolean(runId),
  );
  const counts = new Map<string, number>();
  for (const image of images.items) {
    for (const detection of image.detections)
      counts.set(
        detection.class_name,
        (counts.get(detection.class_name) ?? 0) + 1,
      );
  }
  const classes = [...counts.entries()].sort((a, b) => b[1] - a[1]);
  const total = classes.reduce((sum, [, n]) => sum + n, 0);
  return (
    <section className="panel distribution">
      <h2>
        <Icon name="ChartNoAxesColumn" /> Defect distribution
      </h2>
      <p>
        Potential defects in {images.items.length}{" "}
        {images.items.length === 1 ? "image" : "images"} on this page.
      </p>
      {classes.length > 0 && (
        <>
          <strong className="big-number">{total}</strong>
          <small>Detected regions</small>
          {classes.map(([name, n]) => (
            <div className="bar" key={name}>
              <span>{name.replaceAll("_", " ")}</span>
              <strong>{n}</strong>
              <progress value={n} max={classes[0][1]} aria-label={name} />
            </div>
          ))}
        </>
      )}
      {!classes.length && !images.loading && !images.error && (
        <p className="state-card">No recorded predictions in this scope.</p>
      )}
      <PageControls page={images} label="results" />
    </section>
  );
}
