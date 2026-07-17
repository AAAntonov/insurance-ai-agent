import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { KnowledgeBasePanel } from "@/components/knowledge/KnowledgeBasePanel";

const mockFetch = vi.fn();
const mockFetchItem = vi.fn();
const mockApprove = vi.fn();
const mockCreateDraft = vi.fn();

vi.mock("@/api/knowledge", () => ({
  fetchKnowledge: (...args: unknown[]) => mockFetch(...args),
  fetchKnowledgeItem: (...args: unknown[]) => mockFetchItem(...args),
  updateKnowledge: vi.fn(),
  approveKnowledge: (...args: unknown[]) => mockApprove(...args),
  rejectKnowledge: vi.fn(),
  archiveKnowledge: vi.fn(),
  newKnowledgeVersion: vi.fn(),
  reindexKnowledge: vi.fn(),
  createDraftFromTask: (...args: unknown[]) => mockCreateDraft(...args),
  runKnowledgeAgent: vi.fn(),
}));

const item = {
  id: "know_1",
  title: "Экспертное знание: сроки ОСАГО",
  text: "Текст знания",
  short_summary: "Кратко",
  insurance_types: ["osago"],
  topic: "сроки",
  knowledge_type: "expert_explanation" as const,
  version: "1.0",
  status: "draft" as const,
  created_at: "t",
  updated_at: "t",
  tags: [],
  metadata: {
    duplicate_candidates: [{ knowledge_id: "know-osago-001", title: "Старое", score: 0.7, reason: "title", version: "1.0", status: "active" }],
  },
};

describe("KnowledgeBasePanel", () => {
  beforeEach(() => {
    mockFetch.mockReset();
    mockFetchItem.mockReset();
    mockFetch.mockResolvedValue({ items: [item], total: 1 });
    mockFetchItem.mockResolvedValue(item);
  });

  it("renders list", async () => {
    render(<KnowledgeBasePanel />);
    await waitFor(() => expect(screen.getByText("База знаний")).toBeInTheDocument());
    await waitFor(() => expect(screen.getByText(/Экспертное знание/)).toBeInTheDocument());
  });

  it("shows empty state", async () => {
    mockFetch.mockResolvedValue({ items: [], total: 0 });
    render(<KnowledgeBasePanel />);
    await waitFor(() => expect(screen.getByText("Записей нет")).toBeInTheDocument());
  });

  it("shows card with duplicates", async () => {
    render(<KnowledgeBasePanel />);
    await userEvent.click(await screen.findByText(/Экспертное знание/));
    await waitFor(() => expect(screen.getByText(/Похожие знания/)).toBeInTheDocument());
  });

  it("approves knowledge", async () => {
    mockApprove.mockResolvedValue({ ...item, status: "active" });
    render(<KnowledgeBasePanel />);
    await userEvent.click(await screen.findByText(/Экспертное знание/));
    await userEvent.click(await screen.findByRole("button", { name: "Approve" }));
    await waitFor(() => expect(mockApprove).toHaveBeenCalledWith("know_1"));
  });

  it("handles error", async () => {
    mockFetch.mockRejectedValue(new Error("Нет доступа"));
    render(<KnowledgeBasePanel />);
    await waitFor(() => expect(screen.getByText("Нет доступа")).toBeInTheDocument());
  });
});

describe("createDraftFromTask api", () => {
  it("mock works", async () => {
    mockCreateDraft.mockResolvedValue({
      knowledge: item,
      agent_output: { recommended_action: "create_new", duplicate_candidates: [] },
    });
    const result = await mockCreateDraft("task_1");
    expect(result.knowledge.id).toBe("know_1");
  });
});
