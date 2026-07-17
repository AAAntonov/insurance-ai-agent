import { useCallback, useEffect, useState } from "react";

import * as questionsApi from "@/api/questions";
import * as tasksApi from "@/api/tasks";
import type { FinalAnswerResponse, QuestionRecord } from "@/types/task";

export function MyQuestionsPanel() {
  const [questions, setQuestions] = useState<QuestionRecord[]>([]);
  const [selected, setSelected] = useState<QuestionRecord | null>(null);
  const [finalAnswer, setFinalAnswer] = useState<FinalAnswerResponse | null>(null);
  const [clarification, setClarification] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await questionsApi.fetchMyQuestions();
      setQuestions(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const selectQuestion = async (q: QuestionRecord) => {
    setSelected(q);
    setFinalAnswer(null);
    try {
      const answer = await questionsApi.fetchFinalAnswer(q.id);
      setFinalAnswer(answer);
    } catch {
      setFinalAnswer(null);
    }
  };

  const submitClarification = async () => {
    if (!selected?.task_id || !clarification.trim()) return;
    setLoading(true);
    setError(null);
    try {
      await tasksApi.submitClarificationResponse(selected.task_id, clarification);
      setClarification("");
      await load();
      await selectQuestion(selected);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <div className="rounded-lg border bg-white p-4 shadow-sm">
        <h3 className="text-sm font-semibold">Мои вопросы</h3>
        {loading && <p className="mt-2 text-xs text-gray-500">Загрузка...</p>}
        {error && <p className="mt-2 text-xs text-red-600">{error}</p>}
        {!loading && questions.length === 0 && (
          <p className="mt-2 text-xs text-gray-500">Вопросов пока нет</p>
        )}
        <ul className="mt-3 space-y-2">
          {questions.map((q) => (
            <li key={q.id}>
              <button
                type="button"
                onClick={() => selectQuestion(q)}
                className={`w-full rounded border p-2 text-left text-xs hover:bg-gray-50 ${
                  selected?.id === q.id ? "border-blue-400 bg-blue-50" : ""
                }`}
              >
                <p className="font-medium">{q.question || q.id}</p>
                <p className="text-gray-500">
                  {q.task_status ?? q.quality_decision ?? "—"} · {q.insurance_type ?? "—"}
                </p>
              </button>
            </li>
          ))}
        </ul>
      </div>
      {selected && (
        <div className="rounded-lg border bg-white p-4 text-xs shadow-sm">
          <h4 className="font-semibold">{selected.question}</h4>
          {selected.task_status === "escalated" && (
            <p className="mt-2 text-amber-700">Запрос передан методологу</p>
          )}
          {selected.task_status === "waiting_for_clarification" && selected.clarification_question && (
            <div className="mt-3 rounded border border-amber-200 bg-amber-50 p-2">
              <p className="font-medium">Требуется уточнение:</p>
              <p>{selected.clarification_question}</p>
              <textarea
                className="mt-2 w-full rounded border p-2"
                rows={2}
                value={clarification}
                onChange={(e) => setClarification(e.target.value)}
              />
              <button
                type="button"
                disabled={loading}
                onClick={submitClarification}
                className="mt-2 rounded bg-blue-600 px-2 py-1 text-white disabled:opacity-50"
              >
                Отправить уточнение
              </button>
            </div>
          )}
          {finalAnswer?.answer && (
            <div className="mt-3 rounded border bg-green-50 p-2">
              <p className="font-medium">
                Итоговый ответ ({finalAnswer.source === "methodologist" ? "методолог" : "ИИ"})
              </p>
              <p className="mt-1">{finalAnswer.short_answer ?? finalAnswer.answer}</p>
              <p className="mt-2 whitespace-pre-wrap">{finalAnswer.answer}</p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
