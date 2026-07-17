export type CitationValidationStatus = "valid" | "partially_valid" | "invalid";

export interface ValidatedCitationItem {
  citation_id: string;
  validation_status: CitationValidationStatus;
  issues: string[];
  citation: Record<string, unknown>;
  display_label: string;
}

export interface EnrichedCitationDisplay {
  citation_id: string;
  source_type: "document" | "knowledge";
  title: string;
  version: string;
  page: number | null;
  section: string | null;
  article: string | null;
  paragraph: string | null;
  quoted_fragment: string;
  file_path: string | null;
  author_id: string | null;
  validation_status: CitationValidationStatus;
  display_label: string;
}

export interface CitationAgentOutput {
  validation_status: CitationValidationStatus;
  insurance_type: string;
  validated_citations: ValidatedCitationItem[];
  claim_validations: Array<{
    claim_id: string;
    status: string;
    source_ids: string[];
    issues?: string[];
  }>;
  enriched_citations: EnrichedCitationDisplay[];
  verified_citations_count: number;
  partial_citations_count: number;
  invalid_citations_count: number;
  needs_methodologist: boolean;
  warnings: string[];
  summary: string;
}

export interface CitationRunResponse {
  result: CitationAgentOutput;
  run_id: string;
  duration_ms: number;
  model_id: string;
  prompt_version: string;
  mock_mode: boolean;
  timestamp: string;
}
