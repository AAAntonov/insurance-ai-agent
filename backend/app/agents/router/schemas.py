from pydantic import BaseModel, Field

from app.agents.router.enums import RouteType, RoutingConfidence


class RouterAgentInput(BaseModel):
    question_id: str | None = None
    user_id: str
    question: str = Field(min_length=1)
    conversation_context: str = ""
    available_insurance_types: list[str] = Field(default_factory=list)
    available_methodologist_groups: list[dict[str, str | list[str]]] = Field(
        default_factory=list
    )


class RouterLLMOutput(BaseModel):
    """Структурированный ответ модели до пост-обработки."""

    insurance_type: str | None = None
    topic: str = ""
    route: RouteType
    methodologist_group: str | None = None
    requires_documents: bool = False
    routing_confidence: RoutingConfidence
    reasoning_summary: str
    clarification_question: str | None = None
    warnings: list[str] = Field(default_factory=list)


class RouterAgentOutput(BaseModel):
    insurance_type: str | None = None
    topic: str
    route: RouteType
    methodologist_group: str | None = None
    requires_documents: bool
    routing_confidence: RoutingConfidence
    reasoning_summary: str
    clarification_question: str | None = None
    warnings: list[str] = Field(default_factory=list)


class RouterRunRequest(BaseModel):
    question: str = Field(min_length=1)
    conversation_context: str = ""
    question_id: str | None = None


class RouterRunResponse(BaseModel):
    result: RouterAgentOutput
    run_id: str
    duration_ms: int
    model_id: str
    prompt_version: str
    mock_mode: bool
    timestamp: str


class RouterConfigResponse(BaseModel):
    agent_id: str = "router"
    enabled: bool
    model_id: str
    prompt_file: str
    prompt_version: str
    temperature: float
    timeout_seconds: int
    max_retries: int
    mock_mode: bool
    available_insurance_types: list[dict[str, str]]
    available_methodologist_groups: list[dict[str, str | list[str]]]
