export type TaskStatus =
  | "new"
  | "assigned"
  | "in_progress"
  | "waiting_for_clarification"
  | "answered"
  | "closed"
  | "cancelled";

export type TaskPriority = "low" | "normal" | "high" | "critical";

export interface MethodologistSource {
  source_id?: string | null;
  source_type: string;
  title: string;
  document_id?: string | null;
  page?: string | null;
  article?: string | null;
  paragraph?: string | null;
  version?: string | null;
  manual?: boolean;
}

export interface MethodologistAnswer {
  answer: string;
  short_answer: string;
  sources: MethodologistSource[];
  expert_comment?: string | null;
  is_expert_opinion: boolean;
  requires_knowledge_update: boolean;
  knowledge_candidate_title?: string | null;
  knowledge_candidate_summary?: string | null;
  used_source_ids: string[];
  draft: boolean;
  submitted_at?: string | null;
}

export interface SlaStatus {
  due_at: string | null;
  status: "on_time" | "due_soon" | "overdue";
  hours_remaining?: number | null;
}

export interface Task {
  id: string;
  question_id: string;
  created_at: string;
  updated_at: string;
  created_by: string;
  insurance_type: string;
  topic: string;
  methodologist_group: string;
  assigned_to: string | null;
  priority: TaskPriority;
  status: TaskStatus;
  escalation_reason: string;
  quality_decision: string;
  quality_status: string;
  question: string;
  router_summary: string;
  retrieval_summary: string;
  answer_summary: string;
  citation_summary: string;
  ai_answer: string;
  source_ids: string[];
  employee_id: string;
  methodologist_answer: MethodologistAnswer | null;
  clarification_question?: string | null;
  clarification_response?: string | null;
  sla_status?: SlaStatus;
}

export interface TaskListResponse {
  tasks: Task[];
  total: number;
  counts: Record<string, number>;
}

export interface QuestionRecord {
  id: string;
  user_id: string;
  question: string;
  created_at: string;
  insurance_type?: string;
  topic?: string;
  task_status?: string;
  task_id?: string;
  quality_decision?: string;
  clarification_question?: string;
  final_answer?: string;
  final_short_answer?: string;
  final_sources?: MethodologistSource[];
  answer?: string;
  short_answer?: string;
}

export interface FinalAnswerResponse {
  source: "methodologist" | "ai" | null;
  answer: string | null;
  short_answer: string | null;
  sources: unknown[];
  answered_by?: string;
  answered_at?: string;
  task_id?: string;
}
