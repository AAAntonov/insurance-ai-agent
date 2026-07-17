import type {
  CreateRunRequest,
  NodeEvent,
  ResumeRunRequest,
  RunDebug,
  RunPublic,
} from "@/types/runtime";
import { SESSION_TOKEN_KEY } from "@/types/auth";

const API_BASE = "/api/runtime";

function authHeaders(): HeadersInit {
  const token = localStorage.getItem(SESSION_TOKEN_KEY);
  return token ? { "X-Session-Token": token, "Content-Type": "application/json" } : { "Content-Type": "application/json" };
}

export async function createRun(request: CreateRunRequest): Promise<RunPublic> {
  const response = await fetch(`${API_BASE}/runs`, {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify(request),
  });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

export async function fetchRun(runId: string, debug = false): Promise<RunPublic | RunDebug> {
  const response = await fetch(`${API_BASE}/runs/${runId}?debug=${debug}`, {
    headers: authHeaders(),
  });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

export async function fetchRuns(params?: Record<string, string>): Promise<RunPublic[]> {
  const query = params ? `?${new URLSearchParams(params)}` : "";
  const response = await fetch(`${API_BASE}/runs${query}`, { headers: authHeaders() });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

export async function fetchRunEvents(runId: string): Promise<NodeEvent[]> {
  const response = await fetch(`${API_BASE}/runs/${runId}/events`, { headers: authHeaders() });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

export async function resumeRun(runId: string, request: ResumeRunRequest): Promise<RunPublic> {
  const response = await fetch(`${API_BASE}/runs/${runId}/resume`, {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify(request),
  });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

export async function cancelRun(runId: string): Promise<RunPublic> {
  const response = await fetch(`${API_BASE}/runs/${runId}/cancel`, {
    method: "POST",
    headers: authHeaders(),
  });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}
