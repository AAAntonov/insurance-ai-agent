import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { AnswerTestPanel } from "@/components/answer/AnswerTestPanel";

const mockRun = vi.fn();
const mockPreview = vi.fn();
const mockRetrieval = vi.fn();

vi.mock("@/api/answer", () => ({
  runAnswerAgent: (...args: unknown[]) => mockRun(...args),
  runAnswerPreview: (...args: unknown[]) => mockPreview(...args),
}));

vi.mock("@/api/retrieval", () => ({
  runRetrievalAgent: (...args: unknown[]) => mockRetrieval(...args),
}));

const retrievalResult = {
  query: "ОСАГО",
  insurance_type: "osago",
  sources: [
    {
      source_id: "doc-1",
      source_type: "document",
      title: "Правила ОСАГО",
      document_id: "doc-1",
      knowledge_id: null,
      insurance_type: "osago",
      section: null,
      article: "1",
      paragraph: "1.1",
      page: 1,
      text: "Срок выплаты до 20 дней",
      score: 0.9,
      version: "1.0",
      effective_from: null,
      effective_to: null,
      status: "active",
      file_path: "documents/osago/test.md",
      metadata: {},
    },
  ],
  total_candidates: 1,
  returned_count: 1,
  search_mode: "hybrid",
  sufficient_evidence: true,
  evidence_summary: "ok",
  warnings: [],
};

const answerResponse = {
  result: {
    answer: "## Краткий ответ\nСрок до 20 дней",
    short_answer: "Срок до 20 рабочих дней",
    status: "answered",
    insurance_type: "osago",
    topic: "ОСАГО",
    citations: [
      {
        citation_id: "c1",
        source_id: "doc-1",
        source_type: "document",
        title: "Правила ОСАГО",
        document_id: "doc-1",
        knowledge_id: null,
        page: 1,
        section: null,
        article: "1",
        paragraph: "1.1",
        version: "1.0",
        effective_from: null,
        effective_to: null,
        quoted_fragment: "Срок выплаты до 20 дней",
        claim_ids: ["claim-1"],
      },
    ],
    used_source_ids: ["doc-1"],
    unsupported_claims: [],
    assumptions: [],
    needs_methodologist: false,
    follow_up_question: null,
    warnings: [],
  },
  run_id: "run-a1",
  duration_ms: 120,
  model_id: "gpt-4o",
  prompt_version: "abc",
  mock_mode: true,
  timestamp: "2026-07-16T00:00:00Z",
};

describe("AnswerTestPanel", () => {
  beforeEach(() => {
    mockRun.mockReset();
    mockPreview.mockReset();
    mockRetrieval.mockReset();
    sessionStorage.clear();
    sessionStorage.setItem("last_retrieval_result", JSON.stringify(retrievalResult));
  });

  it("renders form", () => {
    render(<AnswerTestPanel />);
    expect(screen.getByText("Тестировать Answer Agent")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Run Answer/i })).toBeDisabled();
  });

  it("shows successful answer with citations", async () => {
    mockRun.mockResolvedValue(answerResponse);
    render(<AnswerTestPanel />);
    await userEvent.type(screen.getByPlaceholderText("Вопрос"), "Срок выплаты ОСАГО");
    await userEvent.click(screen.getByRole("button", { name: /Run Answer/i }));
    await waitFor(() => {
      expect(screen.getByText(/Срок до 20 рабочих дней/)).toBeInTheDocument();
      expect(screen.getByText("Правила ОСАГО")).toBeInTheDocument();
      expect(screen.getByText(/mock/)).toBeInTheDocument();
    });
  });

  it("shows insufficient_evidence", async () => {
    mockRun.mockResolvedValue({
      ...answerResponse,
      result: {
        ...answerResponse.result,
        status: "insufficient_evidence",
        short_answer: "Недостаточно данных",
        answer: "Недостаточно данных для ответа",
        citations: [],
        needs_methodologist: true,
      },
    });
    render(<AnswerTestPanel />);
    await userEvent.type(screen.getByPlaceholderText("Вопрос"), "test");
    await userEvent.click(screen.getByRole("button", { name: /Run Answer/i }));
    await waitFor(() => {
      expect(screen.getByText(/insufficient_evidence/)).toBeInTheDocument();
    });
  });

  it("shows clarification_required", async () => {
    mockRun.mockResolvedValue({
      ...answerResponse,
      result: {
        ...answerResponse.result,
        status: "clarification_required",
        short_answer: "",
        answer: "",
        follow_up_question: "Уточните вид страхования",
      },
    });
    render(<AnswerTestPanel />);
    await userEvent.type(screen.getByPlaceholderText("Вопрос"), "test");
    await userEvent.click(screen.getByRole("button", { name: /Run Answer/i }));
    await waitFor(() => {
      expect(screen.getByText(/clarification_required/)).toBeInTheDocument();
    });
  });

  it("shows unsupported_claims and needs_methodologist", async () => {
    mockRun.mockResolvedValue({
      ...answerResponse,
      result: {
        ...answerResponse.result,
        unsupported_claims: [{ claim: "X", reason: "no source", severity: "high" }],
        needs_methodologist: true,
        warnings: ["warn"],
      },
    });
    render(<AnswerTestPanel />);
    await userEvent.type(screen.getByPlaceholderText("Вопрос"), "test");
    await userEvent.click(screen.getByRole("button", { name: /Run Answer/i }));
    await waitFor(() => {
      expect(screen.getByText(/needs_methodologist: true/)).toBeInTheDocument();
      expect(screen.getByText(/no source/)).toBeInTheDocument();
    });
  });

  it("handles error", async () => {
    mockRun.mockRejectedValue(new Error("Answer Agent отключён"));
    render(<AnswerTestPanel />);
    await userEvent.type(screen.getByPlaceholderText("Вопрос"), "test");
    await userEvent.click(screen.getByRole("button", { name: /Run Answer/i }));
    await waitFor(() => {
      expect(screen.getByText("Answer Agent отключён")).toBeInTheDocument();
    });
  });

  it("shows loading", async () => {
    mockRun.mockImplementation(() => new Promise((r) => setTimeout(r, 100)));
    render(<AnswerTestPanel />);
    await userEvent.type(screen.getByPlaceholderText("Вопрос"), "test");
    await userEvent.click(screen.getByRole("button", { name: /Run Answer/i }));
    expect(screen.getByRole("button", { name: "..." })).toBeDisabled();
  });

  it("runs preview pipeline", async () => {
    mockPreview.mockResolvedValue({
      preview_status: "completed",
      duration_ms: 300,
      message: null,
    });
    render(<AnswerTestPanel />);
    await userEvent.type(screen.getByPlaceholderText("Вопрос"), "ОСАГО выплата");
    await userEvent.click(screen.getByRole("button", { name: /Router → Retrieval → Answer/i }));
    await waitFor(() => {
      expect(screen.getByText(/Preview: completed/)).toBeInTheDocument();
    });
  });
});

describe("answer access roles", () => {
  it("employee can access chat section", async () => {
    const { canAccessSection, NAV_SECTIONS } = await import("@/types/auth");
    const chat = NAV_SECTIONS.find((s) => s.id === "chat")!;
    expect(canAccessSection("employee", chat)).toBe(true);
  });
});
