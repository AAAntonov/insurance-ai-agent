export type KnowledgeStatus = "draft" | "pending_review" | "active" | "archived" | "rejected";
export type KnowledgeType =
  | "expert_explanation"
  | "faq"
  | "rule"
  | "exception"
  | "temporary_rule"
  | "process_instruction";

export type RecommendedAction =
  | "create_new"
  | "update_existing"
  | "merge_with_existing"
  | "reject"
  | "needs_review";

export interface DuplicateCandidate {
  knowledge_id: string;
  title: string;
  score: number;
  reason: string;
  version: string;
  status: string;
}

export interface KnowledgeItem {
  id: string;
  title: string;
  text: string;
  short_summary: string;
  insurance_types: string[];
  topic: string;
  knowledge_type: KnowledgeType;
  source_task_id?: string | null;
  source_question_id?: string | null;
  version: string;
  status: KnowledgeStatus;
  effective_from?: string | null;
  effective_to?: string | null;
  author_id?: string | null;
  approved_by?: string | null;
  created_at: string;
  updated_at: string;
  approved_at?: string | null;
  tags: string[];
  confidence?: number | null;
  metadata?: Record<string, unknown>;
}

export interface KnowledgeAgentOutput {
  candidate_title: string;
  candidate_text: string;
  short_summary: string;
  insurance_types: string[];
  topic: string;
  knowledge_type: KnowledgeType;
  duplicate_candidates: DuplicateCandidate[];
  recommended_action: RecommendedAction;
  target_knowledge_id?: string | null;
  warnings: string[];
  confidence: number;
}

export interface DraftFromTaskResponse {
  knowledge: KnowledgeItem;
  agent_output: KnowledgeAgentOutput;
}
