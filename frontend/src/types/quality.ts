export type QualityDecision =
  | "deliver_answer"
  | "ask_clarification"
  | "retry_retrieval"
  | "retry_answer"
  | "escalate_methodologist"
  | "unsupported"
  | "fail";

export type QualityStatus = "passed" | "passed_with_warnings" | "failed" | "insufficient_data";

export interface ScorecardItem {
  status: "pass" | "warning" | "fail";
  reason: string;
  weight: number;
  numeric_score?: number | null;
}

export interface QualityAgentOutput {
  decision: QualityDecision;
  quality_status: QualityStatus;
  scorecard: Record<string, ScorecardItem>;
  issues: Array<{ code: string; message: string; severity: string }>;
  retry_target: string | null;
  retry_reason: string | null;
  needs_methodologist: boolean;
  methodologist_group: string | null;
  clarification_question: string | null;
  user_message: string;
  warnings: string[];
}

export interface QualityRunResponse {
  result: QualityAgentOutput;
  run_id: string;
  duration_ms: number;
  model_id: string;
  prompt_version: string;
  mock_mode: boolean;
  timestamp: string;
}
