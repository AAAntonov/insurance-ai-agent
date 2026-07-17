import { useCallback, useEffect, useState } from "react";

import * as knowledgeApi from "@/api/knowledge";
import type { KnowledgeItem } from "@/types/knowledge";

export function KnowledgeBasePanel() {
  const [items, setItems] = useState<KnowledgeItem[]>([]);
  const [selected, setSelected] = useState<KnowledgeItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState("");
  const [search, setSearch] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string> = {};
      if (statusFilter) params.status = statusFilter;
      if (search.trim()) params.search = search.trim();
      const data = await knowledgeApi.fetchKnowledge(params);
      setItems(data.items);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка");
    } finally {
      setLoading(false);
    }
  }, [statusFilter, search]);

  useEffect(() => {
    load();
  }, [load]);

  const openItem = async (item: KnowledgeItem) => {
    try {
      const full = await knowledgeApi.fetchKnowledgeItem(item.id);
      setSelected(full);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка");
    }
  };

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <div className="rounded-lg border bg-white p-4 shadow-sm">
        <h3 className="text-sm font-semibold">База знаний</h3>
        <div className="mt-3 flex gap-2">
          <select className="rounded border px-2 py-1 text-xs" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">Все</option>
            <option value="draft">draft</option>
            <option value="active">active</option>
            <option value="archived">archived</option>
          </select>
          <input className="flex-1 rounded border px-2 py-1 text-xs" placeholder="Поиск" value={search} onChange={(e) => setSearch(e.target.value)} />
          <button type="button" onClick={load} className="rounded border px-2 py-1 text-xs">Обновить</button>
        </div>
        {loading && <p className="mt-2 text-xs text-gray-500">Загрузка...</p>}
        {error && <p className="mt-2 text-xs text-red-600">{error}</p>}
        {!loading && items.length === 0 && <p className="mt-2 text-xs text-gray-500">Записей нет</p>}
        <ul className="mt-3 max-h-96 space-y-2 overflow-y-auto">
          {items.map((item) => (
            <li key={item.id}>
              <button type="button" onClick={() => openItem(item)} className="w-full rounded border p-2 text-left text-xs hover:bg-gray-50">
                <div className="font-medium">{item.title}</div>
                <div className="text-gray-500">{item.status} · v{item.version} · {item.insurance_types.join(", ")}</div>
              </button>
            </li>
          ))}
        </ul>
      </div>
      {selected ? (
        <KnowledgeCard item={selected} onUpdated={load} />
      ) : (
        <div className="rounded-lg border bg-white p-4 text-xs text-gray-500">Выберите запись</div>
      )}
    </div>
  );
}

function KnowledgeCard({ item, onUpdated }: { item: KnowledgeItem; onUpdated: () => void }) {
  const [title, setTitle] = useState(item.title);
  const [text, setText] = useState(item.text);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = async (fn: () => Promise<unknown>) => {
    setLoading(true);
    setError(null);
    try {
      await fn();
      onUpdated();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка");
    } finally {
      setLoading(false);
    }
  };

  const duplicates = (item.metadata?.duplicate_candidates as Array<{ title: string; score: number }>) ?? [];

  return (
    <div className="rounded-lg border bg-white p-4 text-xs shadow-sm">
      <h3 className="font-semibold">{item.title}</h3>
      <p className="mt-1 text-gray-500">{item.status} · {item.knowledge_type} · v{item.version}</p>
      <p className="mt-2 whitespace-pre-wrap">{item.text}</p>
      {item.source_task_id && <p className="mt-2 text-gray-500">task: {item.source_task_id}</p>}
      {duplicates.length > 0 && (
        <div className="mt-2 rounded bg-amber-50 p-2">
          <p className="font-medium">Похожие знания:</p>
          {duplicates.map((d, i) => (
            <p key={i}>{d.title} ({d.score})</p>
          ))}
        </div>
      )}
      <p className="mt-1 text-gray-500">index: {String(item.metadata?.index_status ?? "—")}</p>
      {(item.status === "draft" || item.status === "pending_review") && (
        <div className="mt-3 space-y-2">
          <input className="w-full rounded border px-2 py-1" value={title} onChange={(e) => setTitle(e.target.value)} />
          <textarea className="w-full rounded border p-2" rows={4} value={text} onChange={(e) => setText(e.target.value)} />
        </div>
      )}
      <div className="mt-3 flex flex-wrap gap-2">
        {(item.status === "draft" || item.status === "pending_review") && (
          <button type="button" disabled={loading} onClick={() => run(() => knowledgeApi.updateKnowledge(item.id, { title, text }))} className="rounded border px-2 py-1 disabled:opacity-50">Сохранить</button>
        )}
        {(item.status === "draft" || item.status === "pending_review") && (
          <button type="button" disabled={loading} onClick={() => run(() => knowledgeApi.approveKnowledge(item.id))} className="rounded bg-green-600 px-2 py-1 text-white disabled:opacity-50">Approve</button>
        )}
        {item.status !== "archived" && item.status !== "rejected" && (
          <button type="button" disabled={loading} onClick={() => run(() => knowledgeApi.rejectKnowledge(item.id))} className="rounded border px-2 py-1 disabled:opacity-50">Reject</button>
        )}
        {item.status === "active" && (
          <>
            <button type="button" disabled={loading} onClick={() => run(() => knowledgeApi.archiveKnowledge(item.id))} className="rounded border px-2 py-1 disabled:opacity-50">Archive</button>
            <button type="button" disabled={loading} onClick={() => run(() => knowledgeApi.newKnowledgeVersion(item.id, text))} className="rounded border px-2 py-1 disabled:opacity-50">New version</button>
            <button type="button" disabled={loading} onClick={() => run(() => knowledgeApi.reindexKnowledge(item.id))} className="rounded border px-2 py-1 disabled:opacity-50">Reindex</button>
          </>
        )}
      </div>
      {error && <p className="mt-2 text-red-600">{error}</p>}
    </div>
  );
}
