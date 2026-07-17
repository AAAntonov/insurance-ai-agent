interface GraphToolbarProps {
  graphName: string;
  isDirty: boolean;
  saving: boolean;
  statusMessage: string | null;
  onSave: () => void;
  onRevert: () => void;
  onValidate: () => void;
  onCreateVersion: () => void;
  onAutoLayout: () => void;
}

export function GraphToolbar({
  graphName,
  isDirty,
  saving,
  statusMessage,
  onSave,
  onRevert,
  onValidate,
  onCreateVersion,
  onAutoLayout,
}: GraphToolbarProps) {
  return (
    <div className="flex items-center justify-between border-b bg-white px-4 py-2">
      <div>
        <h1 className="text-sm font-semibold text-gray-900">{graphName}</h1>
        <p className="text-xs text-gray-500">
          {isDirty ? "Есть несохранённые изменения" : "Все изменения сохранены"}
          {statusMessage && <span className="ml-2 text-blue-600">{statusMessage}</span>}
        </p>
      </div>
      <div className="flex gap-2">
        <button
          type="button"
          onClick={onAutoLayout}
          className="rounded border px-3 py-1.5 text-xs hover:bg-gray-50"
        >
          Автоматически расположить
        </button>
        <button
          type="button"
          onClick={onValidate}
          className="rounded border px-3 py-1.5 text-xs hover:bg-gray-50"
        >
          Проверить граф
        </button>
        <button
          type="button"
          onClick={onCreateVersion}
          className="rounded border px-3 py-1.5 text-xs hover:bg-gray-50"
        >
          Создать версию
        </button>
        <button
          type="button"
          onClick={onRevert}
          disabled={!isDirty}
          className="rounded border px-3 py-1.5 text-xs hover:bg-gray-50 disabled:opacity-40"
        >
          Отменить изменения
        </button>
        <button
          type="button"
          onClick={onSave}
          disabled={saving || !isDirty}
          className="rounded bg-blue-600 px-3 py-1.5 text-xs text-white hover:bg-blue-700 disabled:opacity-40"
        >
          {saving ? "Сохранение..." : "Сохранить"}
        </button>
      </div>
    </div>
  );
}
