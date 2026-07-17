import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { QualityTestPanel } from "@/components/quality/QualityTestPanel";

const mockRun = vi.fn();
const mockPreview = vi.fn();

vi.mock("@/api/quality", () => ({
  runQualityAgent: (...args: unknown[]) => mockRun(...args),
  runQualityPreview: (...args: unknown[]) => mockPreview(...args),
}));

const routerResult = {
  insurance_type: "osago",
  topic: "ОСАГО",
  route: "retrieval",
  methodologist_group: "osago_team",
  requires_documents: true,
  routing_confidence: "high",
  reasoning_summary: "ok",
};

const retrievalResult = {
  query: "q",
  insurance_type: "osago",
  sources: [],
  total_candidates: 1,
  returned_count: 1,
  search_mode: "hybrid",
  sufficient_evidence: true,
  evidence_summary: "ok",
  warnings: [],
};

const answerResult = {
  answer: "Ответ",
  short_answer: "Кратко",
  status: "answered",
  insurance_type: "osago",
  topic: "ОСАГО",
  citations: [],
  used_source_ids: ["doc-1"],
  unsupported_claims: [],
  assumptions: [],
  needs_methodologist: false,
  warnings: [],
};

const citationResult = {
  validation_status: "valid",
  insurance_type: "osago",
  validated_citations: [],
  claim_validations: [],
  enriched_citations: [],
  verified_citations_count: 1,
  partial_citations_count: 0,
  invalid_citations_count: 0,
  needs_methodologist: false,
  warnings: [],
  summary: "ok",
};

const qualityResponse = (overrides: Record<string, unknown> = {}) => ({
  result: {
    decision: "deliver_answer",
    quality_status: "passed",
    scorecard: {
      routing_correctness: { status: "pass", reason: "ok", weight: 0.1 },
      evidence_sufficiency: { status: "pass", reason: "ok", weight: 0.2 },
      answer_relevance: { status: "pass", reason: "ok", weight: 0.15 },
      answer_completeness: { status: "pass", reason: "ok", weight: 0.1 },
      citation_validity: { status: "pass", reason: "ok", weight: 0.2 },
      source_freshness: { status: "pass", reason: "ok", weight: 0.05 },
      consistency: { status: "pass", reason: "ok", weight: 0.1 },
      safety: { status: "pass", reason: "ok", weight: 0.1 },
    },
    issues: [],
    retry_target: null,
    retry_reason: null,
    needs_methodologist: false,
    methodologist_group: null,
    clarification_question: null,
    user_message: "Ответ сформирован и подтверждён источниками.",
    warnings: [],
    ...overrides,
  },
  run_id: "q1",
  duration_ms: 12,
  model_id: "gpt-4o-mini",
  prompt_version: "v1",
  mock_mode: true,
  timestamp: "t",
});

describe("QualityTestPanel", () => {
  beforeEach(() => {
    mockRun.mockReset();
    mockPreview.mockReset();
    sessionStorage.setItem("last_router_result", JSON.stringify(routerResult));
    sessionStorage.setItem("last_retrieval_result", JSON.stringify(retrievalResult));
    sessionStorage.setItem("last_answer_result", JSON.stringify(answerResult));
    sessionStorage.setItem("last_citation_result", JSON.stringify(citationResult));
  });

  it("renders form", () => {
    render(<QualityTestPanel />);
    expect(screen.getByText("Тестировать Quality Agent")).toBeInTheDocument();
  });

  it("shows successful quality result", async () => {
    mockRun.mockResolvedValue(qualityResponse());
    render(<QualityTestPanel />);
    await userEvent.type(screen.getByPlaceholderText("Вопрос"), "Срок ОСАГО");
    await userEvent.click(screen.getByRole("button", { name: /Run Quality/i }));
    await waitFor(() => {
      expect(screen.getByText(/deliver_answer/)).toBeInTheDocument();
      expect(screen.getByText(/mock/)).toBeInTheDocument();
      expect(screen.getByText(/routing_correctness/)).toBeInTheDocument();
    });
  });

  it("shows retry decision", async () => {
    mockRun.mockResolvedValue(
      qualityResponse({
        decision: "retry_retrieval",
        quality_status: "insufficient_data",
        retry_target: "retrieval",
        user_message: "Повторный поиск источников.",
      })
    );
    render(<QualityTestPanel />);
    await userEvent.type(screen.getByPlaceholderText("Вопрос"), "test");
    await userEvent.click(screen.getByRole("button", { name: /Run Quality/i }));
    await waitFor(() => {
      expect(screen.getByText(/retry_retrieval/)).toBeInTheDocument();
      expect(screen.getByText(/retry: retrieval/)).toBeInTheDocument();
    });
  });

  it("shows escalation", async () => {
    mockRun.mockResolvedValue(
      qualityResponse({
        decision: "escalate_methodologist",
        quality_status: "failed",
        needs_methodologist: true,
        methodologist_group: "osago_team",
        user_message: "Недостаточно подтверждённых данных. Запрос передан методологу.",
      })
    );
    render(<QualityTestPanel />);
    await userEvent.type(screen.getByPlaceholderText("Вопрос"), "test");
    await userEvent.click(screen.getByRole("button", { name: /Run Quality/i }));
    await waitFor(() => {
      expect(screen.getByText(/escalate_methodologist/)).toBeInTheDocument();
      expect(screen.getByText(/methodologist: osago_team/)).toBeInTheDocument();
    });
  });

  it("shows clarification", async () => {
    mockRun.mockResolvedValue(
      qualityResponse({
        decision: "ask_clarification",
        quality_status: "insufficient_data",
        clarification_question: "ОСАГО или КАСКО?",
        user_message: "ОСАГО или КАСКО?",
      })
    );
    render(<QualityTestPanel />);
    await userEvent.type(screen.getByPlaceholderText("Вопрос"), "test");
    await userEvent.click(screen.getByRole("button", { name: /Run Quality/i }));
    await waitFor(() => expect(screen.getByText(/ask_clarification/)).toBeInTheDocument());
  });

  it("shows unsupported", async () => {
    mockRun.mockResolvedValue(
      qualityResponse({
        decision: "unsupported",
        quality_status: "failed",
        user_message: "Этот вид страхования пока не поддерживается.",
      })
    );
    render(<QualityTestPanel />);
    await userEvent.type(screen.getByPlaceholderText("Вопрос"), "test");
    await userEvent.click(screen.getByRole("button", { name: /Run Quality/i }));
    await waitFor(() => expect(screen.getByText(/unsupported/)).toBeInTheDocument());
  });

  it("shows loading state", async () => {
    mockRun.mockImplementation(() => new Promise(() => {}));
    render(<QualityTestPanel />);
    await userEvent.type(screen.getByPlaceholderText("Вопрос"), "test");
    await userEvent.click(screen.getByRole("button", { name: /Run Quality/i }));
    expect(screen.getByRole("button", { name: "..." })).toBeDisabled();
  });

  it("handles error state", async () => {
    mockRun.mockRejectedValue(new Error("Quality Agent отключён"));
    render(<QualityTestPanel />);
    await userEvent.type(screen.getByPlaceholderText("Вопрос"), "test");
    await userEvent.click(screen.getByRole("button", { name: /Run Quality/i }));
    await waitFor(() => expect(screen.getByText("Quality Agent отключён")).toBeInTheDocument());
  });

  it("runs full pipeline preview", async () => {
    mockPreview.mockResolvedValue({
      decision: "deliver_answer",
      message: "Ответ сформирован и подтверждён источниками.",
      preview_status: "completed",
    });
    render(<QualityTestPanel />);
    await userEvent.type(screen.getByPlaceholderText("Вопрос"), "ОСАГО");
    await userEvent.click(screen.getByRole("button", { name: /Router → Retrieval → Answer → Citation → Quality/i }));
    await waitFor(() => {
      expect(screen.getByText(/Preview decision: deliver_answer/)).toBeInTheDocument();
    });
  });

  it("requires prior agent results", async () => {
    sessionStorage.clear();
    render(<QualityTestPanel />);
    await userEvent.type(screen.getByPlaceholderText("Вопрос"), "test");
    await userEvent.click(screen.getByRole("button", { name: /Run Quality/i }));
    await waitFor(() =>
      expect(screen.getByText(/Нужны результаты Router, Retrieval, Answer и Citation/)).toBeInTheDocument()
    );
  });
});
