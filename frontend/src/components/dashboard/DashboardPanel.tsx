import { useCallback, useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  Cell,
} from "recharts";

import {
  exportCsv,
  fetchAgents,
  fetchCacheStatus,
  fetchFeedbackAnalytics,
  fetchProblemTopics,
  fetchQuality,
  fetchSummary,
  fetchTimeseries,
  rebuildCache,
} from "@/api/dashboard";
import type {
  AgentMetric,
  DashboardFilter,
  DashboardSummary,
  FeedbackAnalytics,
  ProblemTopic,
  QualityMetrics,
  TimeSeriesPoint,
} from "@/types/dashboard";
import { useAuth } from "@/context/AuthContext";

const COLORS = ["#2563eb", "#16a34a", "#dc2626", "#f59e0b", "#7c3aed", "#0891b2"];

function KpiCard({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-lg border bg-white p-4 shadow-sm">
      <p className="text-xs text-gray-500">{label}</p>
      <p className="mt-1 text-2xl font-semibold text-gray-900">{value}</p>
    </div>
  );
}

export function DashboardPanel() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const [filters, setFilters] = useState<DashboardFilter>({});
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [timeseries, setTimeseries] = useState<Record<string, TimeSeriesPoint[]>>({});
  const [agents, setAgents] = useState<AgentMetric[]>([]);
  const [quality, setQuality] = useState<QualityMetrics | null>(null);
  const [feedback, setFeedback] = useState<FeedbackAnalytics | null>(null);
  const [topics, setTopics] = useState<ProblemTopic[]>([]);
  const [lastUpdated, setLastUpdated] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [cacheMsg, setCacheMsg] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [s, ts, ag, q, fb, pt] = await Promise.all([
        fetchSummary(filters),
        fetchTimeseries(filters),
        fetchAgents(filters),
        fetchQuality(filters),
        fetchFeedbackAnalytics(filters),
        fetchProblemTopics(filters),
      ]);
      setSummary(s);
      setTimeseries(ts);
      setAgents(ag);
      setQuality(q.quality);
      setFeedback(fb);
      setTopics(pt);
      setLastUpdated(new Date().toLocaleString());
      const cache = await fetchCacheStatus();
      if (!cache.exists) setWarnings(["Кэш dashboard не найден, данные рассчитаны на лету"]);
      else setWarnings([]);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка загрузки dashboard");
    } finally {
      setLoading(false);
    }
  }, [filters]);

  useEffect(() => {
    load();
  }, [load]);

  const handleExport = async () => {
    const csv = await exportCsv(filters);
    const blob = new Blob([csv], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "dashboard-export.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleRebuild = async () => {
    const res = await rebuildCache(filters);
    setCacheMsg(`${res.message} (${res.duration_ms} ms)`);
    await load();
  };

  if (loading && !summary) {
    return <p className="text-sm text-gray-500">Загрузка dashboard...</p>;
  }

  if (error) {
    return (
      <div className="rounded-md border border-red-200 bg-red-50 p-4 text-sm text-red-700">
        {error}
      </div>
    );
  }

  if (!summary) {
    return <p className="text-sm text-gray-500">Нет данных для отображения.</p>;
  }

  const qualityChart = quality
    ? Object.entries(quality).map(([name, value]) => ({ name, value }))
    : [];

  const feedbackChart = feedback
    ? Object.entries(feedback.by_reason).map(([name, value]) => ({ name, value }))
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end gap-3 rounded-lg border bg-white p-4">
        <div>
          <label className="text-xs text-gray-500">С</label>
          <input
            type="date"
            className="block rounded border px-2 py-1 text-sm"
            onChange={(e) => setFilters((f) => ({ ...f, date_from: e.target.value || undefined }))}
          />
        </div>
        <div>
          <label className="text-xs text-gray-500">По</label>
          <input
            type="date"
            className="block rounded border px-2 py-1 text-sm"
            onChange={(e) => setFilters((f) => ({ ...f, date_to: e.target.value || undefined }))}
          />
        </div>
        <div>
          <label className="text-xs text-gray-500">Страхование</label>
          <select
            className="block rounded border px-2 py-1 text-sm"
            onChange={(e) => setFilters((f) => ({ ...f, insurance_type: e.target.value || undefined }))}
          >
            <option value="">Все</option>
            <option value="osago">ОСАГО</option>
            <option value="kasko">КАСКО</option>
            <option value="dms">ДМС</option>
          </select>
        </div>
        <button type="button" onClick={load} className="rounded bg-blue-600 px-3 py-1 text-sm text-white">
          Применить
        </button>
        <button
          type="button"
          onClick={() => setFilters({})}
          className="rounded border px-3 py-1 text-sm"
        >
          Сбросить
        </button>
        {isAdmin && (
          <>
            <button type="button" onClick={handleExport} className="rounded border px-3 py-1 text-sm">
              Экспорт CSV
            </button>
            <button type="button" onClick={handleRebuild} className="rounded border px-3 py-1 text-sm">
              Пересобрать кэш
            </button>
          </>
        )}
        {lastUpdated && <span className="text-xs text-gray-500">Обновлено: {lastUpdated}</span>}
      </div>

      {warnings.length > 0 && (
        <div className="rounded-md border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800">
          {warnings.join("; ")}
        </div>
      )}
      {cacheMsg && <p className="text-sm text-green-700">{cacheMsg}</p>}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-6">
        <KpiCard label="Запросов" value={summary.total_requests} />
        <KpiCard label="Сотрудников" value={summary.unique_employees} />
        <KpiCard label="Завершено runs" value={summary.completed_runs} />
        <KpiCard label="Автоответы" value={summary.successful_automatic_answers} />
        <KpiCard label="Эскалации" value={summary.escalated_to_methodologist} />
        <KpiCard label="Открытые задачи" value={summary.open_tasks} />
        <KpiCard label="Просрочено" value={summary.overdue_tasks} />
        <KpiCard label="Положит. оценки" value={summary.positive_ratings} />
        <KpiCard label="Отриц. оценки" value={summary.negative_ratings} />
        <KpiCard
          label="Доля автоответов"
          value={summary.automatic_answer_ratio != null ? `${Math.round(summary.automatic_answer_ratio * 100)}%` : "—"}
        />
        <KpiCard label="Активные знания" value={summary.active_knowledge_count} />
        <KpiCard label="Активные документы" value={summary.active_documents_count} />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="rounded-lg border bg-white p-4">
          <h3 className="mb-3 font-medium">Запросы по дням</h3>
          <ResponsiveContainer width="100%" height={240}>
            <LineChart data={timeseries.requests || []}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="period" />
              <YAxis />
              <Tooltip />
              <Line type="monotone" dataKey="value" stroke="#2563eb" />
            </LineChart>
          </ResponsiveContainer>
        </div>
        <div className="rounded-lg border bg-white p-4">
          <h3 className="mb-3 font-medium">Решения Quality Agent</h3>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={qualityChart}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="name" hide />
              <YAxis />
              <Tooltip />
              <Bar dataKey="value" fill="#16a34a" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="rounded-lg border bg-white p-4">
          <h3 className="mb-3 font-medium">Оценки (причины негатива)</h3>
          <ResponsiveContainer width="100%" height={240}>
            <PieChart>
              <Pie data={feedbackChart} dataKey="value" nameKey="name" outerRadius={90} label>
                {feedbackChart.map((_, i) => (
                  <Cell key={i} fill={COLORS[i % COLORS.length]} />
                ))}
              </Pie>
              <Tooltip />
              <Legend />
            </PieChart>
          </ResponsiveContainer>
        </div>
        <div className="rounded-lg border bg-white p-4">
          <h3 className="mb-3 font-medium">Метрики агентов (runs)</h3>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={agents}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="agent_id" />
              <YAxis />
              <Tooltip />
              <Bar dataKey="total_runs" fill="#7c3aed" />
              <Bar dataKey="failed" fill="#dc2626" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="rounded-lg border bg-white p-4">
        <h3 className="mb-3 font-medium">Проблемные темы</h3>
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b text-left text-gray-500">
              <th className="p-2">Тема</th>
              <th className="p-2">Score</th>
              <th className="p-2">Эскалации</th>
              <th className="p-2">Негатив</th>
              <th className="p-2">Без evidence</th>
            </tr>
          </thead>
          <tbody>
            {topics.length === 0 ? (
              <tr>
                <td colSpan={5} className="p-4 text-gray-500">
                  Нет проблемных тем
                </td>
              </tr>
            ) : (
              topics.map((t) => (
                <tr key={t.topic} className="border-b">
                  <td className="p-2">{t.topic}</td>
                  <td className="p-2">{t.score}</td>
                  <td className="p-2">{t.escalations}</td>
                  <td className="p-2">{t.negative_feedback}</td>
                  <td className="p-2">{t.insufficient_evidence}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
