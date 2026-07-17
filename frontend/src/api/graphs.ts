import type {
  GraphConfig,
  GraphVersionInfo,
  SaveGraphResponse,
  ValidationResult,
} from "@/types/graph";
import { SESSION_TOKEN_KEY } from "@/types/auth";

function authHeaders(): HeadersInit {
  const token = localStorage.getItem(SESSION_TOKEN_KEY);
  return {
    "Content-Type": "application/json",
    ...(token ? { "X-Session-Token": token } : {}),
  };
}

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const detail = body.detail ?? response.statusText;
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return response.json() as Promise<T>;
}

export async function fetchActiveGraph(): Promise<GraphConfig> {
  const response = await fetch("/api/graphs/active", { headers: authHeaders() });
  return handleResponse<GraphConfig>(response);
}

export async function saveActiveGraph(graph: GraphConfig): Promise<SaveGraphResponse> {
  const response = await fetch("/api/graphs/active", {
    method: "PUT",
    headers: authHeaders(),
    body: JSON.stringify(graph),
  });
  return handleResponse<SaveGraphResponse>(response);
}

export async function validateGraph(graph: GraphConfig): Promise<ValidationResult> {
  const response = await fetch("/api/graphs/validate", {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify(graph),
  });
  return handleResponse<ValidationResult>(response);
}

export async function createGraphVersion(description: string): Promise<GraphVersionInfo> {
  const response = await fetch("/api/graphs/versions", {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify({ description }),
  });
  return handleResponse<GraphVersionInfo>(response);
}

export async function fetchGraphVersions(): Promise<GraphVersionInfo[]> {
  const response = await fetch("/api/graphs/versions", { headers: authHeaders() });
  return handleResponse<GraphVersionInfo[]>(response);
}

export async function restoreGraphVersion(versionId: string): Promise<SaveGraphResponse> {
  const response = await fetch(`/api/graphs/versions/${versionId}/restore`, {
    method: "POST",
    headers: authHeaders(),
  });
  return handleResponse<SaveGraphResponse>(response);
}
