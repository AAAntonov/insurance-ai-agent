import dagre from "@dagrejs/dagre";
import type { Edge, Node } from "reactflow";

import type { AgentNodeData } from "@/components/agent-builder/graphUtils";
import type { GraphConfig } from "@/types/graph";

const NODE_WIDTH = 200;
const NODE_HEIGHT = 80;

export function autoLayoutGraph(
  graph: GraphConfig,
  direction: "LR" | "TB" = "LR"
): GraphConfig {
  const g = new dagre.graphlib.Graph();
  g.setDefaultEdgeLabel(() => ({}));
  g.setGraph({ rankdir: direction, nodesep: 60, ranksep: 100 });

  for (const node of graph.nodes) {
    g.setNode(node.id, { width: NODE_WIDTH, height: NODE_HEIGHT });
  }
  for (const edge of graph.edges) {
    g.setEdge(edge.source, edge.target);
  }

  dagre.layout(g);

  const updatedNodes = graph.nodes.map((node) => {
    const layoutNode = g.node(node.id);
    if (!layoutNode) return node;
    return {
      ...node,
      position: {
        x: layoutNode.x - NODE_WIDTH / 2,
        y: layoutNode.y - NODE_HEIGHT / 2,
      },
    };
  });

  return { ...graph, nodes: updatedNodes };
}

export function applyLayoutToFlowNodes(
  nodes: Node<AgentNodeData>[],
  edges: Edge[],
  direction: "LR" | "TB" = "LR"
): Node<AgentNodeData>[] {
  const g = new dagre.graphlib.Graph();
  g.setDefaultEdgeLabel(() => ({}));
  g.setGraph({ rankdir: direction, nodesep: 60, ranksep: 100 });

  for (const node of nodes) {
    g.setNode(node.id, { width: NODE_WIDTH, height: NODE_HEIGHT });
  }
  for (const edge of edges) {
    g.setEdge(edge.source, edge.target);
  }

  dagre.layout(g);

  return nodes.map((node) => {
    const layoutNode = g.node(node.id);
    if (!layoutNode) return node;
    return {
      ...node,
      position: {
        x: layoutNode.x - NODE_WIDTH / 2,
        y: layoutNode.y - NODE_HEIGHT / 2,
      },
    };
  });
}
