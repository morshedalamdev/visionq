import type { Metric } from "../api/types";
import { metricLabel, metricValue } from "./metricLabels";

export const displayMetric = (metric: Metric) =>
  metricValue(metric.value, metric.unit);
export function MetricGrid({ metrics }: { metrics: Metric[] }) {
  return (
    <div className="metric-grid">
      {metrics.map((metric) => {
        const label = metricLabel(metric.metric_name);
        if (!label) return null;
        const denominator = metricLabel(metric.denominator_name ?? "");
        return (
          <article className="metric-card" key={metric.metric_name}>
            <small>{label}</small>
            <strong>{displayMetric(metric)}</strong>
            {metric.unit === "fraction" &&
              metric.value !== null &&
              metric.value >= 0 &&
              metric.value <= 1 && (
                <progress max={1} value={metric.value} aria-label={label} />
              )}
            {denominator && metric.denominator_value != null && (
              <span>
                {denominator}: {metric.denominator_value}
              </span>
            )}
            {metric.reason === "no_successful_images" && (
              <p>No images were processed successfully.</p>
            )}
            {metric.reason === "no_batch_members" && (
              <p>This group contains no images.</p>
            )}
          </article>
        );
      })}
    </div>
  );
}
