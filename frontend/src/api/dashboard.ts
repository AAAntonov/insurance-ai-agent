import type {
  AgentMetric,
  CacheStatus,
  DashboardFilter,
  DashboardSummary,
  FeedbackAnalytics,
  ProblemTopic,
  QualityMetrics,
  TimeSeriesPoint,
} from "@/types/dashboard";
import { SESSION_TOKEN_KEY } from "@/types/auth";

const API = "/api/dashboard";

function headers(): HeadersInit {
  const token = localStorage.getItem(SESSION_TOKEN_KEY);
  return token ? { "X-Session-Token": token } : {};
}

function query(filters: DashboardFilter, extra?: Record<string, string>): string {
  const params = new URLSearchParams();
  Object.entries({ ...filters, ...extra }).forEach(([k, v]) => {
    if (v) params.set(k, v);
  });
  const q = params.toString();
  return q ? `?${q}` : "";
}

export async function fetchSummary(filters: DashboardFilter = {}): Promise<DashboardSummary> {
  const r = await fetch(`${API}/summary${query(filters)}`, { headers: headers() });
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

export async function fetchTimeseries(filters: DashboardFilter = {}, interval = "day"): Promise<Record<string, TimeSeriesPoint[]>> {
  const r = await fetch(`${API}/timeseries${query(filters, { interval })}`, { headers: headers() });
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

export async function fetchAgents(filters: DashboardFilter = {}): Promise<AgentMetric[]> {
  const r = await fetch(`${API}/agents${query(filters)}`, { headers: headers() });
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

export async function fetchQuality(filters: DashboardFilter = {}): Promise<{ quality: QualityMetrics }> {
  const r = await fetch(`${API}/quality${query(filters)}`, { headers: headers() });
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

export async function fetchFeedbackAnalytics(filters: DashboardFilter = {}): Promise<FeedbackAnalytics> {
  const r = await fetch(`${API}/feedback${query(filters)}`, { headers: headers() });
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

export async function fetchProblemTopics(filters: DashboardFilter = {}): Promise<ProblemTopic[]> {
  const r = await fetch(`${API}/problem-topics${query(filters)}`, { headers: headers() });
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

export async function fetchCacheStatus(): Promise<CacheStatus> {
  const r = await fetch(`${API}/cache/status`, { headers: headers() });
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

export async function rebuildCache(filters: DashboardFilter = {}): Promise<{ message: string; duration_ms: number }> {
  const r = await fetch(`${API}/cache/rebuild${query(filters)}`, { method: "POST", headers: headers() });
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

export async function exportCsv(filters: DashboardFilter = {}): Promise<string> {
  const r = await fetch(`${API}/export.csv${query(filters)}`, { headers: headers() });
  if (!r.ok) throw new Error(await r.text());
  return r.text();
}
