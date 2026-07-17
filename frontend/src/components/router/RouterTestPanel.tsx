import { useState } from "react";

import { runRouterAgent } from "@/api/router";
import { ROUTE_LABELS, type RouterRunResponse } from "@/types/router";

export function RouterTestPanel() {
  const [question, setQuestion] = useState("");
  const [context, setContext] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<RouterRunResponse | null>(null);

  const handleRun = async () => {
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const response = await runRouterAgent(question, context);
      setResult(response);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка запуска Router Agent");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="rounded-lg border bg-white p-4 shadow-sm">
      <h3 className="text-sm font-semibold text-gray-900">Тестировать Router</h3>
      <p className="mt-1 text-xs text-gray-500">
        Инструмент тестирования маршрутизации. Не является полноценным чатом.
      </p>

      <div className="mt-4 space-y-3">
        <label className="block text-xs font-medium text-gray-600">
          Вопрос
          <textarea
            className="mt-1 w-full rounded border px-3 py-2 text-sm"
            rows={3}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Например: Как оформить выплату по ОСАГО?"
          />
        </label>
        <label className="block text-xs font-medium text-gray-600">
          Контекст (необязательно)
          <textarea
            className="mt-1 w-full rounded border px-3 py-2 text-sm"
            rows={2}
            value={context}
            onChange={(e) => setContext(e.target.value)}
          />
        </label>
        <button
          type="button"
          onClick={handleRun}
          disabled={loading || !question.trim()}
          className="rounded bg-blue-600 px-4 py-2 text-sm text-white hover:bg-blue-700 disabled:opacity-50"
        >
          {loading ? "Запуск..." : "Запустить Router"}
        </button>
      </div>

      {error && (
        <div className="mt-4 rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      {result && (
        <div className="mt-4 space-y-2 rounded border border-green-200 bg-green-50 p-3 text-sm">
          <div className="flex items-center gap-2">
            <span className="font-medium">Результат</span>
            {result.mock_mode && (
              <span className="rounded bg-amber-100 px-2 py-0.5 text-xs text-amber-800">
                mock mode
              </span>
            )}
          </div>
          <p>
            <span className="text-gray-500">Вид страхования:</span>{" "}
            {result.result.insurance_type ?? "—"}
          </p>
          <p>
            <span className="text-gray-500">Тема:</span> {result.result.topic}
          </p>
          <p>
            <span className="text-gray-500">Маршрут:</span>{" "}
            {ROUTE_LABELS[result.result.route]}
          </p>
          <p>
            <span className="text-gray-500">Группа методологов:</span>{" "}
            {result.result.methodologist_group ?? "—"}
          </p>
          <p>
            <span className="text-gray-500">Уверенность:</span>{" "}
            {result.result.routing_confidence}
          </p>
          {result.result.clarification_question && (
            <p>
              <span className="text-gray-500">Уточнение:</span>{" "}
              {result.result.clarification_question}
            </p>
          )}
          {result.result.warnings.length > 0 && (
            <p>
              <span className="text-gray-500">Предупреждения:</span>{" "}
              {result.result.warnings.join("; ")}
            </p>
          )}
          <p className="text-xs text-gray-500">
            {result.duration_ms} ms · {result.model_id} · run {result.run_id.slice(0, 8)}
          </p>
        </div>
      )}
    </div>
  );
}
