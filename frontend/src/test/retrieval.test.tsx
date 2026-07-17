import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { RetrievalAdminPanel, RetrievalTestPanel } from "@/components/retrieval/RetrievalPanels";

const mockFetchStatus = vi.fn();
const mockRebuild = vi.fn();
const mockSearch = vi.fn();
const mockRun = vi.fn();

vi.mock("@/api/retrieval", () => ({
  fetchIndexStatus: () => mockFetchStatus(),
  rebuildIndex: () => mockRebuild(),
  searchRetrieval: (...args: unknown[]) => mockSearch(...args),
  runRetrievalAgent: (...args: unknown[]) => mockRun(...args),
}));

const statusMock = {
  index_version: "abc123",
  indexed_at: "2026-07-16T00:00:00Z",
  document_count: 3,
  knowledge_count: 2,
  chunk_count: 10,
  errors: [],
  index_exists: true,
  mock_mode: true,
};

describe("RetrievalAdminPanel", () => {
  beforeEach(() => {
    mockFetchStatus.mockReset();
    mockRebuild.mockReset();
    mockSearch.mockReset();
    mockFetchStatus.mockResolvedValue(statusMock);
  });

  it("shows index status", async () => {
    render(<RetrievalAdminPanel />);
    await waitFor(() => {
      expect(screen.getByText(/abc123/)).toBeInTheDocument();
      expect(screen.getByText(/Чанков: 10/)).toBeInTheDocument();
    });
  });

  it("triggers rebuild", async () => {
    mockRebuild.mockResolvedValue({});
    render(<RetrievalAdminPanel />);
    await waitFor(() => screen.getByText(/abc123/));
    await userEvent.click(screen.getByRole("button", { name: /Полная переиндексация/i }));
    await waitFor(() => expect(mockRebuild).toHaveBeenCalled());
  });

  it("shows search results", async () => {
    mockSearch.mockResolvedValue({
      query: "ОСАГО",
      insurance_type: "osago",
      sources: [
        {
          source_id: "c1",
          source_type: "document",
          title: "Тест ОСАГО",
          document_id: "doc-1",
          knowledge_id: null,
          insurance_type: "osago",
          section: null,
          article: "1",
          paragraph: "1.1",
          page: 1,
          text: "Фрагмент текста",
          score: 0.85,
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
    });

    render(<RetrievalAdminPanel />);
    await waitFor(() => screen.getByText(/abc123/));
    await userEvent.type(screen.getByPlaceholderText("Тестовый запрос"), "ОСАГО");
    await userEvent.click(screen.getByRole("button", { name: /^Поиск$/i }));

    await waitFor(() => {
      expect(screen.getByText("Тест ОСАГО")).toBeInTheDocument();
      expect(screen.getByText("0.85")).toBeInTheDocument();
    });
  });

  it("shows empty search result", async () => {
    mockSearch.mockResolvedValue({
      query: "empty",
      insurance_type: "osago",
      sources: [],
      total_candidates: 0,
      returned_count: 0,
      search_mode: "hybrid",
      sufficient_evidence: false,
      evidence_summary: "none",
      warnings: ["Нет результатов"],
    });

    render(<RetrievalAdminPanel />);
    await waitFor(() => screen.getByText(/abc123/));
    await userEvent.type(screen.getByPlaceholderText("Тестовый запрос"), "empty");
    await userEvent.click(screen.getByRole("button", { name: /^Поиск$/i }));

    await waitFor(() => {
      expect(screen.getByText(/Результаты не найдены/i)).toBeInTheDocument();
    });
  });

  it("shows search error", async () => {
    mockSearch.mockRejectedValue(new Error("Индекс не найден"));

    render(<RetrievalAdminPanel />);
    await waitFor(() => screen.getByText(/abc123/));
    await userEvent.type(screen.getByPlaceholderText("Тестовый запрос"), "test");
    await userEvent.click(screen.getByRole("button", { name: /^Поиск$/i }));

    await waitFor(() => {
      expect(screen.getByText("Индекс не найден")).toBeInTheDocument();
    });
  });

  it("shows loading indicator", async () => {
    mockSearch.mockImplementation(() => new Promise((r) => setTimeout(r, 100)));

    render(<RetrievalAdminPanel />);
    await waitFor(() => screen.getByText(/abc123/));
    await userEvent.type(screen.getByPlaceholderText("Тестовый запрос"), "ОСАГО");
    await userEvent.click(screen.getByRole("button", { name: /^Поиск$/i }));

    expect(screen.getByRole("button", { name: /Поиск\.\.\./i })).toBeDisabled();
  });
});

describe("RetrievalTestPanel", () => {
  beforeEach(() => {
    mockRun.mockReset();
  });

  it("renders agent test form", () => {
    render(<RetrievalTestPanel />);
    expect(screen.getByText("Тестировать Retrieval")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Run/i })).toBeDisabled();
  });

  it("shows agent result", async () => {
    mockRun.mockResolvedValue({
      result: {
        query: "ОСАГО",
        insurance_type: "osago",
        sources: [],
        total_candidates: 2,
        returned_count: 2,
        search_mode: "hybrid",
        sufficient_evidence: true,
        evidence_summary: "ok",
        warnings: [],
      },
      run_id: "run-r1",
      duration_ms: 50,
      index_version: "v1",
      search_mode: "hybrid",
      timestamp: "2026-07-16T00:00:00Z",
      mock_mode: true,
    });

    render(<RetrievalTestPanel />);
    await userEvent.type(screen.getByPlaceholderText("Вопрос"), "ОСАГО");
    await userEvent.click(screen.getByRole("button", { name: /Run/i }));

    await waitFor(() => {
      expect(screen.getByText(/sources: 2/)).toBeInTheDocument();
      expect(screen.getByText(/mock/)).toBeInTheDocument();
    });
  });
});

describe("retrieval access roles", () => {
  it("employee can access chat with retrieval test", async () => {
    const { canAccessSection, NAV_SECTIONS } = await import("@/types/auth");
    const chat = NAV_SECTIONS.find((s) => s.id === "chat")!;
    expect(canAccessSection("employee", chat)).toBe(true);
  });

  it("admin can access agent builder with index panel", async () => {
    const { canAccessSection, NAV_SECTIONS } = await import("@/types/auth");
    const builder = NAV_SECTIONS.find((s) => s.id === "agent-builder")!;
    expect(canAccessSection("admin", builder)).toBe(true);
  });

  it("employee cannot access agent builder index admin", async () => {
    const { canAccessSection, NAV_SECTIONS } = await import("@/types/auth");
    const builder = NAV_SECTIONS.find((s) => s.id === "agent-builder")!;
    expect(canAccessSection("employee", builder)).toBe(false);
  });
});
