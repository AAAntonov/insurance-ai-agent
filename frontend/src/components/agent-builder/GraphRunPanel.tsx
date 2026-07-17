import { useCallback, useEffect, useState } from "react";

import { createRun, fetchRun, fetchRunEvents } from "@/api/runtime";
import type { NodeEvent, RunPublic } from "@/types/runtime";
import { STAGE_LABELS } from "@/types/runtime";

export function GraphRunPanel() {
  const [question, setQuestion] = useState("Какой срок выплаты по ОСАГО?");
  const [run, setRun] = useState<RunPublic | null>(null);
  const [events, setEvents] = useState<NodeEvent[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const poll = useCallback(async (runId: string) => {
    const [r, e] = await Promise.all([fetchRun(runId, true), fetchRunEvents(runId)]);
    setRun(r);
    setEvents(e);
    return r;
  }, []);

  useEffect(() => {
    if (!run || ["completed", "failed", "unsupported", "cancelled"].includes(run.status)) return;
    const id = window.setInterval(() => poll(run.run_id).catch(() => undefined), 1500);
    return () => window.clearInterval(id);
  }, [run, poll]);

  const handleRun = async () => {
    setLoading(true);
    setError(null);
    try {
      const created = await createRun({ question });
      setRun(created);
      await poll(created.run_id);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="rounded-lg border bg-white p-4">
      <h3 className="font-medium text-gray-900">Запустить граф</h3>
      <div className="mt-2 flex gap-2">
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          className="flex-1 rounded border px-2 py-1 text-sm"
        />
        <button
          type="button"
          onClick={handleRun}
          disabled={loading}
          className="rounded bg-green-600 px-3 py-1 text-sm text-white disabled:opacity-50"
        >
          {loading ? "..." : "Запустить"}
        </button>
      </div>
      {error && <p className="mt-2 text-sm text-red-600">{error}</p>}
      {run && (
        <div className="mt-3 space-y-2 text-sm">
          <p>
            Run: <code>{run.run_id.slice(0, 12)}</code> · {run.status}
          </p>
          <ul className="space-y-1">
            {events.map((e) => (
              <li key={e.event_id}>
                {STAGE_LABELS[e.node_id] || e.node_id}
                {e.route_selected ? ` → ${e.route_selected}` : ""}
              </li>
            ))}
          </ul>
          {run.final_answer && <p className="rounded bg-gray-50 p-2">{run.final_answer}</p>}
        </div>
      )}
    </div>
  );
}
