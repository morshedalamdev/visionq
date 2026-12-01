import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "../App";
import { Landing } from "../features/Landing";
import { api } from "../api/client";

vi.mock("../api/client", () => ({
  api: {
    datasets: vi.fn().mockResolvedValue({ items: [], page: {} }),
    dataset: vi.fn(),
    batches: vi.fn().mockResolvedValue({ items: [], page: {} }),
    runs: vi.fn().mockResolvedValue({ items: [], page: {} }),
    uploads: vi.fn().mockResolvedValue({ items: [], page: {} }),
    agentFixture: vi.fn().mockResolvedValue(null),
  },
}));

describe("VisionQ app", () => {
  it("renders navigation and the persistent dataset empty state", async () => {
    render(<App route="analytics/quality" />);

    expect(screen.getByRole("navigation")).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "Dataset quality" }),
    ).toBeInTheDocument();
    expect(
      await screen.findByText("No dataset versions are persisted yet."),
    ).toBeInTheDocument();
  });
});

it("keeps public branding and preview independent of protected data", () => {
  vi.mocked(api.datasets).mockClear();
  render(<Landing />);
  const header = screen.getByRole("banner");
  expect(header).toHaveTextContent("VisionQ");
  expect(header).not.toHaveTextContent("Tech Infiny");
  expect(
    screen.getAllByRole("link", { name: "Open dashboard" })[0],
  ).toHaveAttribute("href", "#app/overview");
  expect(api.datasets).not.toHaveBeenCalled();
});

it("shows the overview and offers inspection and assistant navigation", async () => {
  render(<App />);
  expect(screen.getByRole("heading", { name: "Overview" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Upload image" })).toHaveAttribute(
    "href",
    "#app/inspection",
  );
  expect(screen.getByRole("link", { name: "AI Assistant" })).toHaveAttribute(
    "href",
    "#app/assistant",
  );
  expect(
    await screen.findByText("No recorded runs in this scope."),
  ).toBeVisible();
});
