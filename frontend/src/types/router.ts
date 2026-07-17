export type RouteType = "retrieval" | "methodologist" | "clarification" | "unsupported";
export type RoutingConfidence = "high" | "medium" | "low";

export interface RouterAgentOutput {
  insurance_type: string | null;
  topic: string;
  route: RouteType;
  methodologist_group: string | null;
  requires_documents: boolean;
  routing_confidence: RoutingConfidence;
  reasoning_summary: string;
  clarification_question: string | null;
  warnings: string[];
}

export interface RouterRunResponse {
  result: RouterAgentOutput;
  run_id: string;
  duration_ms: number;
  model_id: string;
  prompt_version: string;
  mock_mode: boolean;
  timestamp: string;
}

export interface RouterConfigResponse {
  agent_id: string;
  enabled: boolean;
  model_id: string;
  prompt_file: string;
  prompt_version: string;
  temperature: number;
  timeout_seconds: number;
  max_retries: number;
  mock_mode: boolean;
  available_insurance_types: Array<{ id: string; name: string }>;
  available_methodologist_groups: Array<{
    id: string;
    name: string;
    insurance_types: string[];
  }>;
}

export const ROUTE_LABELS: Record<RouteType, string> = {
  retrieval: "Retrieval (поиск документов)",
  methodologist: "Методолог",
  clarification: "Уточнение",
  unsupported: "Не поддерживается",
};
