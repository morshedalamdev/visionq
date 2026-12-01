import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { beforeEach, afterEach, expect, it, vi } from "vitest";
import { History } from "../features/History";
import { Upload } from "../features/Upload";
import { Inspection } from "../features/Inspection";
import { Analytics } from "../features/Analytics";

beforeEach(() =>
  sessionStorage.setItem("visionq-operator-token", "development-test-only"),
);

const json = (body: unknown, status = 200) => Response.json(body, { status });
const page = (items: unknown[], offset = 0, has_more = false) =>
  json({ items, page: { limit: 100, offset, has_more } });

function serve(
  handler: (url: URL, init: RequestInit) => Response | Promise<Response>,
) {
  vi.stubGlobal(
    "fetch",
    vi.fn((input: string, init: RequestInit) =>
      handler(new URL(input, "http://localhost"), init),
    ),
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const dataset = { id: "dataset-1", dataset_name: "Fixture", version: 1 };
const run = {
  id: "first-run",
  batch_id: "one",
  model_id: "model-1",
  architecture: "YOLO11n",
  status: "succeeded",
  evidence_kind: "synthetic",
  succeeded_items: 1,
  expected_items: 1,
};

it("resets history pagination on filter change and ignores the late old page", async () => {
  let finishOld!: (response: Response) => void;
  const inspect = vi.fn();
  serve((url) => {
    if (!url.pathname.endsWith("/runs")) return page([]);
    if (url.searchParams.get("offset") === "100")
      return new Promise((resolve) => {
        finishOld = resolve;
      });
    if (url.searchParams.get("status") === "partial")
      return page([{ ...run, id: "partial-run", status: "partial" }]);
    return page([run], 0, true);
  });
  render(<History onInspect={inspect} />);
  fireEvent.click(await screen.findByRole("button", { name: "Next runs" }));
  await waitFor(() => expect(finishOld).toBeDefined());
  fireEvent.click(screen.getByText("Filter inspection groups"));
  fireEvent.change(screen.getByLabelText("Status"), {
    target: { value: "partial" },
  });
  expect(
    await screen.findByRole("heading", { name: "1-image inspection" }),
  ).toBeVisible();
  await act(async () => finishOld(page([run], 100)));
  fireEvent.click(screen.getByRole("button", { name: "Reopen inspection" }));
  expect(inspect).toHaveBeenCalledWith("partial-run");
});

it("inspects an unscoped upload with the configured detector and retries without uploading twice", async () => {
  let uploads = 0,
    attempts = 0;
  vi.spyOn(URL, "createObjectURL").mockReturnValue("blob:test");
  vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => {});
  serve((url, init) => {
    if (url.pathname.endsWith("/capability"))
      return json({
        available: true,
        uploads_available: true,
        default_model_id: "model",
      });
    if (url.pathname.endsWith("/uploads")) {
      uploads++;
      expect((init.body as FormData).has("dataset_version_id")).toBe(false);
      expect((init.body as FormData).has("batch_id")).toBe(false);
      return json({ id: "upload", original_filename: "stored-surface.png" });
    }
    if (url.pathname.endsWith("/upload/model")) {
      attempts++;
      return attempts === 1
        ? json({ detail: "Detector busy" }, 409)
        : json({
            items: [
              {
                id: "result",
                upload_id: "upload",
                model_id: "model",
                status: "succeeded",
                provenance: {},
                result: { detection_count: 0, detections: [] },
              },
            ],
          });
    }
    return json({});
  });
  render(<Upload />);
  fireEvent.change(await screen.findByLabelText("Select PNG or JPEG"), {
    target: {
      files: [new File(["image"], "surface.png", { type: "image/png" })],
    },
  });
  fireEvent.click(screen.getByRole("button", { name: "Inspect image" }));
  expect(
    await screen.findByText("Inspection could not finish. Try again."),
  ).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "Inspect image" }));
  expect(
    await screen.findByText("No defects detected in this image."),
  ).toBeVisible();
  expect(screen.getByText("stored-surface.png")).toBeVisible();
  expect(uploads).toBe(1);
  expect(attempts).toBe(2);
});

it("opens inspection directly, authenticates artifact fetches, and separates failed from zero detections", async () => {
  const image = {
    asset_id: "asset-one",
    status: "succeeded",
    detections: [],
    detection_count: 0,
    image_url: "/app/artifacts/one",
  };
  serve((url, init) => {
    if (url.pathname.endsWith("/images")) {
      return url.searchParams.get("offset") === "0"
        ? page([image], 0, true)
        : page(
            [
              {
                ...image,
                asset_id: "asset-two",
                status: "failed",
                last_error: "Fixture failure",
              },
            ],
            100,
          );
    }
    if (url.pathname.includes("/artifacts/")) {
      expect(new Headers(init.headers).get("Authorization")).toBe(
        "Bearer development-test-only",
      );
      return json({ detail: "Artifact unavailable" }, 404);
    }
    return json({ ...run, dataset_name: "Fixture", dataset_release: 1 });
  });
  render(<Inspection initialRunId={run.id} />);
  expect(
    await screen.findByText("No defects detected in this image."),
  ).toBeVisible();
  expect(await screen.findByText("This item is unavailable.")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "Next images" }));
  expect(
    await screen.findByText(
      "The inspection did not finish. No result is available.",
    ),
  ).toBeVisible();
  expect(screen.queryByText("No defects detected in this image.")).toBeNull();
});

it("preserves each batch in a paired comparison and clears evidence when the primary changes", async () => {
  const second = { ...run, id: "second-run", batch_id: "two" };
  serve((url, init) => {
    if (url.pathname.endsWith("/capability"))
      return json({
        available: false,
        uploads_available: true,
        reason: "Local detector execution is unavailable on this host.",
      });
    if (url.pathname.includes("/inspections/")) return json({ items: [] });
    if (url.pathname.endsWith("/datasets")) return page([dataset]);
    if (url.pathname.endsWith("/runs"))
      return page(url.searchParams.has("batch_id") ? [run] : [run, second]);
    if (url.pathname.endsWith("/compare"))
      return json({
        metrics: [
          {
            metric_name: "processed_image_count",
            unit: "images",
            left: { value: 8 },
            right: { value: 6 },
            absolute_delta: -2,
            relative_delta: -0.25,
            relative_delta_reason: null,
            percentage_point_delta: null,
          },
        ],
      });
    const request = JSON.parse(String(init.body));
    expect(request.scopes).toEqual([
      {
        role: "left",
        dataset_version_id: dataset.id,
        batch_id: run.batch_id,
        inference_run_id: run.id,
      },
      {
        role: "right",
        dataset_version_id: dataset.id,
        batch_id: second.batch_id,
        inference_run_id: second.id,
      },
    ]);
    return json({
      id: "snapshot-one",
      payload_sha256: "digest",
      payload: { scope_set: [] },
    });
  });
  render(<Analytics />);
  const right = await screen.findByLabelText("Compare with");
  await waitFor(() =>
    expect(right.querySelector('option[value="second-run"]')).toBeTruthy(),
  );
  fireEvent.change(right, { target: { value: second.id } });
  fireEvent.click(screen.getByRole("button", { name: "Compare results" }));

  expect(await screen.findByText("-25.0%")).toBeVisible();
  fireEvent.change(screen.getByLabelText("Inspection group"), {
    target: { value: second.id },
  });
  expect(screen.queryByText("-25.0%")).toBeNull();
});

it("offers a path to history without requiring a database identifier", () => {
  render(<Inspection />);
  expect(
    screen.getByRole("link", { name: /Inspection groups/ }),
  ).toHaveAttribute("href", "#app/history/runs");
  expect(screen.queryByRole("textbox")).toBeNull();
});

it("rejects a result linked to a different uploaded image", async () => {
  const { inspectUpload } = await import("../api/inspectUpload");
  serve(() =>
    json({
      id: "row",
      model_id: "model",
      upload_id: "other-image",
      status: "succeeded",
      result: { detection_count: 0, detections: [] },
    }),
  );
  await expect(inspectUpload("current-image", "model")).rejects.toThrow();
});
