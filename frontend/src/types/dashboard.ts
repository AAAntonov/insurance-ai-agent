export interface DashboardFilter {
  date_from?: string;
  date_to?: string;
  insurance_type?: string;
  topic?: string;
  methodologist_group?: string;
  methodologist_id?: string;
  run_status?: string;
  task_status?: string;
  answer_type?: string;
  graph_version?: string;
}

export interface DashboardSummary {
  total_requests: number;
  unique_employees: number;
  completed_runs: number;
  successful_automatic_answers: number;
  escalated_to_methodologist: number;
  unsupported: number;
  clarification: number;
  failed: number;
  positive_ratings: number;
  negative_ratings: number;
  positive_rating_ratio: number | null;
  automatic_answer_ratio: number | null;
  avg_full_response_time_ms: number | null;
  median_full_response_time_ms: number | null;
  avg_methodologist_response_time_ms: number | null;
  open_tasks: number;
  overdue_tasks: number;
  active_knowledge_count: number;
  active_documents_count: number;
  new_knowledge_in_period: number;
}

export interface TimeSeriesPoint {
  period: string;
  value: number;
  label?: string | null;
}

export interface AgentMetric {
  agent_id: string;
  total_runs: number;
  successful: number;
  failed: number;
  avg_duration_ms: number | null;
  p50_duration_ms: number | null;
  p95_duration_ms: number | null;
  mock_runs: number;
  real_runs: number;
  retries: number;
  error_types: Record<string, number>;
  participation_in_runs: number;
}

export interface QualityMetrics {
  deliver_answer: number;
  retry_retrieval: number;
  retry_answer: number;
  escalate_methodologist: number;
  ask_clarification: number;
  unsupported: number;
  fail: number;
}

export interface ProblemTopic {
  topic: string;
  insurance_type: string | null;
  escalations: number;
  negative_feedback: number;
  insufficient_evidence: number;
  invalid_citation: number;
  retries: number;
  unanswered: number;
  score: number;
}

export interface FeedbackAnalytics {
  positive: number;
  negative: number;
  by_reason: Record<string, number>;
  by_insurance_type: Record<string, number>;
  negative_details: Array<Record<string, unknown>>;
}

export interface CacheStatus {
  exists: boolean;
  generated_at: string | null;
  schema_version: string | null;
  filter_key: string | null;
  source_mtimes: Record<string, number>;
}

export interface DashboardMeta {
  generated_at: string;
  cache_hit: boolean;
  schema_version: string;
  warnings: Array<{ source: string; skipped_count: number; message: string }>;
  role_scope: string;
}
