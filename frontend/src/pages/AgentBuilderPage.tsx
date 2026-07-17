import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import ReactFlow, {
  Background,
  Controls,
  MiniMap,
  addEdge,
  useEdgesState,
  useNodesState,
  type Connection,
  type Edge,
  type Node,
} from "reactflow";
import "reactflow/dist/style.css";

import {
  createGraphVersion,
  fetchActiveGraph,
  saveActiveGraph,
  validateGraph,
} from "@/api/graphs";
import { AgentNode } from "@/components/agent-builder/AgentNode";
import { GraphRunPanel } from "@/components/agent-builder/GraphRunPanel";
import { GraphToolbar } from "@/components/agent-builder/GraphToolbar";
import { applyLayoutToFlowNodes } from "@/components/agent-builder/layoutUtils";
import { NodeLibrary } from "@/components/agent-builder/NodeLibrary";
import { PropertiesPanel } from "@/components/agent-builder/PropertiesPanel";
import {
  flowToGraph,
  graphToFlow,
  serializeGraph,
  type AgentNodeData,
} from "@/components/agent-builder/graphUtils";
import {
  createDefaultNode,
  type GraphConfig,
  type GraphEdge,
  type GraphNode,
  type NodeType,
  type ValidationIssue,
} from "@/types/graph";

const nodeTypes = { agentNode: AgentNode };

export function AgentBuilderPage() {
  const [graph, setGraph] = useState<GraphConfig | null>(null);
  const [savedSnapshot, setSavedSnapshot] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [validationIssues, setValidationIssues] = useState<ValidationIssue[]>([]);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [selectedEdgeId, setSelectedEdgeId] = useState<string | null>(null);

  const [nodes, setNodes, onNodesChange] = useNodesState<AgentNodeData>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState([]);

  const nodeIdCounter = useRef(0);

  const isDirty = useMemo(() => {
    if (!graph) return false;
    const current = flowToGraph(graph, nodes, edges);
    return serializeGraph(current) !== savedSnapshot;
  }, [graph, nodes, edges, savedSnapshot]);

  const loadGraph = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const data = await fetchActiveGraph();
      setGraph(data);
      setSavedSnapshot(serializeGraph(data));
      const { nodes: flowNodes, edges: flowEdges } = graphToFlow(data);
      setNodes(flowNodes);
      setEdges(flowEdges);
      setValidationIssues([]);
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : "Ошибка загрузки графа");
    } finally {
      setLoading(false);
    }
  }, [setNodes, setEdges]);

  useEffect(() => {
    loadGraph();
  }, [loadGraph]);

  useEffect(() => {
    const handler = (e: BeforeUnloadEvent) => {
      if (isDirty) {
        e.preventDefault();
      }
    };
    window.addEventListener("beforeunload", handler);
    return () => window.removeEventListener("beforeunload", handler);
  }, [isDirty]);

  const syncGraphFromFlow = useCallback((): GraphConfig | null => {
    if (!graph) return null;
    return flowToGraph(graph, nodes, edges);
  }, [graph, nodes, edges]);

  const applyGraphState = useCallback(
    (updated: GraphConfig, issues: ValidationIssue[] = validationIssues) => {
      setGraph(updated);
      const { nodes: flowNodes, edges: flowEdges } = graphToFlow(updated, issues);
      setNodes(flowNodes);
      setEdges(flowEdges);
    },
    [setNodes, setEdges, validationIssues]
  );

  const onConnect = useCallback(
    (connection: Connection) => {
      if (!connection.source || !connection.target || !graph) return;
      const edgeId = `edge_${Date.now()}`;
      const graphEdge: GraphEdge = {
        id: edgeId,
        source: connection.source,
        target: connection.target,
        label: "",
        condition: "",
        priority: 0,
        enabled: true,
        is_error_route: false,
      };
      const newEdge: Edge = {
        id: edgeId,
        source: connection.source,
        target: connection.target,
        data: { graphEdge, issues: [] },
      };
      setEdges((eds) => {
        const updatedEdges = addEdge(newEdge, eds);
        setGraph(flowToGraph(graph, nodes, updatedEdges));
        return updatedEdges;
      });
    },
    [graph, nodes, setEdges]
  );

  const handleAddNode = (type: NodeType) => {
    if (!graph) return;
    nodeIdCounter.current += 1;
    const newNode = createDefaultNode(type, nodeIdCounter.current);
    const updated: GraphConfig = {
      ...graph,
      nodes: [...graph.nodes, newNode],
    };
    applyGraphState(updated);
    setSelectedNodeId(newNode.id);
    setSelectedEdgeId(null);
  };

  const handleUpdateNode = (nodeId: string, patch: Partial<GraphNode>) => {
    if (!graph) return;
    const updated: GraphConfig = {
      ...graph,
      nodes: graph.nodes.map((n) => (n.id === nodeId ? { ...n, ...patch } : n)),
    };
    applyGraphState(updated);
  };

  const handleUpdateEdge = (edgeId: string, patch: Partial<GraphEdge>) => {
    if (!graph) return;
    const updated: GraphConfig = {
      ...graph,
      edges: graph.edges.map((e) => (e.id === edgeId ? { ...e, ...patch } : e)),
    };
    applyGraphState(updated);
  };

  const handleDeleteNode = (nodeId: string) => {
    if (!graph) return;
    const updated: GraphConfig = {
      ...graph,
      nodes: graph.nodes.filter((n) => n.id !== nodeId),
      edges: graph.edges.filter((e) => e.source !== nodeId && e.target !== nodeId),
    };
    applyGraphState(updated);
    setSelectedNodeId(null);
  };

  const handleDeleteEdge = (edgeId: string) => {
    if (!graph) return;
    const updated: GraphConfig = {
      ...graph,
      edges: graph.edges.filter((e) => e.id !== edgeId),
    };
    applyGraphState(updated);
    setSelectedEdgeId(null);
  };

  const handleSave = async () => {
    const current = syncGraphFromFlow();
    if (!current) return;
    setSaving(true);
    setStatusMessage(null);
    try {
      const result = await saveActiveGraph(current);
      setSavedSnapshot(serializeGraph(result.graph));
      setGraph(result.graph);
      setValidationIssues(result.warnings);
      applyGraphState(result.graph, result.warnings);
      setStatusMessage("Сохранено");
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Ошибка сохранения";
      setStatusMessage(msg);
      try {
        const parsed = JSON.parse(msg);
        if (parsed.errors) {
          setValidationIssues([...parsed.errors, ...(parsed.warnings ?? [])]);
        }
      } catch {
        /* not json */
      }
    } finally {
      setSaving(false);
    }
  };

  const handleRevert = () => {
    if (!savedSnapshot) return;
    const restored = JSON.parse(savedSnapshot) as GraphConfig;
    setGraph(restored);
    applyGraphState(restored, []);
    setValidationIssues([]);
    setStatusMessage("Изменения отменены");
  };

  const handleValidate = async () => {
    const current = syncGraphFromFlow();
    if (!current) return;
    try {
      const result = await validateGraph(current);
      setValidationIssues([...result.errors, ...result.warnings]);
      applyGraphState(current, [...result.errors, ...result.warnings]);
      setStatusMessage(result.valid ? "Граф валиден" : `Ошибок: ${result.errors.length}`);
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Ошибка валидации");
    }
  };

  const handleCreateVersion = async () => {
    const description = window.prompt("Описание версии:", "") ?? "";
    try {
      const version = await createGraphVersion(description);
      setStatusMessage(`Версия создана: ${version.version_id}`);
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Ошибка создания версии");
    }
  };

  const handleAutoLayout = () => {
    const layoutedNodes = applyLayoutToFlowNodes(nodes, edges, "LR");
    setNodes(layoutedNodes);
    if (graph) {
      const updated = flowToGraph(
        graph,
        layoutedNodes,
        edges
      );
      setGraph(updated);
    }
  };

  const onNodeClick = (_: React.MouseEvent, node: Node<AgentNodeData>) => {
    setSelectedNodeId(node.id);
    setSelectedEdgeId(null);
  };

  const onEdgeClick = (_: React.MouseEvent, edge: Edge) => {
    setSelectedEdgeId(edge.id);
    setSelectedNodeId(null);
  };

  const onNodesDelete = (deleted: Node[]) => {
    for (const node of deleted) {
      handleDeleteNode(node.id);
    }
  };

  const onEdgesDelete = (deleted: Edge[]) => {
    for (const edge of deleted) {
      handleDeleteEdge(edge.id);
    }
  };

  if (loading) {
    return (
      <div className="flex h-full items-center justify-center">
        <p className="text-gray-500">Загрузка графа...</p>
      </div>
    );
  }

  if (loadError) {
    return (
      <div className="flex h-full items-center justify-center">
        <div className="rounded border border-red-200 bg-red-50 p-6 text-center">
          <p className="text-red-700">{loadError}</p>
          <button
            type="button"
            onClick={loadGraph}
            className="mt-3 rounded border px-4 py-2 text-sm"
          >
            Повторить
          </button>
        </div>
      </div>
    );
  }

  if (!graph) return null;

  const currentGraph = syncGraphFromFlow() ?? graph;

  return (
    <div className="flex h-[calc(100vh-120px)] flex-col">
      <GraphToolbar
        graphName={graph.name}
        isDirty={isDirty}
        saving={saving}
        statusMessage={statusMessage}
        onSave={handleSave}
        onRevert={handleRevert}
        onValidate={handleValidate}
        onCreateVersion={handleCreateVersion}
        onAutoLayout={handleAutoLayout}
      />

      {(validationIssues.length > 0) && (
        <div className="max-h-24 overflow-y-auto border-b bg-gray-50 px-4 py-2">
          {validationIssues.map((issue, idx) => (
            <div
              key={`${issue.code}-${idx}`}
              className={`text-xs ${
                issue.level === "error" ? "text-red-600" : "text-amber-600"
              }`}
            >
              [{issue.level}] {issue.message}
            </div>
          ))}
        </div>
      )}

      <div className="flex flex-1 overflow-hidden">
        <div className="w-48 shrink-0">
          <NodeLibrary onAddNode={handleAddNode} />
        </div>

        <div className="flex-1">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            onConnect={onConnect}
            onNodeClick={onNodeClick}
            onEdgeClick={onEdgeClick}
            onNodesDelete={onNodesDelete}
            onEdgesDelete={onEdgesDelete}
            nodeTypes={nodeTypes}
            fitView
            deleteKeyCode={["Delete", "Backspace"]}
          >
            <Background />
            <Controls />
            <MiniMap />
          </ReactFlow>
        </div>

        <div className="w-72 shrink-0">
          <PropertiesPanel
            graph={currentGraph}
            selectedNodeId={selectedNodeId}
            selectedEdgeId={selectedEdgeId}
            validationIssues={validationIssues}
            onUpdateNode={handleUpdateNode}
            onUpdateEdge={handleUpdateEdge}
            onDeleteNode={handleDeleteNode}
            onDeleteEdge={handleDeleteEdge}
          />
        </div>
      </div>
    </div>
  );
}
