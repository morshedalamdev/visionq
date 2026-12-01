import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { AgentAnswers } from "../features/AgentAnswers";
import { api } from "../api/client";
vi.mock("../api/client", () => ({
  api: {
    agentQuestions: vi
      .fn()
      .mockResolvedValue({
        evidence_kind: "development-fixture",
        questions: [],
      }),
    agentHistory: vi
      .fn()
      .mockResolvedValue({ items: [{ id: "saved", created_at: "today" }] }),
    savedAnswer: vi
      .fn()
      .mockResolvedValue({
        id: "saved",
        evidence_sha256: "hash",
        evidence: {
          question: "Saved question",
          bundle: { evidence_kind: "development-fixture" },
        },
        stages: {
          original: { draft: "unverified" },
          final: {
            status: "partial",
            verification_status:
              "numeric checks passed; document support cited",
          },
        },
      }),
    agentAnswer: vi.fn(),
  },
}));
it("reopens persisted answers without generation and labels the original", async () => {
  render(<AgentAnswers />);
  fireEvent.click(await screen.findByText("Reopen saved"));
  expect(await screen.findByText("Saved question")).toBeInTheDocument();
  expect(
    screen.getByText("Original draft — unverified model output"),
  ).toBeInTheDocument();
  expect(screen.getByText("partial")).toBeInTheDocument();
  expect(api.agentAnswer).not.toHaveBeenCalled();
});

it("keeps an abstention and retries history without generating another answer", async () => {
  vi.mocked(api.agentQuestions).mockResolvedValueOnce({
    evidence_kind: "development-fixture",
    questions: [{ id: "scope", question: "What can be established?" }],
  });
  vi.mocked(api.agentHistory)
    .mockResolvedValueOnce({ items: [] })
    .mockRejectedValueOnce(new Error("History temporarily unavailable"))
    .mockResolvedValueOnce({ items: [] });
  vi.mocked(api.agentAnswer).mockResolvedValueOnce({
    id: "abstention",
    evidence_sha256: "fixture",
    evidence: {
      question: "What can be established?",
      bundle: { evidence_kind: "development-fixture" },
    },
    stages: {
      final: {
        status: "abstained",
        verification_status: "No supported claims",
      },
    },
  });
  render(<AgentAnswers />);
  await screen.findByRole("option", { name: "What can be established?" });
  fireEvent.change(screen.getByLabelText("Suggested question"), {
    target: { value: "scope" },
  });
  fireEvent.click(screen.getByRole("button", { name: /Generate answer/ }));
  expect(
    await screen.findByText(
      "The available evidence did not support an answer.",
    ),
  ).toBeVisible();
  expect(
    await screen.findByText("History temporarily unavailable"),
  ).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "Retry" }));
  expect(await screen.findByText("abstained")).toBeVisible();
  expect(api.agentAnswer).toHaveBeenCalledTimes(1);
});
