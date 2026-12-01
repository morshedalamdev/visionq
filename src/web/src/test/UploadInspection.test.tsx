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
  const history = {
    items: [
      {
        id: "success",
        upload_id: "test",
        model_id: "released-model",
        status: "succeeded",
        attempts: 1,
        last_error: null,
        provenance: { checkpoint_sha256: "abc" },
        result: { detection_count: 0, detections: [] },
      },
      {
        id: "failed",
        upload_id: "test",
        model_id: "other-model",
        status: "failed",
        attempts: 1,
        last_error: "Execution failed",
        provenance: { checkpoint_sha256: "abc" },
        result: null,
      },
    ],
  };
  vi.spyOn(api, "inspections").mockResolvedValue(history);
  render(<UploadInspection uploadId="test" />);
  expect(await screen.findByText(/No defects detected/)).toBeVisible();
  expect(screen.queryByText(/review the marked/i)).toBeNull();
  expect(screen.queryByRole("button", { name: /detection boxes/ })).toBeNull();
  fireEvent.change(screen.getByLabelText("Inspection result"), {
    target: { value: "1" },
  });
  expect(screen.getByText("Inspection failed.")).toBeVisible();
});
