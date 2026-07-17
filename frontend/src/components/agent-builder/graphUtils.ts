import type { Edge, Node } from "reactflow";

import type { GraphConfig, GraphEdge, GraphNode, ValidationIssue } from "@/types/graph";

export interface AgentNodeData {
  graphNode: GraphNode;
  issues: ValidationIssue[];
}

export function graphToFlow(graph: GraphConfig, issues: ValidationIssue[] = []): {
  nodes: Node<AgentNodeData>[];
  edges: Edge[];
} {
  const nodeIssues = groupIssuesByNode(issues);
  const edgeIssues = groupIssuesByEdge(issues);

  const nodes: Node<AgentNodeData>[] = graph.nodes.map((n) => ({
    id: n.id,
    type: "agentNode",
    position: { x: n.position.x, y: n.position.y },
    data: {
      graphNode: n,
      issues: nodeIssues[n.id] ?? [],
    },
  }));

  const edges: Edge[] = graph.edges.map((e) => ({
    id: e.id,
    source: e.source,
    target: e.target,
    label: e.label || e.condition || undefined,
    animated: e.enabled,
    style: e.is_error_route ? { stroke: "#ef4444" } : undefined,
    data: { graphEdge: e, issues: edgeIssues[e.id] ?? [] },
  }));

  return { nodes, edges };
}

export function flowToGraph(
  graph: GraphConfig,
  nodes: Node<AgentNodeData>[],
  edges: Edge[]
): GraphConfig {
  const nodeMap = new Map(nodes.map((n) => [n.id, n]));
  const updatedNodes: GraphNode[] = graph.nodes.map((gn) => {
    const flowNode = nodeMap.get(gn.id);
    if (!flowNode) return gn;
    return {
      ...gn,
      position: { x: flowNode.position.x, y: flowNode.position.y },
    };
  });

  for (const flowNode of nodes) {
    if (!updatedNodes.find((n) => n.id === flowNode.id)) {
      updatedNodes.push(flowNode.data.graphNode);
    }
  }

  const edgeMap = new Map(edges.map((e) => [e.id, e]));
  const updatedEdges: GraphEdge[] = graph.edges
    .filter((ge) => edgeMap.has(ge.id))
    .map((ge) => {
      const fe = edgeMap.get(ge.id)!;
      return {
        ...ge,
        source: fe.source,
        target: fe.target,
      };
    });

  for (const fe of edges) {
    if (!updatedEdges.find((e) => e.id === fe.id)) {
      updatedEdges.push({
        id: fe.id,
        source: fe.source,
        target: fe.target,
        label: typeof fe.label === "string" ? fe.label : "",
        condition: "",
        priority: 0,
        enabled: true,
        is_error_route: false,
      });
    }
  }

  return { ...graph, nodes: updatedNodes, edges: updatedEdges };
}

export function groupIssuesByNode(issues: ValidationIssue[]): Record<string, ValidationIssue[]> {
  const map: Record<string, ValidationIssue[]> = {};
  for (const issue of issues) {
    if (issue.node_id) {
      map[issue.node_id] = map[issue.node_id] ?? [];
      map[issue.node_id].push(issue);
    }
  }
  return map;
}

export function groupIssuesByEdge(issues: ValidationIssue[]): Record<string, ValidationIssue[]> {
  const map: Record<string, ValidationIssue[]> = {};
  for (const issue of issues) {
    if (issue.edge_id) {
      map[issue.edge_id] = map[issue.edge_id] ?? [];
      map[issue.edge_id].push(issue);
    }
  }
  return map;
}

export function serializeGraph(graph: GraphConfig): string {
  return JSON.stringify(graph);
}
