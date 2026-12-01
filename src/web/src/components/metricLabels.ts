const labels = new Map(
  Object.entries({
    batch_image_count: "Images in group",
    processed_image_count: "Processed images",
    failed_image_count: "Failed images",
    pending_image_count: "Waiting images",
    running_image_count: "Images in progress",
    predicted_box_count: "Potential defect regions",
    images_with_prediction: "Images with potential defects",
    prediction_image_ratio: "Share of processed images with potential defects",
    boxes_per_processed_image: "Detected regions per processed image",
    processing_coverage: "Processing coverage",
    quarantined_image_count: "Excluded research images",
    quality_issue_count: "Dataset quality findings",
    finding_count: "Quality findings",
  }),
);
export const metricLabel = (name: string) => labels.get(name);
export function metricValue(value: number | null, unit: string) {
  if (value === null || !Number.isFinite(value)) return "Unavailable";
  if (unit === "fraction") return (value * 100).toFixed(1) + "%";
  if (unit === "percentage_points")
    return value.toLocaleString() + " percentage points";
  return value.toLocaleString(undefined, { maximumFractionDigits: 5 });
}
