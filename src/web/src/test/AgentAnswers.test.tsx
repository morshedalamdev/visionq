import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { AgentAnswers } from "../features/AgentAnswers";
import { api } from "../api/client";
vi.mock("../api/client", () => ({
  api: {
    agentQuestions: vi.fn().mockResolvedValue({
      evidence_kind: "application-only",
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
        bundle: { evidence_kind: "application-only" },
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
it("reopens persisted answers without generation and omits private verification stages", async () => {
  render(<AgentAnswers historyOnly />);
  fireEvent.click(await screen.findByText("Open saved answer"));
  expect(await screen.findByText("Saved question")).toBeInTheDocument();
  expect(
    screen.queryByText("Original draft — unverified model output"),
  ).toBeNull();
  expect(screen.getByText("Partially supported answer")).toBeInTheDocument();
  expect(api.agentAnswer).not.toHaveBeenCalled();
});

it("explains abstention and resets the conversation without generating another answer", async () => {
  vi.mocked(api.agentQuestions).mockResolvedValueOnce({
    evidence_kind: "application-only",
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
      bundle: { evidence_kind: "application-only" },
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

it("keeps verified numeric scope and denominator while withholding private passages", async () => {
  vi.mocked(api.agentQuestions).mockResolvedValueOnce({
    evidence_kind: "application-only",
    questions: [
      { id: "q", question: "What did the inspection find?" },
      { id: "internal", question: "What is the SSH command?" },
      {
        id: "dev",
        question: "Example training question",
        evidence_kind: "development-fixture",
      },
    ],
  });
  vi.mocked(api.agentAnswer).mockResolvedValueOnce({
    id: "private-id",
    evidence_sha256: "private-hash",
    evidence: {
      question: "What did the inspection find?",
      bundle: { evidence_kind: "application-only" },
    },
    stages: {
      final: {
        status: "partial",
        numeric_claims: [
          {
            metric_name: "predicted_box_count",
            unit: "boxes",
            value: 1,
            basis: {
              filters: { class_id: 5 },
              denominator_name: "processed_image_count",
              denominator_value: 9,
            },
          },
        ],
        document_claims: [
          {
            excerpt: "Review the surface in good light.",
            citation: { title: "Inspection guide" },
          },
          {
            excerpt: "ssh operator@lab.internal",
            citation: { title: "Deployment SSH commands" },
          },
          { excerpt: { raw: "private-note" }, reference: "private-source" },
        ],
        unresolved: [{ reason: "private-error" }],
      },
      original: { draft: { debug: "private-draft" } },
    },
  });
  render(<AgentAnswers />);
  fireEvent.click(
    await screen.findByRole("button", {
      name: "What did the inspection find?",
    }),
  );
  expect(
    screen.queryByText(/SSH command|Example training question/),
  ).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Send question" }));
  expect(
    await screen.findByText(
      "The inspection recorded 1 potential defect region (scratches). Processed images: 9.",
    ),
  ).toBeVisible();
  expect(screen.getByText("Review the surface in good light.")).toBeVisible();
  expect(document.body.textContent).not.toMatch(
    /private-|operator@|SSH|\[object Object\]/,
  );
});
