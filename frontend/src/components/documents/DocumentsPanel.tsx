import { useCallback, useEffect, useState } from "react";

import { archiveDocument, fetchDocuments, reindexDocument, uploadDocument, type DocumentRecord } from "@/api/documents";

const INSURANCE_TYPES = [
  { id: "osago", label: "ОСАГО" },
  { id: "kasko", label: "КАСКО" },
  { id: "dms", label: "ДМС" },
];

export function DocumentsPanel() {
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [title, setTitle] = useState("");
  const [insuranceType, setInsuranceType] = useState("osago");
  const [file, setFile] = useState<File | null>(null);
  const [filterType, setFilterType] = useState("");
  const [message, setMessage] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setDocuments(await fetchDocuments(filterType ? { insurance_type: filterType } : undefined));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка загрузки");
    } finally {
      setLoading(false);
    }
  }, [filterType]);

  useEffect(() => {
    load();
  }, [load]);

  const handleUpload = async () => {
    if (!file || !title.trim()) return;
    if (!window.confirm("Загрузить документ и создать запись в базе?")) return;
    setUploading(true);
    setMessage(null);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("title", title.trim());
      form.append("insurance_type", insuranceType);
      form.append("version", "1.0");
      await uploadDocument(form);
      setTitle("");
      setFile(null);
      setMessage("Документ загружен");
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка загрузки");
    } finally {
      setUploading(false);
    }
  };

  const handleArchive = async (id: string) => {
    if (!window.confirm("Архивировать документ?")) return;
    await archiveDocument(id);
    await load();
  };

  const handleReindex = async (id: string) => {
    setMessage(null);
    try {
      const result = await reindexDocument(id);
      setMessage(`Индексация: ${result.chunk_count ?? "OK"} фрагментов`);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка индексации");
    }
  };

  return (
    <div className="space-y-6">
      <div className="rounded-lg border bg-white p-4">
        <h3 className="font-medium text-gray-900">Загрузка документа</h3>
        <p className="mt-1 text-sm text-gray-500">PDF, DOCX, MD, TXT — до 20 МБ</p>
        <div className="mt-4 grid gap-3 md:grid-cols-2">
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Название документа"
            className="rounded border px-3 py-2 text-sm"
          />
          <select
            value={insuranceType}
            onChange={(e) => setInsuranceType(e.target.value)}
            className="rounded border px-3 py-2 text-sm"
          >
            {INSURANCE_TYPES.map((t) => (
              <option key={t.id} value={t.id}>{t.label}</option>
            ))}
          </select>
          <input
            type="file"
            accept=".pdf,.docx,.md,.txt"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            className="text-sm"
          />
          <button
            type="button"
            onClick={handleUpload}
            disabled={uploading || !file || !title.trim()}
            className="rounded bg-blue-600 px-4 py-2 text-sm text-white disabled:opacity-50"
          >
            {uploading ? "Загрузка..." : "Загрузить"}
          </button>
        </div>
      </div>

      <div className="flex items-center gap-3">
        <label className="text-sm text-gray-600">Фильтр:</label>
        <select
          value={filterType}
          onChange={(e) => setFilterType(e.target.value)}
          className="rounded border px-2 py-1 text-sm"
        >
          <option value="">Все</option>
          {INSURANCE_TYPES.map((t) => (
            <option key={t.id} value={t.id}>{t.label}</option>
          ))}
        </select>
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}
      {message && <p className="text-sm text-green-700">{message}</p>}

      {loading ? (
        <p className="text-sm text-gray-500">Загрузка...</p>
      ) : documents.length === 0 ? (
        <p className="text-sm text-gray-500">Документов пока нет</p>
      ) : (
        <div className="overflow-hidden rounded-lg border bg-white">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 text-left">
              <tr>
                <th className="p-3">Название</th>
                <th className="p-3">Тип</th>
                <th className="p-3">Версия</th>
                <th className="p-3">Статус</th>
                <th className="p-3">Индекс</th>
                <th className="p-3"></th>
              </tr>
            </thead>
            <tbody>
              {documents.map((doc) => (
                <tr key={doc.id} className="border-t">
                  <td className="p-3">{doc.title}</td>
                  <td className="p-3">{doc.insurance_types.join(", ")}</td>
                  <td className="p-3">{doc.version}</td>
                  <td className="p-3">{doc.status}</td>
                  <td className="p-3">{doc.indexed_at ? "Да" : "Нет"}</td>
                  <td className="p-3 space-x-2">
                    <button type="button" className="text-blue-600" onClick={() => handleReindex(doc.id)}>
                      Индекс
                    </button>
                    {doc.status === "active" && (
                      <button type="button" className="text-red-600" onClick={() => handleArchive(doc.id)}>
                        Архив
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
