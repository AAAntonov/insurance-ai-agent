export type RunStatus =
  | "created"
  | "running"
  | "waiting_for_clarification"
  | "waiting_for_methodologist"
  | "completed"
  | "unsupported"
  | "failed"
  | "cancelled";

export interface RunPublic {
  run_id: string;
  status: RunStatus;
  current_stage: string | null;
  user_message: string | null;
  final_answer: string | null;
  citations: Array<Record<string, unknown>>;
  task_id: string | null;
  clarification_question: string | null;
  started_at: string;
  updated_at: string;
  completed_at: string | null;
  question_id: string | null;
}

export interface RunDebug extends RunPublic {
  thread_id: string;
  current_node: string | null;
  route: string | null;
  graph_version: string | null;
  graph_hash: string | null;
  warnings: string[];
  errors: string[];
  node_history: string[];
  attempt_counters: Record<string, number>;
  quality_decision: string | null;
  insurance_type: string | null;
}

export interface NodeEvent {
  event_id: string;
  run_id: string;
  thread_id: string;
  node_id: string;
  node_type: string;
  started_at: string;
  finished_at: string;
  duration_ms: number;
  status: string;
  input_summary: Record<string, unknown>;
  output_summary: Record<string, unknown>;
  route_selected: string | null;
  attempt_number: number | null;
  error_type: string | null;
  warnings: string[];
}

export interface CreateRunRequest {
  question: string;
  conversation_context?: Array<{ role: string; content: string }>;
  question_id?: string;
  graph_version?: string;
  metadata?: Record<string, unknown>;
  idempotency_key?: string;
}

export interface ResumeRunRequest {
  clarification_response?: string;
  task_id?: string;
  idempotency_key?: string;
}

export const STAGE_LABELS: Record<string, string> = {
  router: "Маршрутизация",
  retrieval: "Поиск источников",
  answer: "Формирование ответа",
  citation: "Проверка ссылок",
  quality: "Проверка качества",
  employee_answer: "Ответ сотруднику",
  clarification_wait: "Ожидание уточнения",
  create_methodologist_task: "Эскалация методологу",
  human_wait: "Ожидание методолога",
  methodologist_response: "Ответ методолога",
  knowledge: "База знаний",
  unsupported_response: "Неподдерживаемый запрос",
  failure_response: "Ошибка",
};
