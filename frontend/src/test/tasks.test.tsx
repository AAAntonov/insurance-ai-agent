import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { TaskQueuePanel } from "@/components/tasks/TaskQueuePanel";
import { TaskCard } from "@/components/tasks/TaskCard";
import { MyQuestionsPanel } from "@/components/questions/MyQuestionsPanel";

const mockFetchTasks = vi.fn();
const mockFetchTask = vi.fn();
const mockClaim = vi.fn();
const mockDraft = vi.fn();
const mockAnswer = vi.fn();
const mockClarification = vi.fn();
const mockMyQuestions = vi.fn();
const mockFinalAnswer = vi.fn();

vi.mock("@/context/AuthContext", () => ({
  useAuth: () => ({ user: { id: "meth-001", role: "methodologist" } }),
}));

vi.mock("@/api/tasks", () => ({
  fetchTasks: (...args: unknown[]) => mockFetchTasks(...args),
  fetchTask: (...args: unknown[]) => mockFetchTask(...args),
  claimTask: (...args: unknown[]) => mockClaim(...args),
  releaseTask: vi.fn(),
  assignTask: vi.fn(),
  saveDraft: (...args: unknown[]) => mockDraft(...args),
  submitAnswer: (...args: unknown[]) => mockAnswer(...args),
  requestClarification: (...args: unknown[]) => mockClarification(...args),
  closeTask: vi.fn(),
  changeStatus: vi.fn(),
  changePriority: vi.fn(),
}));

vi.mock("@/api/questions", () => ({
  fetchMyQuestions: (...args: unknown[]) => mockMyQuestions(...args),
  fetchFinalAnswer: (...args: unknown[]) => mockFinalAnswer(...args),
  submitClarificationForQuestion: vi.fn(),
}));

const sampleTask = {
  id: "task_1",
  question_id: "q1",
  created_at: "t",
  updated_at: "t",
  created_by: "admin-001",
  insurance_type: "osago",
  topic: "ОСАГО",
  methodologist_group: "osago_team",
  assigned_to: null,
  priority: "normal" as const,
  status: "new" as const,
  escalation_reason: "insufficient",
  quality_decision: "escalate_methodologist",
  quality_status: "failed",
  question: "Срок выплаты?",
  router_summary: "route=retrieval",
  retrieval_summary: "sources=0",
  answer_summary: "status=insufficient",
  citation_summary: "invalid",
  ai_answer: "AI",
  source_ids: [],
  employee_id: "emp-001",
  methodologist_answer: null,
};

describe("TaskQueuePanel", () => {
  beforeEach(() => {
    mockFetchTasks.mockReset();
    mockFetchTask.mockReset();
    mockFetchTasks.mockResolvedValue({ tasks: [sampleTask], total: 1, counts: { new: 1 } });
    mockFetchTask.mockResolvedValue(sampleTask);
  });

  it("renders task list", async () => {
    render(<TaskQueuePanel />);
    await waitFor(() => expect(screen.getByText("Очередь задач")).toBeInTheDocument());
    await waitFor(() => expect(screen.getByText("Срок выплаты?")).toBeInTheDocument());
  });

  it("shows empty state", async () => {
    mockFetchTasks.mockResolvedValue({ tasks: [], total: 0, counts: {} });
    render(<TaskQueuePanel />);
    await waitFor(() => expect(screen.getByText("Задач нет")).toBeInTheDocument());
  });

  it("shows loading", () => {
    mockFetchTasks.mockImplementation(() => new Promise(() => {}));
    render(<TaskQueuePanel />);
    expect(screen.getByText("Загрузка...")).toBeInTheDocument();
  });
});

describe("TaskCard", () => {
  it("renders task card", () => {
    render(<TaskCard task={sampleTask} onUpdated={vi.fn()} />);
    expect(screen.getByText(/Карточка задачи task_1/)).toBeInTheDocument();
    expect(screen.getByText(/route=retrieval/)).toBeInTheDocument();
  });

  it("claims task", async () => {
    mockClaim.mockResolvedValue({ ...sampleTask, status: "in_progress" });
    render(<TaskCard task={sampleTask} onUpdated={vi.fn()} />);
    await userEvent.click(screen.getByRole("button", { name: "Принять" }));
    await waitFor(() => expect(mockClaim).toHaveBeenCalledWith("task_1"));
  });

  it("saves draft", async () => {
    mockDraft.mockResolvedValue(sampleTask);
    render(<TaskCard task={sampleTask} onUpdated={vi.fn()} />);
    await userEvent.type(screen.getByPlaceholderText("Итоговый ответ"), "Draft text");
    await userEvent.type(screen.getByPlaceholderText("Краткий ответ"), "Short");
    await userEvent.click(screen.getByRole("button", { name: "Черновик" }));
    await waitFor(() => expect(mockDraft).toHaveBeenCalled());
  });

  it("submits answer", async () => {
    mockAnswer.mockResolvedValue({ ...sampleTask, status: "answered" });
    render(<TaskCard task={sampleTask} onUpdated={vi.fn()} />);
    await userEvent.type(screen.getByPlaceholderText("Итоговый ответ"), "Final");
    await userEvent.type(screen.getByPlaceholderText("Краткий ответ"), "F");
    await userEvent.click(screen.getByRole("button", { name: "Отправить ответ" }));
    await waitFor(() => expect(mockAnswer).toHaveBeenCalled());
  });

  it("requests clarification", async () => {
    mockClarification.mockResolvedValue({ ...sampleTask, status: "waiting_for_clarification" });
    render(<TaskCard task={sampleTask} onUpdated={vi.fn()} />);
    await userEvent.type(screen.getByPlaceholderText("Уточняющий вопрос сотруднику"), "Когда ДТП?");
    await userEvent.click(screen.getByRole("button", { name: "Запросить уточнение" }));
    await waitFor(() => expect(mockClarification).toHaveBeenCalled());
  });
});

describe("MyQuestionsPanel", () => {
  beforeEach(() => {
    mockMyQuestions.mockReset();
    mockFinalAnswer.mockReset();
  });

  it("renders empty state", async () => {
    mockMyQuestions.mockResolvedValue([]);
    render(<MyQuestionsPanel />);
    await waitFor(() => expect(screen.getByText("Вопросов пока нет")).toBeInTheDocument());
  });

  it("shows escalated question", async () => {
    mockMyQuestions.mockResolvedValue([
      { id: "q1", user_id: "emp-001", question: "Срок ОСАГО?", task_status: "escalated", created_at: "t" },
    ]);
    render(<MyQuestionsPanel />);
    await waitFor(() => expect(screen.getByText("Срок ОСАГО?")).toBeInTheDocument());
  });

  it("shows final answer", async () => {
    mockMyQuestions.mockResolvedValue([
      { id: "q1", user_id: "emp-001", question: "Q", task_status: "answered", created_at: "t" },
    ]);
    mockFinalAnswer.mockResolvedValue({
      source: "methodologist",
      answer: "Полный ответ",
      short_answer: "Кратко",
      sources: [],
    });
    render(<MyQuestionsPanel />);
    await userEvent.click(await screen.findByText("Q"));
    await waitFor(() => expect(screen.getByText(/методолог/)).toBeInTheDocument());
  });

  it("handles error", async () => {
    mockMyQuestions.mockRejectedValue(new Error("Нет доступа"));
    render(<MyQuestionsPanel />);
    await waitFor(() => expect(screen.getByText("Нет доступа")).toBeInTheDocument());
  });
});
