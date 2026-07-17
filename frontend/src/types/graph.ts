export type NodeType =
  | "start"
  | "end"
  | "llm_agent"
  | "retrieval_agent"
  | "condition"
  | "action"
  | "human_task"
  | "response"
  | "knowledge_agent";

export interface NodePosition {
  x: number;
  y: number;
}

export interface GraphNode {
  id: string;
  name: string;
  type: NodeType;
  description: string;
  enabled: boolean;
  handler: string;
  prompt_file: string;
  model_id: string;
  temperature: number | null;
  timeout_seconds: number | null;
  retries: number | null;
  tools: string[];
  input_schema: Record<string, unknown>;
  output_schema: Record<string, unknown>;
  position: NodePosition;
  metadata: Record<string, unknown>;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  label: string;
  condition: string;
  priority: number;
  enabled: boolean;
  is_error_route: boolean;
}

export interface GraphConfig {
  name: string;
  version: string;
  description: string;
  updated_at?: string | null;
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export interface ValidationIssue {
  level: "error" | "warning";
  code: string;
  message: string;
  node_id?: string | null;
  edge_id?: string | null;
}

export interface ValidationResult {
  valid: boolean;
  errors: ValidationIssue[];
  warnings: ValidationIssue[];
}

export interface GraphVersionInfo {
  version_id: string;
  created_at: string;
  created_by: string;
  description: string;
  filename: string;
}

export interface SaveGraphResponse {
  message: string;
  graph: GraphConfig;
  warnings: ValidationIssue[];
}

export const NODE_TYPE_LABELS: Record<NodeType, string> = {
  start: "START",
  end: "END",
  llm_agent: "LLM Agent",
  retrieval_agent: "Retrieval Agent",
  condition: "Condition",
  action: "Action",
  human_task: "Human Task",
  response: "Response",
  knowledge_agent: "Knowledge Agent",
};

export const LIBRARY_NODE_TYPES: NodeType[] = [
  "llm_agent",
  "retrieval_agent",
  "condition",
  "action",
  "human_task",
  "response",
  "knowledge_agent",
];

export const PROTECTED_NODE_TYPES: NodeType[] = ["start", "end"];

export function createDefaultNode(type: NodeType, index: number): GraphNode {
  const id = `${type}_${Date.now()}_${index}`;
  return {
    id,
    name: NODE_TYPE_LABELS[type],
    type,
    description: "",
    enabled: true,
    handler: type === "llm_agent" || type === "retrieval_agent" || type === "knowledge_agent" ? id : "",
    prompt_file: "",
    model_id: "",
    temperature: null,
    timeout_seconds: null,
    retries: null,
    tools: [],
    input_schema: {},
    output_schema: {},
    position: { x: 100 + index * 40, y: 100 + index * 40 },
    metadata: {},
  };
}
