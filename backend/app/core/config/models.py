from pathlib import Path

from pydantic import BaseModel, Field


class AppInfoConfig(BaseModel):
    name: str
    version: str
    debug: bool


class BackendConfig(BaseModel):
    host: str
    port: int
    url: str


class FrontendConfig(BaseModel):
    url: str


class PathsConfig(BaseModel):
    data: str
    logs: str
    prompts: str
    graphs: str
    documents: str
    knowledge: str
    indexes: str
    config: str


class AppYamlConfig(BaseModel):
    app: AppInfoConfig
    backend: BackendConfig
    frontend: FrontendConfig
    paths: PathsConfig


class ModelDefinition(BaseModel):
    provider: str
    api_key_env: str
    max_tokens: int = Field(gt=0)
    openrouter_model: str | None = None


class ModelDefaults(BaseModel):
    temperature: float = Field(ge=0.0, le=2.0)
    timeout_seconds: int = Field(gt=0)
    max_retries: int = Field(ge=0)


class ModelsYamlConfig(BaseModel):
    default_model: str
    models: dict[str, ModelDefinition]
    defaults: ModelDefaults


class InsuranceTypeConfig(BaseModel):
    id: str
    name: str
    documents_subdir: str
    knowledge_subdir: str | None = None


class InsuranceTypesYamlConfig(BaseModel):
    insurance_types: list[InsuranceTypeConfig]


class MethodologistGroupConfig(BaseModel):
    id: str
    name: str
    insurance_types: list[str]


class MethodologistGroupsYamlConfig(BaseModel):
    groups: list[MethodologistGroupConfig]


class AgentConfig(BaseModel):
    model: str
    enabled: bool
    prompt: str


class AgentsYamlConfig(BaseModel):
    agents: dict[str, AgentConfig]


class VectorIndexConfig(BaseModel):
    engine: str
    index_dir: str


class RagConfig(BaseModel):
    chunk_size: int = Field(gt=0)
    chunk_overlap: int = Field(ge=0)
    top_k: int = Field(gt=0)
    score_threshold: float = Field(ge=0.0, le=1.0)
    max_documents: int = Field(gt=0)
    max_chunks_per_document: int = Field(gt=0, default=100)
    default_search_mode: str = "hybrid"
    max_results_default: int = Field(gt=0, default=5)


class EmbeddingsConfig(BaseModel):
    provider: str
    model: str
    api_key_env: str
    dimensions: int = Field(gt=0)
    timeout_seconds: int = Field(gt=0, default=30)


class HybridSearchConfig(BaseModel):
    semantic_weight: float = Field(ge=0.0, le=1.0)
    keyword_weight: float = Field(ge=0.0, le=1.0)


class EvidenceConfig(BaseModel):
    min_sources: int = Field(ge=0)
    min_score: float = Field(ge=0.0, le=1.0)
    require_active: bool = True


class QueryExpansionConfig(BaseModel):
    enabled: bool = False


class AnswerConfig(BaseModel):
    max_sources: int = Field(gt=0, default=10)
    max_conversation_context_chars: int = Field(gt=0, default=4000)
    max_source_text_chars: int = Field(gt=0, default=3000)
    max_quoted_fragment_length: int = Field(gt=0, default=500)


class CitationConfig(BaseModel):
    require_fragment_match: bool = True
    require_metadata_match: bool = False
    min_valid_citations_for_valid: int = Field(ge=1, default=1)


class QualityThresholdsConfig(BaseModel):
    min_pass_score: float = Field(ge=0.0, le=1.0, default=0.7)
    partial_citation_escalate: bool = False


class QualityScorecardWeightsConfig(BaseModel):
    routing_correctness: float = Field(ge=0.0, default=0.15)
    evidence_sufficiency: float = Field(ge=0.0, default=0.15)
    answer_relevance: float = Field(ge=0.0, default=0.15)
    answer_completeness: float = Field(ge=0.0, default=0.10)
    citation_validity: float = Field(ge=0.0, default=0.20)
    source_freshness: float = Field(ge=0.0, default=0.10)
    consistency: float = Field(ge=0.0, default=0.10)
    safety: float = Field(ge=0.0, default=0.05)


class QualitySettingsConfig(BaseModel):
    max_retrieval_attempts: int = Field(ge=1, default=2)
    max_answer_attempts: int = Field(ge=1, default=2)
    max_citation_attempts: int = Field(ge=1, default=2)
    allow_partial_citations: bool = True
    escalate_on_archived_source: bool = True
    require_all_claims_supported: bool = False
    fallback_methodologist_group: str = "osago_team"
    thresholds: QualityThresholdsConfig = Field(default_factory=QualityThresholdsConfig)
    scorecard_weights: QualityScorecardWeightsConfig = Field(
        default_factory=QualityScorecardWeightsConfig
    )


class QualityYamlConfig(BaseModel):
    quality: QualitySettingsConfig


class TasksSettingsConfig(BaseModel):
    default_priority: str = "normal"
    allow_methodologist_close: bool = True
    sla_hours: dict[str, int] = Field(
        default_factory=lambda: {"low": 72, "normal": 24, "high": 8, "critical": 2}
    )


class TasksYamlConfig(BaseModel):
    tasks: TasksSettingsConfig


class KnowledgeSettingsConfig(BaseModel):
    duplicate_threshold: float = 0.55
    merge_threshold: float = 0.80
    update_threshold: float = 0.65
    auto_create_draft: bool = False
    default_knowledge_type: str = "expert_explanation"
    default_confidence: float = 0.85


class KnowledgeYamlConfig(BaseModel):
    knowledge: KnowledgeSettingsConfig


class StorageYamlConfig(BaseModel):
    vector_index: VectorIndexConfig
    embeddings: EmbeddingsConfig
    rag: RagConfig
    hybrid_search: HybridSearchConfig
    evidence: EvidenceConfig
    query_expansion: QueryExpansionConfig = Field(default_factory=lambda: QueryExpansionConfig())
    answer: AnswerConfig = Field(default_factory=lambda: AnswerConfig())
    citation: CitationConfig = Field(default_factory=lambda: CitationConfig())


class ResolvedPaths(BaseModel):
    data: Path
    logs: Path
    prompts: Path
    graphs: Path
    documents: Path
    knowledge: Path
    indexes: Path
    config: Path


class ConfigSummary(BaseModel):
    app: AppInfoConfig
    backend: BackendConfig
    frontend: FrontendConfig
    paths: dict[str, str]
    default_model: str
    available_models: list[str]
    model_defaults: ModelDefaults
    agents: dict[str, AgentConfig]
    insurance_types: list[InsuranceTypeConfig]
    methodologist_groups: list[MethodologistGroupConfig]
    vector_index: VectorIndexConfig
    rag: RagConfig
    embeddings: EmbeddingsConfig | None = None
    hybrid_search: HybridSearchConfig | None = None
    evidence: EvidenceConfig | None = None
    secrets_configured: dict[str, bool]
