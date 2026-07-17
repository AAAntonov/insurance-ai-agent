import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { CitationTestPanel } from "@/components/citation/CitationTestPanel";

const mockRun = vi.fn();
const mockPreview = vi.fn();

vi.mock("@/api/citation", () => ({
  runCitationAgent: (...args: unknown[]) => mockRun(...args),
  runCitationPreview: (...args: unknown[]) => mockPreview(...args),
}));

const answerResult = {
  answer: "Ответ",
  short_answer: "Кратко",
  status: "answered",
  insurance_type: "osago",
  topic: "ОСАГО",
  citations: [
    {
      citation_id: "c1",
      source_id: "doc-1",
      source_type: "document",
      title: "Правила",
      document_id: "doc-1",
      knowledge_id: null,
      page: 1,
      paragraph: "1.1",
      version: "1.0",
      quoted_fragment: "Срок 20 дней",
      claim_ids: ["claim-1"],
    },
  ],
  used_source_ids: ["doc-1"],
  unsupported_claims: [],
  assumptions: [],
  needs_methodologist: false,
  warnings: [],
};

const retrievalResult = {
  query: "q",
  insurance_type: "osago",
  sources: [],
  total_candidates: 0,
  returned_count: 0,
  search_mode: "hybrid",
  sufficient_evidence: true,
  evidence_summary: "ok",
  warnings: [],
};

describe("CitationTestPanel", () => {
  beforeEach(() => {
    mockRun.mockReset();
    mockPreview.mockReset();
    sessionStorage.setItem("last_answer_result", JSON.stringify(answerResult));
    sessionStorage.setItem("last_retrieval_result", JSON.stringify(retrievalResult));
  });

  it("renders form", () => {
    render(<CitationTestPanel />);
    expect(screen.getByText("Тестировать Citation Agent")).toBeInTheDocument();
  });

  it("shows valid result", async () => {
    mockRun.mockResolvedValue({
      result: {
        validation_status: "valid",
        insurance_type: "osago",
        validated_citations: [],
        claim_validations: [],
        enriched_citations: [
          {
            citation_id: "c1",
            source_type: "document",
            title: "Правила",
            version: "1.0",
            page: 1,
            quoted_fragment: "Срок 20 дней",
            validation_status: "valid",
            display_label: "Правила, версия 1.0",
          },
        ],
        verified_citations_count: 1,
        partial_citations_count: 0,
        invalid_citations_count: 0,
        needs_methodologist: false,
        warnings: [],
        summary: "ok",
      },
      run_id: "r1",
      duration_ms: 10,
      model_id: "gpt-4o-mini",
      prompt_version: "x",
      mock_mode: true,
      timestamp: "t",
    });
    render(<CitationTestPanel />);
    await userEvent.type(screen.getByPlaceholderText("Вопрос"), "Срок ОСАГО");
    await userEvent.click(screen.getByRole("button", { name: /Run Citation/i }));
    await waitFor(() => {
      expect(screen.getByText(/valid/)).toBeInTheDocument();
      expect(screen.getByText(/mock/)).toBeInTheDocument();
    });
  });

  it("shows invalid result", async () => {
    mockRun.mockResolvedValue({
      result: {
        validation_status: "invalid",
        insurance_type: "osago",
        validated_citations: [],
        claim_validations: [],
        enriched_citations: [],
        verified_citations_count: 0,
        partial_citations_count: 0,
        invalid_citations_count: 1,
        needs_methodologist: true,
        warnings: ["bad"],
        summary: "fail",
      },
      run_id: "r2",
      duration_ms: 10,
      model_id: "gpt-4o-mini",
      prompt_version: "x",
      mock_mode: true,
      timestamp: "t",
    });
    render(<CitationTestPanel />);
    await userEvent.type(screen.getByPlaceholderText("Вопрос"), "test");
    await userEvent.click(screen.getByRole("button", { name: /Run Citation/i }));
    await waitFor(() => expect(screen.getByText(/invalid/)).toBeInTheDocument());
  });

  it("handles error", async () => {
    mockRun.mockRejectedValue(new Error("Citation Agent отключён"));
    render(<CitationTestPanel />);
    await userEvent.type(screen.getByPlaceholderText("Вопрос"), "test");
    await userEvent.click(screen.getByRole("button", { name: /Run Citation/i }));
    await waitFor(() => expect(screen.getByText("Citation Agent отключён")).toBeInTheDocument());
  });

  it("runs preview pipeline", async () => {
    mockPreview.mockResolvedValue({ preview_status: "completed" });
    render(<CitationTestPanel />);
    await userEvent.type(screen.getByPlaceholderText("Вопрос"), "ОСАГО");
    await userEvent.click(screen.getByRole("button", { name: /Router → Retrieval → Answer → Citation/i }));
    await waitFor(() => expect(screen.getByText(/Preview: completed/)).toBeInTheDocument());
  });
});
