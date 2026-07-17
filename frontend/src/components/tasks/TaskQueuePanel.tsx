import { useCallback, useEffect, useState } from "react";

import * as tasksApi from "@/api/tasks";
import { TaskCard } from "@/components/tasks/TaskCard";
import type { Task, TaskStatus } from "@/types/task";
import { useAuth } from "@/context/AuthContext";

function slaBadge(status?: string): string {
  if (status === "overdue") return "bg-red-100 text-red-800";
  if (status === "due_soon") return "bg-amber-100 text-amber-800";
  return "bg-green-100 text-green-800";
}

function statusBadge(status: TaskStatus): string {
  if (status === "closed" || status === "answered") return "bg-green-100 text-green-800";
  if (status === "waiting_for_clarification") return "bg-amber-100 text-amber-800";
  if (status === "cancelled") return "bg-gray-100 text-gray-600";
  return "bg-blue-100 text-blue-800";
}

export function TaskQueuePanel() {
  const { user } = useAuth();
  const [tasks, setTasks] = useState<Task[]>([]);
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [selected, setSelected] = useState<Task | null>(null);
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
      const data = await tasksApi.fetchTasks(params);
      setTasks(data.tasks);
      setCounts(data.counts as unknown as Record<string, number>);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка загрузки");
    } finally {
      setLoading(false);
    }
  }, [statusFilter, search]);

  useEffect(() => {
    load();
  }, [load]);

  const handleSelect = async (task: Task) => {
    try {
      const full = await tasksApi.fetchTask(task.id);
      setSelected(full);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка");
    }
  };

  const refreshSelected = async (taskId: string) => {
    const full = await tasksApi.fetchTask(taskId);
    setSelected(full);
    await load();
  };

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <div className="rounded-lg border bg-white p-4 shadow-sm">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold">Очередь задач</h3>
          <span className="text-xs text-gray-500">{user?.role}</span>
        </div>
        <div className="mt-3 flex flex-wrap gap-2 text-xs">
          {Object.entries(counts).map(([k, v]) => (
            <span key={k} className="rounded bg-gray-100 px-2 py-0.5">
              {k}: {v}
            </span>
          ))}
        </div>
        <div className="mt-3 flex gap-2">
          <select
            className="rounded border px-2 py-1 text-xs"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">Все статусы</option>
            <option value="new">new</option>
            <option value="in_progress">in_progress</option>
            <option value="waiting_for_clarification">waiting_for_clarification</option>
            <option value="answered">answered</option>
            <option value="closed">closed</option>
          </select>
          <input
            className="flex-1 rounded border px-2 py-1 text-xs"
            placeholder="Поиск"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <button type="button" onClick={load} className="rounded border px-2 py-1 text-xs">
            Обновить
          </button>
        </div>
        {loading && <p className="mt-3 text-xs text-gray-500">Загрузка...</p>}
        {error && <p className="mt-3 text-xs text-red-600">{error}</p>}
        {!loading && tasks.length === 0 && (
          <p className="mt-3 text-xs text-gray-500">Задач нет</p>
        )}
        <ul className="mt-3 max-h-96 space-y-2 overflow-y-auto">
          {tasks.map((task) => (
            <li key={task.id}>
              <button
                type="button"
                onClick={() => handleSelect(task)}
                className={`w-full rounded border p-2 text-left text-xs hover:bg-gray-50 ${
                  selected?.id === task.id ? "border-blue-400 bg-blue-50" : ""
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-medium">{task.topic || task.insurance_type}</span>
                  <span className={`rounded px-1.5 py-0.5 ${statusBadge(task.status)}`}>
                    {task.status}
                  </span>
                </div>
                <p className="mt-1 truncate text-gray-600">{task.question}</p>
                <div className="mt-1 flex flex-wrap gap-2 text-gray-500">
                  <span>{task.priority}</span>
                  <span>{task.methodologist_group}</span>
                  {task.sla_status && (
                    <span className={`rounded px-1 ${slaBadge(task.sla_status.status)}`}>
                      SLA: {task.sla_status.status}
                    </span>
                  )}
                </div>
              </button>
            </li>
          ))}
        </ul>
      </div>
      {selected ? (
        <TaskCard task={selected} onUpdated={() => refreshSelected(selected.id)} />
      ) : (
        <div className="rounded-lg border bg-white p-4 text-xs text-gray-500 shadow-sm">
          Выберите задачу из списка
        </div>
      )}
    </div>
  );
}
