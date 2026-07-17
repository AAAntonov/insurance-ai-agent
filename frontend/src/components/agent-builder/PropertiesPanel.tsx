import type { GraphConfig, GraphEdge, GraphNode, NodeType, ValidationIssue } from "@/types/graph";
import { NODE_TYPE_LABELS, PROTECTED_NODE_TYPES } from "@/types/graph";

interface PropertiesPanelProps {
  graph: GraphConfig;
  selectedNodeId: string | null;
  selectedEdgeId: string | null;
  validationIssues: ValidationIssue[];
  onUpdateNode: (nodeId: string, patch: Partial<GraphNode>) => void;
  onUpdateEdge: (edgeId: string, patch: Partial<GraphEdge>) => void;
  onDeleteNode: (nodeId: string) => void;
  onDeleteEdge: (edgeId: string) => void;
}

function Field({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <label className="block text-xs font-medium text-gray-600">
      {label}
      <div className="mt-1">{children}</div>
    </label>
  );
}

export function PropertiesPanel({
  graph,
  selectedNodeId,
  selectedEdgeId,
  validationIssues,
  onUpdateNode,
  onUpdateEdge,
  onDeleteNode,
  onDeleteEdge,
}: PropertiesPanelProps) {
  const selectedNode = graph.nodes.find((n) => n.id === selectedNodeId) ?? null;
  const selectedEdge = graph.edges.find((e) => e.id === selectedEdgeId) ?? null;
  const isProtected = selectedNode
    ? PROTECTED_NODE_TYPES.includes(selectedNode.type)
    : false;

  const nodeIssues = validationIssues.filter((i) => i.node_id === selectedNodeId);
  const edgeIssues = validationIssues.filter((i) => i.edge_id === selectedEdgeId);

  if (!selectedNode && !selectedEdge) {
    return (
      <div className="flex h-full items-center justify-center border-l bg-white p-4">
        <p className="text-sm text-gray-500">Выберите узел или связь</p>
      </div>
    );
  }

  if (selectedEdge) {
    return (
      <div className="flex h-full flex-col overflow-y-auto border-l bg-white">
        <div className="border-b px-4 py-3">
          <h2 className="text-sm font-semibold">Связь</h2>
          <p className="text-xs text-gray-500">{selectedEdge.id}</p>
        </div>
        <div className="space-y-3 p-4">
          {edgeIssues.map((issue) => (
            <div
              key={`${issue.code}-${issue.message}`}
              className={`rounded px-2 py-1 text-xs ${
                issue.level === "error"
                  ? "bg-red-50 text-red-700"
                  : "bg-amber-50 text-amber-700"
              }`}
            >
              {issue.message}
            </div>
          ))}
          <Field label="ID">
            <input
              className="w-full rounded border px-2 py-1 text-sm"
              value={selectedEdge.id}
              disabled
            />
          </Field>
          <Field label="Source">
            <input
              className="w-full rounded border px-2 py-1 text-sm"
              value={selectedEdge.source}
              disabled
            />
          </Field>
          <Field label="Target">
            <input
              className="w-full rounded border px-2 py-1 text-sm"
              value={selectedEdge.target}
              disabled
            />
          </Field>
          <Field label="Label">
            <input
              className="w-full rounded border px-2 py-1 text-sm"
              value={selectedEdge.label}
              onChange={(e) => onUpdateEdge(selectedEdge.id, { label: e.target.value })}
            />
          </Field>
          <Field label="Condition">
            <input
              className="w-full rounded border px-2 py-1 text-sm font-mono"
              value={selectedEdge.condition}
              placeholder='state.route == "employee_answer"'
              onChange={(e) => onUpdateEdge(selectedEdge.id, { condition: e.target.value })}
            />
          </Field>
          <Field label="Priority">
            <input
              type="number"
              className="w-full rounded border px-2 py-1 text-sm"
              value={selectedEdge.priority}
              onChange={(e) =>
                onUpdateEdge(selectedEdge.id, { priority: Number(e.target.value) })
              }
            />
          </Field>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={selectedEdge.enabled}
              onChange={(e) => onUpdateEdge(selectedEdge.id, { enabled: e.target.checked })}
            />
            Enabled
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={selectedEdge.is_error_route}
              onChange={(e) =>
                onUpdateEdge(selectedEdge.id, { is_error_route: e.target.checked })
              }
            />
            Error route
          </label>
          <button
            type="button"
            onClick={() => onDeleteEdge(selectedEdge.id)}
            className="w-full rounded border border-red-300 px-3 py-2 text-sm text-red-600 hover:bg-red-50"
          >
            Удалить связь
          </button>
        </div>
      </div>
    );
  }

  if (!selectedNode) return null;

  const showModelFields = ["llm_agent", "retrieval_agent", "knowledge_agent"].includes(
    selectedNode.type
  );
  const showHandler = !PROTECTED_NODE_TYPES.includes(selectedNode.type) &&
    selectedNode.type !== "response" &&
    selectedNode.type !== "human_task";

  return (
    <div className="flex h-full flex-col overflow-y-auto border-l bg-white">
      <div className="border-b px-4 py-3">
        <h2 className="text-sm font-semibold">Узел</h2>
        <p className="text-xs text-gray-500">{NODE_TYPE_LABELS[selectedNode.type]}</p>
      </div>
      <div className="space-y-3 p-4">
        {nodeIssues.map((issue) => (
          <div
            key={`${issue.code}-${issue.message}`}
            className={`rounded px-2 py-1 text-xs ${
              issue.level === "error" ? "bg-red-50 text-red-700" : "bg-amber-50 text-amber-700"
            }`}
          >
            {issue.message}
          </div>
        ))}
        <Field label="ID">
          <input className="w-full rounded border px-2 py-1 text-sm" value={selectedNode.id} disabled />
        </Field>
        <Field label="Name">
          <input
            className="w-full rounded border px-2 py-1 text-sm"
            value={selectedNode.name}
            onChange={(e) => onUpdateNode(selectedNode.id, { name: e.target.value })}
          />
        </Field>
        <Field label="Type">
          <input
            className="w-full rounded border px-2 py-1 text-sm"
            value={selectedNode.type}
            disabled={isProtected}
            onChange={(e) =>
              onUpdateNode(selectedNode.id, { type: e.target.value as NodeType })
            }
          />
        </Field>
        <Field label="Description">
          <textarea
            className="w-full rounded border px-2 py-1 text-sm"
            rows={2}
            value={selectedNode.description}
            onChange={(e) => onUpdateNode(selectedNode.id, { description: e.target.value })}
          />
        </Field>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={selectedNode.enabled}
            onChange={(e) => onUpdateNode(selectedNode.id, { enabled: e.target.checked })}
          />
          Enabled
        </label>
        {showHandler && (
          <Field label="Handler">
            <input
              className="w-full rounded border px-2 py-1 text-sm"
              value={selectedNode.handler}
              onChange={(e) => onUpdateNode(selectedNode.id, { handler: e.target.value })}
            />
          </Field>
        )}
        {showModelFields && (
          <>
            <Field label="Prompt file">
              <input
                className="w-full rounded border px-2 py-1 text-sm"
                value={selectedNode.prompt_file}
                onChange={(e) => onUpdateNode(selectedNode.id, { prompt_file: e.target.value })}
              />
            </Field>
            <Field label="Model ID">
              <input
                className="w-full rounded border px-2 py-1 text-sm"
                value={selectedNode.model_id}
                onChange={(e) => onUpdateNode(selectedNode.id, { model_id: e.target.value })}
              />
            </Field>
            <Field label="Temperature">
              <input
                type="number"
                step="0.1"
                className="w-full rounded border px-2 py-1 text-sm"
                value={selectedNode.temperature ?? ""}
                onChange={(e) =>
                  onUpdateNode(selectedNode.id, {
                    temperature: e.target.value ? Number(e.target.value) : null,
                  })
                }
              />
            </Field>
            <Field label="Timeout (sec)">
              <input
                type="number"
                className="w-full rounded border px-2 py-1 text-sm"
                value={selectedNode.timeout_seconds ?? ""}
                onChange={(e) =>
                  onUpdateNode(selectedNode.id, {
                    timeout_seconds: e.target.value ? Number(e.target.value) : null,
                  })
                }
              />
            </Field>
            <Field label="Retries">
              <input
                type="number"
                className="w-full rounded border px-2 py-1 text-sm"
                value={selectedNode.retries ?? ""}
                onChange={(e) =>
                  onUpdateNode(selectedNode.id, {
                    retries: e.target.value ? Number(e.target.value) : null,
                  })
                }
              />
            </Field>
          </>
        )}
        {!isProtected && (
          <button
            type="button"
            onClick={() => onDeleteNode(selectedNode.id)}
            className="w-full rounded border border-red-300 px-3 py-2 text-sm text-red-600 hover:bg-red-50"
          >
            Удалить узел
          </button>
        )}
      </div>
    </div>
  );
}
