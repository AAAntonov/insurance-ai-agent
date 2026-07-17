import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";

import { DashboardPanel } from "@/components/dashboard/DashboardPanel";
import * as dashboardApi from "@/api/dashboard";

vi.mock("@/context/AuthContext", () => ({
  useAuth: () => ({ user: { role: "admin", id: "admin-001", name: "Admin", insurance_types: [] } }),
}));

vi.mock("recharts", () => ({
  ResponsiveContainer: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  LineChart: ({ children }: { children: React.ReactNode }) => <div data-testid="line-chart">{children}</div>,
  BarChart: ({ children }: { children: React.ReactNode }) => <div data-testid="bar-chart">{children}</div>,
  PieChart: ({ children }: { children: React.ReactNode }) => <div data-testid="pie-chart">{children}</div>,
  Pie: () => null,
  Cell: () => null,
  Line: () => null,
  Bar: () => null,
  XAxis: () => null,
  YAxis: () => null,
  CartesianGrid: () => null,
  Tooltip: () => null,
  Legend: () => null,
}));

const summary = {
  total_requests: 10,
  unique_employees: 2,
  completed_runs: 5,
  successful_automatic_answers: 3,
  escalated_to_methodologist: 2,
  unsupported: 0,
  clarification: 1,
  failed: 0,
  positive_ratings: 4,
  negative_ratings: 1,
  positive_rating_ratio: 0.8,
  automatic_answer_ratio: 0.6,
  avg_full_response_time_ms: 1000,
  median_full_response_time_ms: 900,
  avg_methodologist_response_time_ms: 5000,
  open_tasks: 2,
  overdue_tasks: 1,
  active_knowledge_count: 3,
  active_documents_count: 4,
  new_knowledge_in_period: 1,
};

describe("DashboardPanel", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    vi.mocked(dashboardApi.fetchSummary).mockResolvedValue(summary);
    vi.mocked(dashboardApi.fetchTimeseries).mockResolvedValue({ requests: [{ period: "2026-07-16", value: 3 }] });
    vi.mocked(dashboardApi.fetchAgents).mockResolvedValue([{ agent_id: "router", total_runs: 5, successful: 5, failed: 0, avg_duration_ms: 10, p50_duration_ms: 10, p95_duration_ms: 20, mock_runs: 5, real_runs: 0, retries: 0, error_types: {}, participation_in_runs: 1 }]);
    vi.mocked(dashboardApi.fetchQuality).mockResolvedValue({ quality: { deliver_answer: 3, retry_retrieval: 1, retry_answer: 0, escalate_methodologist: 2, ask_clarification: 1, unsupported: 0, fail: 0 } });
    vi.mocked(dashboardApi.fetchFeedbackAnalytics).mockResolvedValue({ positive: 4, negative: 1, by_reason: { incomplete: 1 }, by_insurance_type: { osago: 1 }, negative_details: [] });
    vi.mocked(dashboardApi.fetchProblemTopics).mockResolvedValue([{ topic: "сроки", insurance_type: "osago", escalations: 2, negative_feedback: 1, insufficient_evidence: 0, invalid_citation: 0, retries: 0, unanswered: 0, score: 7 }]);
    vi.mocked(dashboardApi.fetchCacheStatus).mockResolvedValue({ exists: true, generated_at: "2026-01-01", schema_version: "1.0", filter_key: "abc", source_mtimes: {} });
  });

  it("renders KPI cards", async () => {
    render(<DashboardPanel />);
    await waitFor(() => {
      expect(screen.getByText("Запросов")).toBeInTheDocument();
      expect(screen.getByText("10")).toBeInTheDocument();
    });
  });

  it("renders charts", async () => {
    render(<DashboardPanel />);
    await waitFor(() => {
      expect(screen.getByTestId("line-chart")).toBeInTheDocument();
      expect(screen.getByTestId("bar-chart")).toBeInTheDocument();
    });
  });

  it("shows problem topics table", async () => {
    render(<DashboardPanel />);
    await waitFor(() => {
      expect(screen.getByText("сроки")).toBeInTheDocument();
    });
  });

  it("shows empty state on error", async () => {
    vi.mocked(dashboardApi.fetchSummary).mockRejectedValue(new Error("fail"));
    render(<DashboardPanel />);
    await waitFor(() => {
      expect(screen.getByText(/fail/)).toBeInTheDocument();
    });
  });
});
