import { useState } from "react";

import { runQualityAgent, runQualityPreview } from "@/api/quality";
import type { QualityRunResponse } from "@/types/quality";

function decisionColor(decision: string): string {
  if (decision === "deliver_answer") return "border-green-400 bg-green-50";
  if (["ask_clarification", "retry_retrieval", "retry_answer"].includes(decision))
    return "border-amber-400 bg-amber-50";
  return "border-red-400 bg-red-50";
}

export function QualityTestPanel() {
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<QualityRunResponse | null>(null);
  const [preview, setPreview] = useState<Record<string, unknown> | null>(null);

  const handleRun = async () => {
    setLoading(true);
    setError(null);
    setPreview(null);
    try {
      const router = JSON.parse(sessionStorage.getItem("last_router_result") || "null");
      const retrieval = JSON.parse(sessionStorage.getItem("last_retrieval_result") || "null");
      const answer = JSON.parse(sessionStorage.getItem("last_answer_result") || "null");
      const citation = JSON.parse(sessionStorage.getItem("last_citation_result") || "null");
      if (!router || !retrieval || !answer || !citation) {
        throw new Error("Нужны результаты Router, Retrieval, Answer и Citation");
      }
      const data = await runQualityAgent({
        question,
        router_result: router,
        retrieval_result: retrieval,
        answer_result: answer,
        citation_result: citation,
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
      const data = await runQualityPreview({ question });
      setPreview(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className={`rounded-lg border p-4 shadow-sm ${result ? decisionColor(result.result.decision) : "bg-white"}`}>
      <h3 className="text-sm font-semibold">Тестировать Quality Agent</h3>
      <input
        className="mt-3 w-full rounded border px-2 py-1 text-sm"
        placeholder="Вопрос"
        value={question}
        onChange={(e) => setQuestion(e.target.value)}
      />
      <div className="mt-3 flex gap-2">
        <button
          type="button"
          disabled={loading || !question.trim()}
          onClick={handleRun}
          className="rounded bg-blue-600 px-3 py-1.5 text-xs text-white disabled:opacity-50"
        >
          {loading ? "..." : "Run Quality"}
        </button>
        <button
          type="button"
          disabled={loading || !question.trim()}
          onClick={handlePreview}
          className="rounded border px-3 py-1.5 text-xs hover:bg-gray-50 disabled:opacity-50"
        >
          Router → Retrieval → Answer → Citation → Quality
        </button>
      </div>
      {error && <p className="mt-2 text-xs text-red-600">{error}</p>}
      {result && (
        <div className="mt-4 space-y-2 text-xs">
          <p>
            <strong>{result.result.decision}</strong> · {result.result.quality_status}
            {result.mock_mode && " · mock"} · {result.duration_ms}ms
          </p>
          <p>{result.result.user_message}</p>
          {result.result.needs_methodologist && (
            <p className="text-amber-800">methodologist: {result.result.methodologist_group ?? "—"}</p>
          )}
          {result.result.retry_target && (
            <p className="text-amber-800">retry: {result.result.retry_target}</p>
          )}
          {result.result.warnings.length > 0 && (
            <p className="text-amber-700">warnings: {result.result.warnings.join("; ")}</p>
          )}
          {result.result.issues.length > 0 && (
            <ul className="list-disc pl-4">
              {result.result.issues.map((issue) => (
                <li key={issue.code}>
                  {issue.code}: {issue.message}
                </li>
              ))}
            </ul>
          )}
          <div className="grid gap-1 md:grid-cols-2">
            {Object.entries(result.result.scorecard).map(([k, v]) => (
              <div key={k} className="rounded border bg-white/70 p-1">
                {k}: <span className="font-medium">{v.status}</span> — {v.reason}
              </div>
            ))}
          </div>
        </div>
      )}
      {preview && (
        <div className="mt-4 rounded border bg-white/80 p-2 text-xs">
          <p>Preview decision: {String(preview.decision)}</p>
          <p>{String(preview.message ?? "")}</p>
        </div>
      )}
    </div>
  );
}
