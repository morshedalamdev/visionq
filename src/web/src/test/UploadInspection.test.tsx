import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { UploadInspection } from "../features/UploadInspection";
afterEach(() => vi.restoreAllMocks());
it("disables execution on an unavailable host", async () => {
  vi.spyOn(api, "inspectionCapability").mockResolvedValue({
    available: false,
    reason: "Local detector execution is unavailable on this host.",
  });
  vi.spyOn(api, "inspections").mockResolvedValue({ items: [] });
  render(<UploadInspection uploadId="test" />);
  expect(await screen.findByText(/no recorded inspection/)).toBeVisible();
  expect(screen.queryByRole("button")).toBeNull();
});
it("renders successful empty results independently from failed records", async () => {
  vi.spyOn(api, "inspectionCapability").mockResolvedValue({
    available: true,
    reason: null,
    default_model_id: "released-model",
  });
  vi.spyOn(api, "artifactUrl").mockResolvedValue("blob:test");
  vi.spyOn(api, "inspections").mockResolvedValue({
    items: [
      {
        id: "success",
        status: "succeeded",
        attempts: 1,
        last_error: null,
        provenance: { checkpoint_sha256: "abc" },
        result: { detection_count: 0, detections: [] },
      },
      {
        id: "failed",
        status: "failed",
        attempts: 1,
        last_error: "Execution failed",
        provenance: { checkpoint_sha256: "abc" },
        result: null,
      },
    ],
  });
  render(<UploadInspection uploadId="test" />);
  expect(await screen.findByText(/No defects detected/)).toBeVisible();
  fireEvent.click(screen.getByText("Technical details"));
  fireEvent.click(screen.getByText("View archived overlay"));
  expect(
    await screen.findByAltText("Persisted inspection overlay"),
  ).toBeVisible();
  fireEvent.change(screen.getByLabelText("Inspection result"), {
    target: { value: "1" },
  });
  expect(screen.getByText(/Execution failed/)).toBeVisible();
});
