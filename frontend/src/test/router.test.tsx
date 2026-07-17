import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { RouterTestPanel } from "@/components/router/RouterTestPanel";

const mockRun = vi.fn();

vi.mock("@/api/router", () => ({
  runRouterAgent: (...args: unknown[]) => mockRun(...args),
}));

describe("RouterTestPanel", () => {
  beforeEach(() => {
    mockRun.mockReset();
  });

  it("renders test form", () => {
    render(<RouterTestPanel />);
    expect(screen.getByText("Тестировать Router")).toBeInTheDocument();
    expect(screen.getByPlaceholderText(/ОСАГО/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Запустить Router/i })).toBeDisabled();
  });

  it("shows successful result", async () => {
    mockRun.mockResolvedValue({
      result: {
        insurance_type: "osago",
        topic: "ОСАГО",
        route: "retrieval",
        methodologist_group: "osago_team",
        requires_documents: true,
        routing_confidence: "high",
        reasoning_summary: "Определён ОСАГО",
        clarification_question: null,
        warnings: [],
      },
      run_id: "run-1",
      duration_ms: 42,
      model_id: "gpt-4o-mini",
      prompt_version: "abc",
      mock_mode: true,
      timestamp: "2026-07-16T00:00:00Z",
    });

    render(<RouterTestPanel />);
    await userEvent.type(screen.getByPlaceholderText(/ОСАГО/i), "ОСАГО выплата");
    await userEvent.click(screen.getByRole("button", { name: /Запустить Router/i }));

    await waitFor(() => {
      expect(screen.getByText("osago")).toBeInTheDocument();
      expect(screen.getByText("mock mode")).toBeInTheDocument();
    });
  });

  it("shows clarification result", async () => {
    mockRun.mockResolvedValue({
      result: {
        insurance_type: null,
        topic: "Неоднозначно",
        route: "clarification",
        methodologist_group: null,
        requires_documents: false,
        routing_confidence: "low",
        reasoning_summary: "Нужно уточнение",
        clarification_question: "ОСАГО или КАСКО?",
        warnings: ["ambiguous"],
      },
      run_id: "run-2",
      duration_ms: 30,
      model_id: "gpt-4o-mini",
      prompt_version: "abc",
      mock_mode: true,
      timestamp: "2026-07-16T00:00:00Z",
    });

    render(<RouterTestPanel />);
    await userEvent.type(screen.getByPlaceholderText(/ОСАГО/i), "ОСАГО и КАСКО");
    await userEvent.click(screen.getByRole("button", { name: /Запустить Router/i }));

    await waitFor(() => {
      expect(screen.getByText(/ОСАГО или КАСКО/i)).toBeInTheDocument();
    });
  });

  it("handles error", async () => {
    mockRun.mockRejectedValue(new Error("Router Agent отключён"));

    render(<RouterTestPanel />);
    await userEvent.type(screen.getByPlaceholderText(/ОСАГО/i), "test");
    await userEvent.click(screen.getByRole("button", { name: /Запустить Router/i }));

    await waitFor(() => {
      expect(screen.getByText("Router Agent отключён")).toBeInTheDocument();
    });
  });

  it("shows loading state", async () => {
    mockRun.mockImplementation(
      () => new Promise((resolve) => setTimeout(resolve, 100))
    );

    render(<RouterTestPanel />);
    await userEvent.type(screen.getByPlaceholderText(/ОСАГО/i), "ОСАГО");
    await userEvent.click(screen.getByRole("button", { name: /Запустить Router/i }));

    expect(screen.getByRole("button", { name: /Запуск/i })).toBeDisabled();
  });
});

describe("router access roles", () => {
  it("employee can access chat section with router test", async () => {
    const { canAccessSection, NAV_SECTIONS } = await import("@/types/auth");
    const chat = NAV_SECTIONS.find((s) => s.id === "chat")!;
    expect(canAccessSection("employee", chat)).toBe(true);
  });

  it("methodologist cannot access agent builder", async () => {
    const { canAccessSection, NAV_SECTIONS } = await import("@/types/auth");
    const builder = NAV_SECTIONS.find((s) => s.id === "agent-builder")!;
    expect(canAccessSection("methodologist", builder)).toBe(false);
  });
});
