export type AnswerStatus =
  | "answered"
  | "insufficient_evidence"
  | "clarification_required"
  | "failed";

export interface Citation {
  citation_id: string;
  source_id: string;
  source_type: "document" | "knowledge";
  title: string;
  document_id: string | null;
  knowledge_id: string | null;
  page: number | null;
  section: string | null;
  article: string | null;
  paragraph: string | null;
  version: string;
  effective_from: string | null;
  effective_to: string | null;
  quoted_fragment: string;
  claim_ids: string[];
}

export interface UnsupportedClaim {
  claim: string;
  reason: string;
  severity: "low" | "medium" | "high";
}

export interface AnswerAgentOutput {
  answer: string;
  short_answer: string;
  status: AnswerStatus;
  insurance_type: string;
  topic: string;
  citations: Citation[];
  used_source_ids: string[];
  unsupported_claims: UnsupportedClaim[];
  assumptions: string[];
  needs_methodologist: boolean;
  follow_up_question: string | null;
  warnings: string[];
}

export interface AnswerRunResponse {
  result: AnswerAgentOutput;
  run_id: string;
  duration_ms: number;
  model_id: string;
  prompt_version: string;
  mock_mode: boolean;
  timestamp: string;
}

export interface AnswerPreviewResponse {
  router_result: Record<string, unknown>;
  retrieval_result: Record<string, unknown> | null;
  answer_result: Record<string, unknown> | null;
  router_run_id: string;
  retrieval_run_id: string | null;
  answer_run_id: string | null;
  duration_ms: number;
  timestamp: string;
  preview_status: string;
  message: string | null;
}
