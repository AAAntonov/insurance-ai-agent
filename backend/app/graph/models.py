from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class NodeType(StrEnum):
    START = "start"
    END = "end"
    LLM_AGENT = "llm_agent"
    RETRIEVAL_AGENT = "retrieval_agent"
    CONDITION = "condition"
    ACTION = "action"
    HUMAN_TASK = "human_task"
    RESPONSE = "response"
    KNOWLEDGE_AGENT = "knowledge_agent"


EXECUTABLE_NODE_TYPES = {
    NodeType.LLM_AGENT,
    NodeType.RETRIEVAL_AGENT,
    NodeType.KNOWLEDGE_AGENT,
    NodeType.ACTION,
    NodeType.CONDITION,
}

PROTECTED_NODE_TYPES = {NodeType.START, NodeType.END}


class NodePosition(BaseModel):
    x: float = 0
    y: float = 0


class GraphNode(BaseModel):
    id: str
    name: str
    type: NodeType
    description: str = ""
    enabled: bool = True
    handler: str = ""
    prompt_file: str = ""
    model_id: str = ""
    temperature: float | None = None
    timeout_seconds: int | None = None
    retries: int | None = None
    tools: list[str] = Field(default_factory=list)
    input_schema: dict[str, Any] = Field(default_factory=dict)
    output_schema: dict[str, Any] = Field(default_factory=dict)
    position: NodePosition = Field(default_factory=NodePosition)
    metadata: dict[str, Any] = Field(default_factory=dict)


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    label: str = ""
    condition: str = ""
    priority: int = 0
    enabled: bool = True
    is_error_route: bool = False


class GraphConfig(BaseModel):
    name: str
    version: str = "1.0"
    description: str = ""
    updated_at: str | None = None
    nodes: list[GraphNode]
    edges: list[GraphEdge]


class ValidationIssue(BaseModel):
    level: str  # "error" | "warning"
    code: str
    message: str
    node_id: str | None = None
    edge_id: str | None = None


class ValidationResult(BaseModel):
    valid: bool
    errors: list[ValidationIssue] = Field(default_factory=list)
    warnings: list[ValidationIssue] = Field(default_factory=list)


class GraphVersionInfo(BaseModel):
    version_id: str
    created_at: str
    created_by: str
    description: str
    filename: str


class GraphVersionDetail(GraphVersionInfo):
    graph: GraphConfig


class CreateVersionRequest(BaseModel):
    description: str = ""


class SaveGraphResponse(BaseModel):
    message: str
    graph: GraphConfig
    warnings: list[ValidationIssue] = Field(default_factory=list)
