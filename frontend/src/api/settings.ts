import { SESSION_TOKEN_KEY } from "@/types/auth";

export interface SettingsSummary {
  app: { name: string; version: string };
  default_model: string;
  available_models: string[];
  demo_mode: boolean;
  agents: Record<string, { enabled: boolean; mock_mode: boolean }>;
  paths: Record<string, string>;
  graph_version: string | null;
  index: Record<string, unknown>;
  secrets_configured: Record<string, boolean>;
  llm?: {
    provider: string;
    api_key_configured: boolean;
    api_key_hint: string | null;
    real_mode_active: boolean;
  };
}

export interface LlmSettingsUpdate {
  openrouter_api_key?: string;
  default_model?: string;
  demo_mode?: boolean;
  router_mock_mode?: boolean;
  retrieval_mock_mode?: boolean;
  answer_mock_mode?: boolean;
  citation_mock_mode?: boolean;
  quality_mock_mode?: boolean;
  knowledge_mock_mode?: boolean;
}

function authHeaders(): HeadersInit {
  const token = localStorage.getItem(SESSION_TOKEN_KEY);
  return token ? { "X-Session-Token": token, "Content-Type": "application/json" } : { "Content-Type": "application/json" };
}

export async function fetchSettingsSummary(): Promise<SettingsSummary> {
  const response = await fetch("/api/settings/summary", { headers: authHeaders() });
  if (!response.ok) throw new Error("Не удалось загрузить настройки");
  return response.json();
}

async function parseApiError(response: Response, fallback: string): Promise<string> {
  const body = await response.json().catch(() => ({} as Record<string, unknown>));
  if (typeof body.message === "string" && body.message) return body.message;
  if (typeof body.detail === "object" && body.detail && typeof (body.detail as { message?: string }).message === "string") {
    return (body.detail as { message: string }).message;
  }
  return fallback;
}

export async function updateLlmSettings(payload: LlmSettingsUpdate): Promise<{ message: string }> {
  const response = await fetch("/api/settings/llm", {
    method: "PUT",
    headers: authHeaders(),
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new Error(await parseApiError(response, "Ошибка сохранения"));
  }
  return response.json();
}

export async function testLlmConnection(): Promise<{ ok: boolean; message?: string; mode?: string; model?: string; openrouter_model?: string }> {
  const response = await fetch("/api/settings/llm/test", {
    method: "POST",
    headers: authHeaders(),
  });
  if (!response.ok) {
    throw new Error(await parseApiError(response, "Ошибка проверки подключения"));
  }
  return response.json();
}

export async function createBackup(): Promise<{ backup_id: string; message: string }> {
  const response = await fetch("/api/admin/backup", { method: "POST", headers: authHeaders() });
  if (!response.ok) throw new Error("Ошибка создания резервной копии");
  return response.json();
}

export async function fetchBackups(): Promise<Array<{ backup_id: string; created_at: string; size_bytes: number }>> {
  const response = await fetch("/api/admin/backups", { headers: authHeaders() });
  if (!response.ok) throw new Error("Ошибка загрузки списка копий");
  return response.json();
}

export async function restoreBackup(backupId: string): Promise<{ message: string }> {
  const response = await fetch(`/api/admin/backups/${backupId}/restore?confirm=true`, {
    method: "POST",
    headers: authHeaders(),
  });
  if (!response.ok) throw new Error("Ошибка восстановления");
  return response.json();
}
