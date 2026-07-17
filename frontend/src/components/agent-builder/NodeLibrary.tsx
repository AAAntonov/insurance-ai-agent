import { LIBRARY_NODE_TYPES, NODE_TYPE_LABELS, type NodeType } from "@/types/graph";

interface NodeLibraryProps {
  onAddNode: (type: NodeType) => void;
}

export function NodeLibrary({ onAddNode }: NodeLibraryProps) {
  return (
    <div className="flex h-full flex-col border-r bg-white">
      <div className="border-b px-4 py-3">
        <h2 className="text-sm font-semibold text-gray-900">Библиотека узлов</h2>
        <p className="text-xs text-gray-500">Добавьте узел на граф</p>
      </div>
      <ul className="flex-1 space-y-1 overflow-y-auto p-3">
        {LIBRARY_NODE_TYPES.map((type) => (
          <li key={type}>
            <button
              type="button"
              onClick={() => onAddNode(type)}
              className="w-full rounded-md border border-gray-200 px-3 py-2 text-left text-sm hover:border-blue-300 hover:bg-blue-50"
            >
              {NODE_TYPE_LABELS[type]}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
