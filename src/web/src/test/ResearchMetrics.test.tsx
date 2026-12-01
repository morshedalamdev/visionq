import { render, screen, cleanup } from "@testing-library/react";
import { afterEach, expect, it } from "vitest";
import { ResearchMetrics } from "../components/ResearchMetrics";

afterEach(cleanup);
it("keeps historical missing evidence unavailable", () => {
  render(<ResearchMetrics />);
  expect(screen.getByText(/No model evaluation/)).toBeVisible();
});
it("renders labeled evaluation measurements and omits internal metadata", () => {
  render(
    <ResearchMetrics
      evidence={{
        available: true,
        scope: "model-level only",
        items: [
          {
            sha256: "fixture-manifest",
            kind: "evaluation",
            evidence_class: "synthetic-development",
            evaluation_sha256: null,
            selection: { threshold: 0.42 },
            limitations: ["fixture only"],
            results: {
              operating_evaluation: {
                result: {
                  micro: { precision: 0.123 },
                  per_class: [{ class_id: 2, support: 17 }],
                },
              },
              environment: { device: "cpu-test" },
            },
          },
        ],
      }}
    />,
  );
  for (const value of [
    "12.30%",
    "17",
    "patches",
    "Detection accuracy · Sample data",
  ])
    expect(screen.getByText(value)).toBeVisible();
  for (const value of ["cpu-test", "fixture-manifest", "fixture only"])
    expect(screen.queryByText(value)).toBeNull();
});
