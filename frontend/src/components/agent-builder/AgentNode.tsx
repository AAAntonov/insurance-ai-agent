import { memo } from "react";
import { Handle, Position, type NodeProps } from "reactflow";

import type { AgentNodeData } from "@/components/agent-builder/graphUtils";
import { NODE_TYPE_LABELS } from "@/types/graph";
import { cn } from "@/lib/utils";

function AgentNodeComponent({ data, selected }: NodeProps<AgentNodeData>) {
  const node = data.graphNode;
  const hasError = data.issues.some((i) => i.level === "error");
  const hasWarning = data.issues.some((i) => i.level === "warning");

  return (
    <div
      className={cn(
        "min-w-[180px] rounded-lg border-2 bg-white px-3 py-2 shadow-sm",
        selected ? "border-blue-500" : "border-gray-200",
        hasError && "border-red-500",
        !hasError && hasWarning && "border-amber-400",
        !node.enabled && "opacity-60"
      )}
    >
      {node.type !== "start" && (
        <Handle type="target" position={Position.Left} className="!bg-gray-400" />
      )}
      <div className="text-[10px] uppercase tracking-wide text-gray-400">
        {NODE_TYPE_LABELS[node.type]}
      </div>
      <div className="font-medium text-sm text-gray-900">{node.name}</div>
      {node.model_id && (
        <div className="text-xs text-gray-500">{node.model_id}</div>
      )}
      <div className="mt-1 flex gap-1">
        <span
          className={cn(
            "rounded px-1 text-[10px]",
            node.enabled ? "bg-green-100 text-green-700" : "bg-gray-100 text-gray-500"
          )}
        >
          {node.enabled ? "enabled" : "disabled"}
        </span>
        {hasError && (
          <span className="rounded bg-red-100 px-1 text-[10px] text-red-700">error</span>
        )}
        {!hasError && hasWarning && (
          <span className="rounded bg-amber-100 px-1 text-[10px] text-amber-700">warn</span>
        )}
      </div>
      {node.type !== "end" && (
        <Handle type="source" position={Position.Right} className="!bg-gray-400" />
      )}
    </div>
  );
}

export const AgentNode = memo(AgentNodeComponent);
