import { useEffect, useState } from "react";

import {
  fetchIndexStatus,
  rebuildIndex,
  searchRetrieval,
  runRetrievalAgent,
} from "@/api/retrieval";
import type { IndexStatus, RetrievalRunResponse, RetrievalSearchResult } from "@/types/retrieval";

export function RetrievalAdminPanel() {
  const [status, setStatus] = useState<IndexStatus | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [insuranceType, setInsuranceType] = useState("osago");
  const [searchMode, setSearchMode] = useState("hybrid");
  const [maxResults, setMaxResults] = useState(5);
  const [results, setResults] = useState<RetrievalSearchResult | null>(null);

  const loadStatus = () => {
    fetchIndexStatus()
      .then(setStatus)
      .catch((e: Error) => setError(e.message));
  };

  useEffect(() => {
    loadStatus();
  }, []);

  const handleRebuild = async () => {
    setLoading(true);
    setError(null);
    try {
      await rebuildIndex();
      loadStatus();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка переиндексации");
    } finally {
      setLoading(false);
    }
  };

  const handleSearch = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await searchRetrieval({
        query,
        insurance_type: insuranceType,
        search_mode: searchMode as "hybrid" | "semantic" | "keyword",
        max_results: maxResults,
      });
      setResults(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка поиска");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="rounded-lg border bg-white p-4 shadow-sm">
      <h3 className="text-sm font-semibold">Retrieval / Индекс</h3>
      {status && (
        <div className="mt-2 text-xs text-gray-600">
          Версия: {status.index_version ?? "—"} · Чанков: {status.chunk_count} · Документов:{" "}
          {status.document_count} · Знаний: {status.knowledge_count}
          {status.mock_mode && (
            <span className="ml-2 rounded bg-amber-100 px-1 text-amber-800">mock</span>
          )}
        </div>
      )}
      <button
        type="button"
        onClick={handleRebuild}
        disabled={loading}
        className="mt-3 rounded border px-3 py-1.5 text-xs hover:bg-gray-50 disabled:opacity-50"
      >
        Полная переиндексация
      </button>
      <div className="mt-4 grid gap-2 md:grid-cols-4">
        <input
          className="rounded border px-2 py-1 text-sm md:col-span-2"
          placeholder="Тестовый запрос"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <select
          className="rounded border px-2 py-1 text-sm"
          value={insuranceType}
          onChange={(e) => setInsuranceType(e.target.value)}
        >
          <option value="osago">osago</option>
          <option value="kasko">kasko</option>
          <option value="dms">dms</option>
        </select>
        <select
          className="rounded border px-2 py-1 text-sm"
          value={searchMode}
          onChange={(e) => setSearchMode(e.target.value)}
        >
          <option value="hybrid">hybrid</option>
          <option value="semantic">semantic</option>
          <option value="keyword">keyword</option>
        </select>
      </div>
      <div className="mt-2 flex gap-2">
        <input
          type="number"
          className="w-24 rounded border px-2 py-1 text-sm"
          value={maxResults}
          onChange={(e) => setMaxResults(Number(e.target.value))}
        />
        <button
          type="button"
          disabled={loading || !query.trim()}
          onClick={handleSearch}
          className="rounded bg-blue-600 px-3 py-1.5 text-xs text-white disabled:opacity-50"
        >
          {loading ? "Поиск..." : "Поиск"}
        </button>
      </div>
      {error && <p className="mt-2 text-xs text-red-600">{error}</p>}
      {results && (
        <div className="mt-4 overflow-x-auto">
          <table className="min-w-full text-xs">
            <thead>
              <tr className="border-b text-left text-gray-500">
                <th className="p-2">Title</th>
                <th className="p-2">Type</th>
                <th className="p-2">Score</th>
                <th className="p-2">Page</th>
                <th className="p-2">Fragment</th>
              </tr>
            </thead>
            <tbody>
              {results.sources.map((s) => (
                <tr key={s.source_id} className="border-b">
                  <td className="p-2">{s.title}</td>
                  <td className="p-2">{s.source_type}</td>
                  <td className="p-2">{s.score}</td>
                  <td className="p-2">{s.page ?? "—"}</td>
                  <td className="max-w-xs truncate p-2">{s.text}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {results.sources.length === 0 && (
            <p className="p-2 text-gray-500">Результаты не найдены</p>
          )}
        </div>
      )}
    </div>
  );
}

export function RetrievalTestPanel() {
  const [question, setQuestion] = useState("");
  const [insuranceType, setInsuranceType] = useState("osago");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<RetrievalRunResponse | null>(null);

  const handleRun = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await runRetrievalAgent(question, insuranceType);
      setResult(data);
      sessionStorage.setItem("last_retrieval_result", JSON.stringify(data.result));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="rounded-lg border bg-white p-4 shadow-sm">
      <h3 className="text-sm font-semibold">Тестировать Retrieval</h3>
      <div className="mt-3 flex gap-2">
        <input
          className="flex-1 rounded border px-2 py-1 text-sm"
          placeholder="Вопрос"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
        />
        <select
          className="rounded border px-2 py-1 text-sm"
          value={insuranceType}
          onChange={(e) => setInsuranceType(e.target.value)}
        >
          <option value="osago">osago</option>
          <option value="kasko">kasko</option>
          <option value="dms">dms</option>
        </select>
        <button
          type="button"
          disabled={loading || !question.trim()}
          onClick={handleRun}
          className="rounded bg-blue-600 px-3 py-1.5 text-xs text-white disabled:opacity-50"
        >
          {loading ? "..." : "Run"}
        </button>
      </div>
      {error && <p className="mt-2 text-xs text-red-600">{error}</p>}
      {result && (
        <div className="mt-2 text-xs text-gray-700">
          <p>
            sources: {result.result.returned_count} · sufficient:{" "}
            {String(result.result.sufficient_evidence)} · mode: {result.search_mode}
            {result.mock_mode && " · mock"}
          </p>
          <p className="text-gray-500">{result.result.evidence_summary}</p>
        </div>
      )}
    </div>
  );
}
