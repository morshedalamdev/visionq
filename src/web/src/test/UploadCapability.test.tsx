import { render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { Upload } from "../features/Upload";
afterEach(() => vi.restoreAllMocks());
for (const state of ["disabled", "failed", "missing default"] as const) {
  it(`does not expose upload controls when capability is ${state}`, async () => {
    const capability = vi.spyOn(api, "inspectionCapability");
    if (state === "failed") capability.mockRejectedValue(new Error("offline"));
    else if (state === "missing default")
      capability.mockResolvedValue({
        available: true,
        uploads_available: true,
        reason: null,
      });
    else
      capability.mockResolvedValue({
        available: false,
        uploads_available: false,
        reason: null,
      });
    const page = {
      items: [],
      page: { limit: 100, offset: 0, has_more: false },
    };
    vi.spyOn(api, "datasets").mockResolvedValue(page);
    vi.spyOn(api, "uploads").mockResolvedValue(page);
    const upload = vi.spyOn(api, "upload");
    render(<Upload />);
    expect(
      await screen.findByRole("button", { name: "Check again" }),
    ).toBeVisible();
    expect(screen.queryByLabelText("Select PNG or JPEG")).toBeNull();
    expect(screen.queryByLabelText("Requested dataset")).toBeNull();
    expect(screen.queryByRole("button", { name: "Inspect image" })).toBeNull();
    expect(upload).not.toHaveBeenCalled();
  });
}
