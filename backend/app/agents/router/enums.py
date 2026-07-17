from enum import StrEnum


class RouteType(StrEnum):
    RETRIEVAL = "retrieval"
    METHODOLOGIST = "methodologist"
    CLARIFICATION = "clarification"
    UNSUPPORTED = "unsupported"


class RoutingConfidence(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
