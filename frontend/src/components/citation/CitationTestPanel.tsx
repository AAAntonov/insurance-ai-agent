import { useState } from "react";

import { runCitationAgent, runCitationPreview } from "@/api/citation";
import type { CitationRunResponse } from "@/types/citation";
import type { AnswerAgentOutput } from "@/types/answer";
import type { RetrievalAgentOutput } from "@/types/retrieval";

const LAST_ANSWER_KEY = "last_answer_result";
const LAST_RETRIEVAL_KEY = "last_retrieval_result";

export function CitationTestPanel() {
  const [question, setQuestion] = useState("");
  const [insuranceType, setInsuranceType] = useState("osago");
  const [answerJson, setAnswerJson] = useState("");
  const [retrievalJson, setRetrievalJson] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<CitationRunResponse | null>(null);
  const [preview, setPreview] = useState<Record<string, unknown> | null>(null);

  const resolvePayload = (): { answer: AnswerAgentOutput; retrieval: RetrievalAgentOutput } => {
    const answer = answerJson.trim()
      ? (JSON.parse(answerJson) as AnswerAgentOutput)
      : (JSON.parse(sessionStorage.getItem(LAST_ANSWER_KEY) || "null") as AnswerAgentOutput);
    const retrieval = retrievalJson.trim()
      ? (JSON.parse(retrievalJson) as RetrievalAgentOutput)
      : (JSON.parse(sessionStorage.getItem(LAST_RETRIEVAL_KEY) || "null") as RetrievalAgentOutput);
    if (!answer || !retrieval) throw new Error("Нужны answer_result и retrieval_result");
    return { answer, retrieval };
  };

  const handleRun = async () => {
    setLoading(true);
    setError(null);
    setPreview(null);
    try {
      const { answer, retrieval } = resolvePayload();
      const data = await runCitationAgent({
        question,
        insurance_type: insuranceType,
        answer_result: answer,
        retrieval_result: retrieval,
      });
      setResult(data);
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
      const data = await runCitationPreview({ question });
      setPreview(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка preview");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="rounded-lg border bg-white p-4 shadow-sm">
      <h3 className="text-sm font-semibold">Тестировать Citation Agent</h3>
      <div className="mt-3 grid gap-2">
        <input
          className="rounded border px-2 py-1 text-sm"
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
        <textarea
          className="rounded border px-2 py-1 font-mono text-xs"
          placeholder="JSON answer_result (опционально, иначе last answer)"
          rows={2}
          value={answerJson}
          onChange={(e) => setAnswerJson(e.target.value)}
        />
        <textarea
          className="rounded border px-2 py-1 font-mono text-xs"
          placeholder="JSON retrieval_result (опционально)"
          rows={2}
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
          {loading ? "..." : "Run Citation"}
        </button>
        <button
          type="button"
          disabled={loading || !question.trim()}
          onClick={handlePreview}
          className="rounded border px-3 py-1.5 text-xs hover:bg-gray-50 disabled:opacity-50"
        >
          Router → Retrieval → Answer → Citation
        </button>
      </div>
      {error && <p className="mt-2 text-xs text-red-600">{error}</p>}
      {result && (
        <div className="mt-4 space-y-2 text-xs">
          <p>
            status: <strong>{result.result.validation_status}</strong> · verified:{" "}
            {result.result.verified_citations_count} · partial: {result.result.partial_citations_count} · invalid:{" "}
            {result.result.invalid_citations_count}
            {result.mock_mode && " · mock"}
          </p>
          <p className="text-gray-600">{result.result.summary}</p>
          {result.result.needs_methodologist && (
            <p className="text-amber-700">needs_methodologist: true</p>
          )}
          <div className="grid gap-2 md:grid-cols-2">
            {result.result.enriched_citations.map((c) => (
              <div key={c.citation_id} className="rounded border p-2">
                <p className="font-medium">{c.title}</p>
                <p className="text-gray-500">
                  {c.source_type} · {c.validation_status} · {c.display_label}
                </p>
                <p className="mt-1 text-gray-700">{c.quoted_fragment}</p>
              </div>
            ))}
          </div>
        </div>
      )}
      {preview && (
        <div className="mt-4 rounded border p-2 text-xs">
          <p>Preview: {String(preview.preview_status)}</p>
          {preview.message != null && <p>{String(preview.message)}</p>}
        </div>
      )}
    </div>
  );
}
