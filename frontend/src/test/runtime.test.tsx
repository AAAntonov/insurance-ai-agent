import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";

import { EmployeeChatPanel, RuntimeAdminPanel } from "@/components/runtime/RuntimePanels";
import * as runtimeApi from "@/api/runtime";

vi.mock("@/api/runtime");

describe("EmployeeChatPanel", () => {
  beforeEach(() => {
    vi.resetAllMocks();
  });

  it("renders question input", () => {
    render(<EmployeeChatPanel />);
    expect(screen.getByPlaceholderText(/Задайте вопрос/i)).toBeInTheDocument();
  });

  it("starts run and shows stages", async () => {
    vi.mocked(runtimeApi.createRun).mockResolvedValue({
      run_id: "run-1",
      status: "completed",
      current_stage: "employee_answer",
      user_message: "OK",
      final_answer: "Ответ системы",
      citations: [{ title: "Doc 1" }],
      task_id: null,
      clarification_question: null,
      started_at: "2026-01-01",
      updated_at: "2026-01-01",
      completed_at: "2026-01-01",
      question_id: "q1",
    });
    vi.mocked(runtimeApi.fetchRun).mockResolvedValue({
      run_id: "run-1",
      status: "completed",
      current_stage: "employee_answer",
      user_message: "OK",
      final_answer: "Ответ системы",
      citations: [],
      task_id: null,
      clarification_question: null,
      started_at: "2026-01-01",
      updated_at: "2026-01-01",
      completed_at: "2026-01-01",
      question_id: "q1",
    });
    vi.mocked(runtimeApi.fetchRunEvents).mockResolvedValue([
      {
        event_id: "e1",
        run_id: "run-1",
        thread_id: "t1",
        node_id: "router",
        node_type: "router",
        started_at: "",
        finished_at: "",
        duration_ms: 0,
        status: "completed",
        input_summary: {},
        output_summary: {},
        route_selected: null,
        attempt_number: null,
        error_type: null,
        warnings: [],
      },
    ]);

    render(<EmployeeChatPanel />);
    fireEvent.change(screen.getByPlaceholderText(/Задайте вопрос/i), {
      target: { value: "Тестовый вопрос" },
    });
    fireEvent.click(screen.getByText("Отправить"));

    await waitFor(() => {
      expect(runtimeApi.createRun).toHaveBeenCalled();
      expect(screen.getByText("Ответ системы")).toBeInTheDocument();
    });
  });

  it("shows clarification form", async () => {
    vi.mocked(runtimeApi.createRun).mockResolvedValue({
      run_id: "run-2",
      status: "waiting_for_clarification",
      current_stage: "clarification_wait",
      user_message: null,
      final_answer: null,
      citations: [],
      task_id: null,
      clarification_question: "Уточните дату",
      started_at: "2026-01-01",
      updated_at: "2026-01-01",
      completed_at: null,
      question_id: "q2",
    });
    vi.mocked(runtimeApi.fetchRun).mockResolvedValue({
      run_id: "run-2",
      status: "waiting_for_clarification",
      current_stage: "clarification_wait",
      user_message: null,
      final_answer: null,
      citations: [],
      task_id: null,
      clarification_question: "Уточните дату",
      started_at: "2026-01-01",
      updated_at: "2026-01-01",
      completed_at: null,
      question_id: "q2",
    });
    vi.mocked(runtimeApi.fetchRunEvents).mockResolvedValue([]);

    render(<EmployeeChatPanel />);
    fireEvent.change(screen.getByPlaceholderText(/Задайте вопрос/i), { target: { value: "Q" } });
    fireEvent.click(screen.getByText("Отправить"));

    await waitFor(() => {
      expect(screen.getByText("Уточните дату")).toBeInTheDocument();
    });
  });
});

describe("RuntimeAdminPanel", () => {
  it("shows empty state", async () => {
    vi.mocked(runtimeApi.fetchRuns).mockResolvedValue([]);
    render(<RuntimeAdminPanel />);
    await waitFor(() => {
      expect(screen.getByText(/Нет запусков/i)).toBeInTheDocument();
    });
  });
});
