from __future__ import annotations

from collections import defaultdict, deque
from pathlib import Path

from app.core.config import get_config
from app.core.paths import get_project_root, get_prompts_dir
from app.graph.condition_validator import validate_condition_syntax
from app.graph.models import (
    EXECUTABLE_NODE_TYPES,
    GraphConfig,
    GraphEdge,
    GraphNode,
    NodeType,
    PROTECTED_NODE_TYPES,
    ValidationIssue,
    ValidationResult,
)

REQUIRED_DEFAULT_NODE_IDS = {
    "start",
    "router",
    "retrieval",
    "answer",
    "citation",
    "quality",
    "employee_answer",
    "create_methodologist_task",
    "knowledge",
    "end",
}


def validate_graph(graph: GraphConfig, project_root: Path | None = None) -> ValidationResult:
    root = project_root or get_project_root()
    errors: list[ValidationIssue] = []
    warnings: list[ValidationIssue] = []

    node_map: dict[str, GraphNode] = {}
    edge_map: dict[str, GraphEdge] = {}

    # --- ID uniqueness ---
    for node in graph.nodes:
        if node.id in node_map:
            errors.append(
                ValidationIssue(
                    level="error",
                    code="duplicate_node_id",
                    message=f"Дублирующийся ID узла: {node.id}",
                    node_id=node.id,
                )
            )
        node_map[node.id] = node

    for edge in graph.edges:
        if edge.id in edge_map:
            errors.append(
                ValidationIssue(
                    level="error",
                    code="duplicate_edge_id",
                    message=f"Дублирующийся ID связи: {edge.id}",
                    edge_id=edge.id,
                )
            )
        edge_map[edge.id] = edge

    start_nodes = [n for n in graph.nodes if n.type == NodeType.START]
    end_nodes = [n for n in graph.nodes if n.type == NodeType.END]

    if not start_nodes:
        errors.append(
            ValidationIssue(
                level="error",
                code="missing_start",
                message="Граф должен содержать узел START",
            )
        )
    elif len(start_nodes) > 1:
        errors.append(
            ValidationIssue(
                level="error",
                code="multiple_start",
                message="Граф должен содержать ровно один узел START",
            )
        )

    if not end_nodes:
        errors.append(
            ValidationIssue(
                level="error",
                code="missing_end",
                message="Граф должен содержать минимум один узел END",
            )
        )

    # --- Edge references ---
    seen_edge_keys: set[tuple[str, str, str]] = set()
    adjacency: dict[str, list[str]] = defaultdict(list)
    reverse_adjacency: dict[str, list[str]] = defaultdict(list)

    for edge in graph.edges:
        if edge.source not in node_map:
            errors.append(
                ValidationIssue(
                    level="error",
                    code="edge_source_missing",
                    message=f"Связь '{edge.id}': source '{edge.source}' не существует",
                    edge_id=edge.id,
                )
            )
        if edge.target not in node_map:
            errors.append(
                ValidationIssue(
                    level="error",
                    code="edge_target_missing",
                    message=f"Связь '{edge.id}': target '{edge.target}' не существует",
                    edge_id=edge.id,
                )
            )

        if edge.source in node_map and edge.target in node_map and edge.enabled:
            adjacency[edge.source].append(edge.target)
            reverse_adjacency[edge.target].append(edge.source)

        edge_key = (edge.source, edge.target, edge.condition.strip())
        if edge_key in seen_edge_keys:
            errors.append(
                ValidationIssue(
                    level="error",
                    code="duplicate_edge",
                    message=(
                        f"Дублирующаяся связь: {edge.source} -> {edge.target} "
                        f"(condition: '{edge.condition}')"
                    ),
                    edge_id=edge.id,
                )
            )
        seen_edge_keys.add(edge_key)

        if edge.condition.strip():
            valid, detail = validate_condition_syntax(edge.condition)
            if not valid:
                errors.append(
                    ValidationIssue(
                        level="error",
                        code="invalid_condition",
                        message=f"Связь '{edge.id}': {detail}",
                        edge_id=edge.id,
                    )
                )

    # --- START/END edge rules ---
    if start_nodes:
        start_id = start_nodes[0].id
        if reverse_adjacency.get(start_id):
            errors.append(
                ValidationIssue(
                    level="error",
                    code="start_has_incoming",
                    message="У узла START не должно быть входящих связей",
                    node_id=start_id,
                )
            )

    for end_node in end_nodes:
        if adjacency.get(end_node.id):
            errors.append(
                ValidationIssue(
                    level="error",
                    code="end_has_outgoing",
                    message=f"У узла END '{end_node.id}' не должно быть исходящих связей",
                    node_id=end_node.id,
                )
            )

    # --- Reachability ---
    if start_nodes and end_nodes and not errors:
        start_id = start_nodes[0].id
        reachable = _bfs_reachable(start_id, adjacency)
        end_ids = {n.id for n in end_nodes}

        if not reachable.intersection(end_ids):
            errors.append(
                ValidationIssue(
                    level="error",
                    code="end_unreachable",
                    message="END недостижим из START",
                )
            )

        for node in graph.nodes:
            if not node.enabled:
                continue
            if node.type in PROTECTED_NODE_TYPES:
                continue
            if node.id not in reachable:
                errors.append(
                    ValidationIssue(
                        level="error",
                        code="unreachable_node",
                        message=f"Активный узел '{node.id}' недостижим из START",
                        node_id=node.id,
                    )
                )

    # --- Cycles ---
    cycle_nodes = _find_cycle_nodes(adjacency, node_map.keys())
    if cycle_nodes:
        has_loop_limit = any(
            node_map[n].metadata.get("loop_limit") for n in cycle_nodes if n in node_map
        )
        if not has_loop_limit:
            errors.append(
                ValidationIssue(
                    level="error",
                    code="unbounded_cycle",
                    message=(
                        "Обнаружен цикл без loop_limit в metadata узлов: "
                        + ", ".join(sorted(cycle_nodes))
                    ),
                )
            )

    # --- Node field validation ---
    model_ids = get_config().get_model_ids()

    for node in graph.nodes:
        if node.type in PROTECTED_NODE_TYPES:
            continue

        if node.enabled and node.type in EXECUTABLE_NODE_TYPES and not node.handler.strip():
            errors.append(
                ValidationIssue(
                    level="error",
                    code="missing_handler",
                    message=f"У исполняемого узла '{node.id}' должен быть указан handler",
                    node_id=node.id,
                )
            )

        if node.prompt_file.strip():
            prompt_path = root / node.prompt_file
            if not prompt_path.exists():
                errors.append(
                    ValidationIssue(
                        level="error",
                        code="missing_prompt",
                        message=f"Файл промпта не найден: {node.prompt_file}",
                        node_id=node.id,
                    )
                )

        if node.model_id.strip() and node.model_id not in model_ids:
            errors.append(
                ValidationIssue(
                    level="error",
                    code="unknown_model",
                    message=f"Неизвестная модель '{node.model_id}' у узла '{node.id}'",
                    node_id=node.id,
                )
            )

        if node.temperature is not None and not (0.0 <= node.temperature <= 2.0):
            errors.append(
                ValidationIssue(
                    level="error",
                    code="invalid_temperature",
                    message=f"Temperature узла '{node.id}' должна быть от 0.0 до 2.0",
                    node_id=node.id,
                )
            )

        if node.timeout_seconds is not None and node.timeout_seconds <= 0:
            errors.append(
                ValidationIssue(
                    level="error",
                    code="invalid_timeout",
                    message=f"timeout_seconds узла '{node.id}' должен быть > 0",
                    node_id=node.id,
                )
            )

        if node.retries is not None and node.retries < 0:
            errors.append(
                ValidationIssue(
                    level="error",
                    code="invalid_retries",
                    message=f"retries узла '{node.id}' не может быть отрицательным",
                    node_id=node.id,
                )
            )

        if not node.enabled:
            warnings.append(
                ValidationIssue(
                    level="warning",
                    code="node_disabled",
                    message=f"Узел '{node.id}' отключён",
                    node_id=node.id,
                )
            )

    # --- Missing required default nodes warning ---
    present_ids = set(node_map.keys())
    missing_defaults = REQUIRED_DEFAULT_NODE_IDS - present_ids
    for node_id in sorted(missing_defaults):
        warnings.append(
            ValidationIssue(
                level="warning",
                code="missing_default_node",
                message=f"Отсутствует рекомендуемый узел: {node_id}",
                node_id=node_id,
            )
        )

    return ValidationResult(
        valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
    )


def validate_protected_nodes(original: GraphConfig, updated: GraphConfig) -> list[ValidationIssue]:
    """Проверить, что обязательные узлы START/END не удалены."""
    issues: list[ValidationIssue] = []
    original_protected = {n.id for n in original.nodes if n.type in PROTECTED_NODE_TYPES}
    updated_ids = {n.id for n in updated.nodes}

    for node_id in original_protected:
        if node_id not in updated_ids:
            issues.append(
                ValidationIssue(
                    level="error",
                    code="protected_node_deleted",
                    message=f"Нельзя удалить обязательный узел: {node_id}",
                    node_id=node_id,
                )
            )

    for orig in original.nodes:
        if orig.type not in PROTECTED_NODE_TYPES:
            continue
        updated_node = next((n for n in updated.nodes if n.id == orig.id), None)
        if updated_node and updated_node.type != orig.type:
            issues.append(
                ValidationIssue(
                    level="error",
                    code="protected_type_changed",
                    message=f"Нельзя менять type обязательного узла: {orig.id}",
                    node_id=orig.id,
                )
            )

    return issues


def _bfs_reachable(start: str, adjacency: dict[str, list[str]]) -> set[str]:
    visited: set[str] = set()
    queue: deque[str] = deque([start])
    while queue:
        current = queue.popleft()
        if current in visited:
            continue
        visited.add(current)
        for neighbor in adjacency.get(current, []):
            if neighbor not in visited:
                queue.append(neighbor)
    return visited


def _find_cycle_nodes(adjacency: dict[str, list[str]], node_ids) -> set[str]:
    WHITE, GRAY, BLACK = 0, 1, 2
    color = {n: WHITE for n in node_ids}
    cycle_nodes: set[str] = set()

    def dfs(node: str, path: list[str]) -> None:
        color[node] = GRAY
        path.append(node)
        for neighbor in adjacency.get(node, []):
            if neighbor not in color:
                continue
            if color[neighbor] == GRAY:
                idx = path.index(neighbor)
                cycle_nodes.update(path[idx:])
            elif color[neighbor] == WHITE:
                dfs(neighbor, path)
        path.pop()
        color[node] = BLACK

    for node_id in node_ids:
        if color.get(node_id) == WHITE:
            dfs(node_id, [])

    return cycle_nodes
