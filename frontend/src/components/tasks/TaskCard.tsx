import { useState } from "react";

import * as knowledgeApi from "@/api/knowledge";
import * as tasksApi from "@/api/tasks";
import type { KnowledgeAgentOutput } from "@/types/knowledge";
import type { Task } from "@/types/task";
import { useAuth } from "@/context/AuthContext";

interface Props {
  task: Task;
  onUpdated: () => void;
}

export function TaskCard({ task, onUpdated }: Props) {
  const { user } = useAuth();
  const [answer, setAnswer] = useState(task.methodologist_answer?.answer ?? "");
  const [shortAnswer, setShortAnswer] = useState(task.methodologist_answer?.short_answer ?? "");
  const [expertComment, setExpertComment] = useState(task.methodologist_answer?.expert_comment ?? "");
  const [clarification, setClarification] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [assignTo, setAssignTo] = useState("meth-001");
  const [knowledgePreview, setKnowledgePreview] = useState<KnowledgeAgentOutput | null>(null);
  const [knowledgeDraftId, setKnowledgeDraftId] = useState<string | null>(null);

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

  return (
    <div className="rounded-lg border bg-white p-4 shadow-sm">
      <h3 className="text-sm font-semibold">Карточка задачи {task.id}</h3>
      <p className="mt-2 text-xs">
        <strong>Статус:</strong> {task.status} · <strong>Приоритет:</strong> {task.priority}
      </p>
      <p className="mt-1 text-xs text-gray-600">{task.question}</p>
      <div className="mt-3 space-y-1 rounded bg-gray-50 p-2 text-xs">
        <p><strong>Router:</strong> {task.router_summary}</p>
        <p><strong>Retrieval:</strong> {task.retrieval_summary}</p>
        <p><strong>Answer:</strong> {task.answer_summary}</p>
        <p><strong>Citation:</strong> {task.citation_summary}</p>
        <p><strong>Quality:</strong> {task.quality_decision} / {task.quality_status}</p>
        <p><strong>Эскалация:</strong> {task.escalation_reason}</p>
        {task.ai_answer && <p><strong>AI:</strong> {task.ai_answer}</p>}
      </div>
      {task.clarification_question && (
        <p className="mt-2 text-xs text-amber-700">
          Уточнение: {task.clarification_question}
          {task.clarification_response && ` → ${task.clarification_response}`}
        </p>
      )}
      <div className="mt-3 flex flex-wrap gap-2">
        {user?.role === "methodologist" && (
          <>
            <button
              type="button"
              disabled={loading}
              onClick={() => run(() => tasksApi.claimTask(task.id))}
              className="rounded bg-blue-600 px-2 py-1 text-xs text-white disabled:opacity-50"
            >
              Принять
            </button>
            <button
              type="button"
              disabled={loading}
              onClick={() => run(() => tasksApi.releaseTask(task.id))}
              className="rounded border px-2 py-1 text-xs disabled:opacity-50"
            >
              Освободить
            </button>
          </>
        )}
        {user?.role === "admin" && (
          <>
            <input
              className="rounded border px-2 py-1 text-xs"
              value={assignTo}
              onChange={(e) => setAssignTo(e.target.value)}
            />
            <button
              type="button"
              disabled={loading}
              onClick={() => run(() => tasksApi.assignTask(task.id, assignTo))}
              className="rounded border px-2 py-1 text-xs disabled:opacity-50"
            >
              Назначить
            </button>
            <button
              type="button"
              disabled={loading}
              onClick={() => run(() => tasksApi.changeStatus(task.id, "cancelled"))}
              className="rounded border px-2 py-1 text-xs text-red-700 disabled:opacity-50"
            >
              Отменить
            </button>
          </>
        )}
        <button
          type="button"
          disabled={loading}
          onClick={() => run(() => tasksApi.closeTask(task.id))}
          className="rounded border px-2 py-1 text-xs disabled:opacity-50"
        >
          Закрыть
        </button>
      </div>
      {(user?.role === "methodologist" || user?.role === "admin") && (
        <div className="mt-4 space-y-2">
          <textarea
            className="w-full rounded border p-2 text-xs"
            rows={3}
            placeholder="Итоговый ответ"
            value={answer}
            onChange={(e) => setAnswer(e.target.value)}
          />
          <input
            className="w-full rounded border px-2 py-1 text-xs"
            placeholder="Краткий ответ"
            value={shortAnswer}
            onChange={(e) => setShortAnswer(e.target.value)}
          />
          <input
            className="w-full rounded border px-2 py-1 text-xs"
            placeholder="Экспертный комментарий"
            value={expertComment}
            onChange={(e) => setExpertComment(e.target.value)}
          />
          <div className="flex gap-2">
            <button
              type="button"
              disabled={loading}
              onClick={() =>
                run(() => tasksApi.saveDraft(task.id, { answer, short_answer: shortAnswer, expert_comment: expertComment }))
              }
              className="rounded border px-2 py-1 text-xs disabled:opacity-50"
            >
              Черновик
            </button>
            <button
              type="button"
              disabled={loading}
              onClick={() =>
                run(() =>
                  tasksApi.submitAnswer(task.id, {
                    answer,
                    short_answer: shortAnswer,
                    expert_comment: expertComment,
                    is_expert_opinion: true,
                  })
                )
              }
              className="rounded bg-green-600 px-2 py-1 text-xs text-white disabled:opacity-50"
            >
              Отправить ответ
            </button>
          </div>
          <div className="flex gap-2">
            <input
              className="flex-1 rounded border px-2 py-1 text-xs"
              placeholder="Уточняющий вопрос сотруднику"
              value={clarification}
              onChange={(e) => setClarification(e.target.value)}
            />
            <button
              type="button"
              disabled={loading || !clarification.trim()}
              onClick={() => run(() => tasksApi.requestClarification(task.id, clarification))}
              className="rounded border px-2 py-1 text-xs disabled:opacity-50"
            >
              Запросить уточнение
            </button>
          </div>
        </div>
      )}
      {(task.status === "answered" || task.status === "closed") &&
        (user?.role === "methodologist" || user?.role === "admin") && (
        <div className="mt-4 rounded border border-purple-200 bg-purple-50 p-2">
          <p className="text-xs font-medium">База знаний</p>
          <div className="mt-2 flex flex-wrap gap-2">
            <button
              type="button"
              disabled={loading}
              onClick={() =>
                run(async () => {
                  const preview = await knowledgeApi.runKnowledgeAgent(task.id);
                  setKnowledgePreview(preview.result);
                })
              }
              className="rounded border px-2 py-1 text-xs disabled:opacity-50"
            >
              Preview Knowledge Agent
            </button>
            <button
              type="button"
              disabled={loading}
              onClick={() =>
                run(async () => {
                  const data = await knowledgeApi.createDraftFromTask(task.id);
                  setKnowledgeDraftId(data.knowledge.id);
                  setKnowledgePreview(data.agent_output);
                })
              }
              className="rounded bg-purple-600 px-2 py-1 text-xs text-white disabled:opacity-50"
            >
              Создать знание
            </button>
          </div>
          {knowledgePreview && (
            <div className="mt-2 space-y-1 text-xs">
              <p><strong>{knowledgePreview.candidate_title}</strong></p>
              <p>{knowledgePreview.short_summary}</p>
              <p>action: {knowledgePreview.recommended_action}</p>
              {knowledgePreview.duplicate_candidates.map((d) => (
                <p key={d.knowledge_id} className="text-amber-700">
                  duplicate: {d.title} ({d.score})
                </p>
              ))}
            </div>
          )}
          {knowledgeDraftId && (
            <p className="mt-1 text-xs text-green-700">Draft: {knowledgeDraftId}</p>
          )}
        </div>
      )}
      {error && <p className="mt-2 text-xs text-red-600">{error}</p>}
    </div>
  );
}
