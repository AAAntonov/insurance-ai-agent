export interface RetrievalSource {
  source_id: string;
  source_type: "document" | "knowledge";
  title: string;
  document_id: string | null;
  knowledge_id: string | null;
  insurance_type: string;
  section: string | null;
  article: string | null;
  paragraph: string | null;
  page: number | null;
  text: string;
  score: number;
  version: string;
  effective_from: string | null;
  effective_to: string | null;
  status: string;
  file_path: string | null;
  metadata: Record<string, unknown>;
}

export interface RetrievalAgentOutput {
  query: string;
  insurance_type: string;
  sources: RetrievalSource[];
  total_candidates: number;
  returned_count: number;
  search_mode: "semantic" | "keyword" | "hybrid";
  sufficient_evidence: boolean;
  evidence_summary: string;
  warnings: string[];
}

export interface RetrievalRunResponse {
  result: RetrievalAgentOutput;
  run_id: string;
  duration_ms: number;
  index_version: string | null;
  search_mode: string;
  timestamp: string;
  mock_mode: boolean;
}

export interface IndexStatus {
  index_version: string | null;
  indexed_at: string | null;
  document_count: number;
  knowledge_count: number;
  chunk_count: number;
  errors: string[];
  index_exists: boolean;
  mock_mode: boolean;
}

export type RetrievalSearchResult = RetrievalAgentOutput;
