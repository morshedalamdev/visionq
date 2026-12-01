import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { AgentAnswers } from "../features/AgentAnswers";
import { api } from "../api/client";
vi.mock("../api/client", () => ({
  api: {
    agentQuestions: vi.fn().mockResolvedValue({
      evidence_kind: "development-fixture",
      questions: [],
    }),
    agentHistory: vi
      .fn()
      .mockResolvedValue({ items: [{ id: "saved", created_at: "today" }] }),
    savedAnswer: vi.fn().mockResolvedValue({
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
          verification_status: "numeric checks passed; document support cited",
        },
      },
    }),
    agentAnswer: vi.fn(),
  },
}));
it("reopens persisted answers without generation and labels the original", async () => {
  render(<AgentAnswers historyOnly />);
  fireEvent.click(await screen.findByText("Open saved answer"));
  expect(await screen.findByText("Saved question")).toBeInTheDocument();
  expect(
    screen.getByText("Original draft — unverified model output"),
  ).toBeInTheDocument();
  expect(screen.getByText("Partially supported answer")).toBeInTheDocument();
  expect(api.agentAnswer).not.toHaveBeenCalled();
});

it("explains abstention and resets the conversation without generating another answer", async () => {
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
  fireEvent.click(
    await screen.findByRole("button", { name: "What can be established?" }),
  );
  fireEvent.click(screen.getByRole("button", { name: "Send question" }));
  expect(
    await screen.findByText(
      "The available evidence did not support an answer.",
    ),
  ).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "New conversation" }));
  expect(screen.queryByText("Insufficient evidence")).toBeNull();
  expect(api.agentAnswer).toHaveBeenCalledTimes(1);
});
