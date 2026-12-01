import type { ResearchEvidence } from "../api/types";
import { defectCategories } from "../api/defectCategories";

function fields(value: unknown): Record<string, unknown> {
  return value && typeof value === "object" && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : {};
}
function measurement(value: unknown, unit = "") {
  if (typeof value !== "number" || !Number.isFinite(value))
    return "Unavailable";
  return unit === "%"
    ? (value * 100).toFixed(2) + "%"
    : value.toLocaleString() + unit;
}
function Evaluation({ results }: { results: Record<string, unknown> }) {
  const ap = fields(results.ap_evaluation),
    operating = fields(fields(results.operating_evaluation).result);
  const micro = fields(operating.micro),
    coverage = fields(results.coverage);
  const rows = Array.isArray(operating.per_class)
    ? operating.per_class.map(fields)
    : [];
  const precisionRows = Array.isArray(ap.per_class)
    ? ap.per_class.map(fields)
    : [];
  const categories = defectCategories
    .map((name, i) => ({
      name,
      scores: rows.find((row) => row.class_id === i),
      ap: precisionRows.find((row) => row.class_id === i),
    }))
    .filter((row) => row.scores || row.ap);
  return (
    <>
      <p>
        Measured on labeled test images. Precision is the share of predictions
        that matched a labeled defect. Recall is the share of labeled defects
        found. The F1 score balances precision and recall. Average precision
        summarizes performance across confidence thresholds.
      </p>
      <dl className="evaluation-values">
        {[
          ["Test images evaluated", measurement(coverage.evaluated_images)],
          ["Precision", measurement(micro.precision, "%")],
          ["Recall", measurement(micro.recall, "%")],
          ["F1 score", measurement(micro.f1, "%")],
          [
            "Average F1 across supported categories",
            measurement(operating.macro_f1, "%"),
          ],
          ["Mean average precision at 50% overlap", measurement(ap.map50, "%")],
          [
            "Mean average precision at 50–95% overlap",
            measurement(ap.map50_95, "%"),
          ],
        ].map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      {categories.length > 0 && (
        <div className="table-wrap">
          <table>
            <caption>Performance by defect category</caption>
            <thead>
              <tr>
                {[
                  "Category",
                  "Labeled defects",
                  "Precision",
                  "Recall",
                  "F1",
                  "Average precision at 50% overlap",
                  "Average precision at 50–95% overlap",
                ].map((x) => (
                  <th key={x}>{x}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {categories.map((row) => (
                <tr key={row.name}>
                  <th scope="row">{row.name}</th>
                  <td>{measurement(row.scores?.support)}</td>
                  {[
                    row.scores?.precision,
                    row.scores?.recall,
                    row.scores?.f1,
                    row.ap?.ap50,
                    row.ap?.ap50_95,
                  ].map((v, i) => (
                    <td key={i}>{measurement(v, "%")}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
export function ResearchMetrics({ evidence }: { evidence?: ResearchEvidence }) {
  if (!evidence?.available || !evidence.items.length)
    return <p>No model evaluation is available for this group.</p>;
  return (
    <section aria-label="Evaluation performance">
      {evidence.items.map((item) => {
        const observed = fields(item.results.measurements),
          timing = fields(fields(observed.stages).full_pipeline);
        return (
          <article key={item.sha256}>
            <h3>
              {item.kind === "evaluation"
                ? "Detection accuracy"
                : "Processing speed"}
              {item.evidence_class === "synthetic-development"
                ? " · Sample data"
                : ""}
            </h3>
            {item.kind === "evaluation" ? (
              <Evaluation results={item.results} />
            ) : (
              <>
                <p>Measured during the detector evaluation.</p>
                <dl>
                  <dt>Images processed per second</dt>
                  <dd>{measurement(observed.throughput_images_per_second)}</dd>
                  <dt>Median processing time per image</dt>
                  <dd>{measurement(timing.median_ms, " ms")}</dd>
                  <dt>95th percentile processing time per image</dt>
                  <dd>{measurement(timing.p95_ms, " ms")}</dd>
                </dl>
              </>
            )}
          </article>
        );
      })}
    </section>
  );
}
