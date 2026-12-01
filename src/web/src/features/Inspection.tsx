import { useCallback, useState } from "react";
import { api } from "../api/client";
import { usePage } from "../api/usePage";
import { PageControls } from "../components/PageControls";
import { InspectionResult } from "./InspectionPresentation";

export function Inspection({ initialRunId = "" }: { initialRunId?: string }) {
  const [assetId, setAssetId] = useState("");
  const images = usePage(
    useCallback(
      (offset: number) => api.runImages(initialRunId, offset),
      [initialRunId],
    ),
    Boolean(initialRunId),
  );
  const selected =
    images.items.find((image) => image.asset_id === assetId) ?? images.items[0];
  return (
    <section>
      <a href="#app/history/runs">← Inspection groups</a>
      <header className="page-header">
        <div>
          <h1>Image inspection</h1>
          <p>Review the saved results for each image in this group.</p>
        </div>
      </header>
      <PageControls page={images} label="images" />
      {selected ? (
        <>
          <label>
            Image in this group
            <select
              value={selected.asset_id}
              onChange={(e) => setAssetId(e.target.value)}
            >
              {images.items.map((image, i) => (
                <option key={image.asset_id} value={image.asset_id}>
                  Image {images.offset + i + 1} · {image.status}
                </option>
              ))}
            </select>
          </label>
          <InspectionResult
            key={selected.asset_id}
            imagePath={selected.image_url}
            overlayPath={selected.overlay_url}
            status={selected.status}
            count={selected.detection_count}
            findings={selected.detections.map((d) => ({
              category: d.class_name.replaceAll("_", " "),
              confidence: d.confidence,
              box: [d.box_xmin, d.box_ymin, d.box_xmax, d.box_ymax],
            }))}
          />
        </>
      ) : (
        !images.loading &&
        !images.error && (
          <p>
            {initialRunId
              ? "This group contains no images."
              : "Choose a group from inspection history to view its images."}
          </p>
        )
      )}
    </section>
  );
}
