import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { AgentAnswers } from "../features/AgentAnswers";
import { api } from "../api/client";
vi.mock("../api/client", () => ({api: {
  agentQuestions: vi.fn().mockResolvedValue({evidence_kind:"development-fixture",questions:[]}),
  agentHistory: vi.fn().mockResolvedValue({items:[{id:"saved",created_at:"today"}]}),
  savedAnswer: vi.fn().mockResolvedValue({id:"saved",evidence_sha256:"hash",evidence:{question:"Saved question",bundle:{evidence_kind:"development-fixture"}},stages:{original:{draft:"unverified"},final:{status:"partial",verification_status:"numeric checks passed; document support cited"}}}),
  agentAnswer: vi.fn(),
}}));
it("reopens persisted answers without generation and labels the original", async () => {
  render(<AgentAnswers />);
  fireEvent.click(await screen.findByText("Reopen saved"));
  expect(await screen.findByText("Saved question")).toBeInTheDocument();
  expect(screen.getByText("Original draft — unverified model output")).toBeInTheDocument();
  expect(screen.getByText("partial")).toBeInTheDocument();
  expect(api.agentAnswer).not.toHaveBeenCalled();
});
