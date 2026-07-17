import { SESSION_TOKEN_KEY } from "@/types/auth";

export interface DocumentRecord {
  id: string;
  title: string;
  insurance_types: string[];
  file_path: string;
  file_type: string;
  version: string;
  status: string;
  effective_from: string | null;
  effective_to: string | null;
  uploaded_at: string;
  updated_at: string;
  indexed_at: string | null;
  metadata: Record<string, unknown>;
}

function authHeaders(): HeadersInit {
  const token = localStorage.getItem(SESSION_TOKEN_KEY);
  return token ? { "X-Session-Token": token } : {};
}

export async function fetchDocuments(params?: { status?: string; insurance_type?: string }): Promise<DocumentRecord[]> {
  const query = params ? `?${new URLSearchParams(Object.entries(params).filter(([, v]) => v) as [string, string][])}` : "";
  const response = await fetch(`/api/documents${query}`, { headers: authHeaders() });
  if (!response.ok) throw new Error("Не удалось загрузить документы");
  return response.json();
}

export async function uploadDocument(form: FormData): Promise<DocumentRecord> {
  const response = await fetch("/api/documents", {
    method: "POST",
    headers: authHeaders(),
    body: form,
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.message || "Ошибка загрузки");
  }
  return response.json();
}

export async function archiveDocument(id: string): Promise<DocumentRecord> {
  const response = await fetch(`/api/documents/${id}/archive`, {
    method: "POST",
    headers: authHeaders(),
  });
  if (!response.ok) throw new Error("Ошибка архивации");
  return response.json();
}

export async function reindexDocument(id: string): Promise<Record<string, unknown>> {
  const response = await fetch(`/api/documents/${id}/reindex`, {
    method: "POST",
    headers: authHeaders(),
  });
  if (!response.ok) throw new Error("Ошибка индексации");
  return response.json();
}
