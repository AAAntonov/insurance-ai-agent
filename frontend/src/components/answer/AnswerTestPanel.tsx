import { useEffect, useState } from "react";

import { runAnswerAgent, runAnswerPreview } from "@/api/answer";
import { runRetrievalAgent } from "@/api/retrieval";
import type { AnswerRunResponse, Citation } from "@/types/answer";
import type { RetrievalAgentOutput } from "@/types/retrieval";

const LAST_RETRIEVAL_KEY = "last_retrieval_result";

function formatCitationCard(c: Citation) {
  const meta: string[] = [`версия ${c.version}`];
  if (c.page != null) meta.push(`стр. ${c.page}`);
  if (c.section) meta.push(c.section);
  if (c.article) meta.push(`ст. ${c.article}`);
  if (c.paragraph) meta.push(`п. ${c.paragraph}`);
  if (c.effective_from) meta.push(`с ${c.effective_from}`);
  return meta.join(" · ");
}

export function AnswerTestPanel() {
  const [question, setQuestion] = useState("");
  const [insuranceType, setInsuranceType] = useState("osago");
  const [topic, setTopic] = useState("");
  const [context, setContext] = useState("");
  const [retrievalJson, setRetrievalJson] = useState("");
  const [useLastRetrieval, setUseLastRetrieval] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<AnswerRunResponse | null>(null);
  const [preview, setPreview] = useState<Record<string, unknown> | null>(null);

  useEffect(() => {
    const saved = sessionStorage.getItem(LAST_RETRIEVAL_KEY);
    if (saved) setRetrievalJson(saved);
  }, []);

  const resolveRetrieval = async (): Promise<RetrievalAgentOutput> => {
    if (retrievalJson.trim()) {
      return JSON.parse(retrievalJson) as RetrievalAgentOutput;
    }
    if (useLastRetrieval) {
      const saved = sessionStorage.getItem(LAST_RETRIEVAL_KEY);
      if (saved) return JSON.parse(saved) as RetrievalAgentOutput;
    }
    const retrieval = await runRetrievalAgent(question, insuranceType);
    sessionStorage.setItem(LAST_RETRIEVAL_KEY, JSON.stringify(retrieval.result));
    return retrieval.result;
  };

  const handleRun = async () => {
    setLoading(true);
    setError(null);
    setPreview(null);
    try {
      const retrievalResult = await resolveRetrieval();
      const data = await runAnswerAgent({
        question,
        insurance_type: insuranceType,
        topic,
        conversation_context: context,
        retrieval_result: retrievalResult,
      });
      setResult(data);
      sessionStorage.setItem("last_answer_result", JSON.stringify(data.result));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка");
    } finally {
      setLoading(false);
    }
  };

  const handlePreview = async () => {
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const data = await runAnswerPreview({ question, conversation_context: context });
      setPreview(data as unknown as Record<string, unknown>);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка preview");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="rounded-lg border bg-white p-4 shadow-sm">
      <h3 className="text-sm font-semibold">Тестировать Answer Agent</h3>
      <div className="mt-3 grid gap-2">
        <input
          className="rounded border px-2 py-1 text-sm"
          placeholder="Вопрос"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
        />
        <div className="flex gap-2">
          <select
            className="rounded border px-2 py-1 text-sm"
            value={insuranceType}
            onChange={(e) => setInsuranceType(e.target.value)}
          >
            <option value="osago">osago</option>
            <option value="kasko">kasko</option>
            <option value="dms">dms</option>
          </select>
          <input
            className="flex-1 rounded border px-2 py-1 text-sm"
            placeholder="topic"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
          />
        </div>
        <textarea
          className="rounded border px-2 py-1 text-sm"
          placeholder="conversation_context"
          rows={2}
          value={context}
          onChange={(e) => setContext(e.target.value)}
        />
        <label className="flex items-center gap-2 text-xs text-gray-600">
          <input
            type="checkbox"
            checked={useLastRetrieval}
            onChange={(e) => setUseLastRetrieval(e.target.checked)}
          />
          Использовать последний Retrieval result (или запустить новый)
        </label>
        <textarea
          className="rounded border px-2 py-1 font-mono text-xs"
          placeholder="JSON retrieval_result (опционально)"
          rows={3}
          value={retrievalJson}
          onChange={(e) => setRetrievalJson(e.target.value)}
        />
      </div>
      <div className="mt-3 flex gap-2">
        <button
          type="button"
          disabled={loading || !question.trim()}
          onClick={handleRun}
          className="rounded bg-blue-600 px-3 py-1.5 text-xs text-white disabled:opacity-50"
        >
          {loading ? "..." : "Run Answer"}
        </button>
        <button
          type="button"
          disabled={loading || !question.trim()}
          onClick={handlePreview}
          className="rounded border px-3 py-1.5 text-xs hover:bg-gray-50 disabled:opacity-50"
        >
          Router → Retrieval → Answer
        </button>
      </div>
      {error && <p className="mt-2 text-xs text-red-600">{error}</p>}
      {result && (
        <div className="mt-4 space-y-3 text-xs">
          <div className="rounded bg-gray-50 p-2">
            <p className="font-medium">short_answer</p>
            <p className="text-gray-700">{result.result.short_answer}</p>
          </div>
          <div>
            <p className="font-medium">answer · {result.result.status}</p>
            <pre className="mt-1 whitespace-pre-wrap text-gray-700">{result.result.answer}</pre>
          </div>
          <p className="text-gray-500">
            needs_methodologist: {String(result.result.needs_methodologist)} · {result.duration_ms}ms ·{" "}
            {result.model_id}
            {result.mock_mode && " · mock"}
          </p>
          {result.result.warnings.length > 0 && (
            <p className="text-amber-700">warnings: {result.result.warnings.join("; ")}</p>
          )}
          {result.result.assumptions.length > 0 && (
            <p className="text-amber-700">assumptions: {result.result.assumptions.join("; ")}</p>
          )}
          {result.result.unsupported_claims.length > 0 && (
            <ul className="list-disc pl-4 text-red-700">
              {result.result.unsupported_claims.map((u) => (
                <li key={u.claim}>{u.claim}: {u.reason}</li>
              ))}
            </ul>
          )}
          <div className="grid gap-2 md:grid-cols-2">
            {result.result.citations.map((c) => (
              <div key={c.citation_id} className="rounded border p-2">
                <p className="font-medium">{c.title}</p>
                <p className="text-gray-500">{c.source_type} · {formatCitationCard(c)}</p>
                <p className="mt-1 text-gray-700">{c.quoted_fragment}</p>
              </div>
            ))}
          </div>
        </div>
      )}
      {preview && (
        <div className="mt-4 rounded border p-2 text-xs text-gray-700">
          <p className="font-medium">Preview: {String(preview.preview_status)}</p>
          {preview.message != null && <p>{String(preview.message)}</p>}
          <p className="text-gray-500">duration: {String(preview.duration_ms)}ms</p>
        </div>
      )}
    </div>
  );
}
