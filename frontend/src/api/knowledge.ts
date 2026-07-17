import type {
  DraftFromTaskResponse,
  KnowledgeAgentOutput,
  KnowledgeItem,
  KnowledgeStatus,
} from "@/types/knowledge";
import { SESSION_TOKEN_KEY } from "@/types/auth";

function headers(): HeadersInit {
  const token = localStorage.getItem(SESSION_TOKEN_KEY);
  return {
    "Content-Type": "application/json",
    ...(token ? { "X-Session-Token": token } : {}),
  };
}

async function handle<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail?.message ?? body.detail ?? response.statusText);
  }
  return response.json();
}

export async function fetchKnowledge(params: Record<string, string> = {}): Promise<{ items: KnowledgeItem[]; total: number }> {
  const qs = new URLSearchParams(params).toString();
  return handle(await fetch(`/api/knowledge${qs ? `?${qs}` : ""}`, { headers: headers() }));
}

export async function fetchKnowledgeItem(id: string): Promise<KnowledgeItem> {
  return handle(await fetch(`/api/knowledge/${id}`, { headers: headers() }));
}

export async function createDraftFromTask(taskId: string): Promise<DraftFromTaskResponse> {
  return handle(
    await fetch(`/api/knowledge/drafts/from-task/${taskId}`, { method: "POST", headers: headers() })
  );
}

export async function runKnowledgeAgent(taskId: string): Promise<{ result: KnowledgeAgentOutput }> {
  return handle(
    await fetch("/api/agents/knowledge/run", {
      method: "POST",
      headers: headers(),
      body: JSON.stringify({ task_id: taskId }),
    })
  );
}

export async function updateKnowledge(id: string, body: Partial<KnowledgeItem>): Promise<KnowledgeItem> {
  return handle(
    await fetch(`/api/knowledge/${id}`, {
      method: "PUT",
      headers: headers(),
      body: JSON.stringify(body),
    })
  );
}

export async function approveKnowledge(id: string): Promise<KnowledgeItem> {
  return handle(
    await fetch(`/api/knowledge/${id}/approve`, {
      method: "POST",
      headers: headers(),
      body: JSON.stringify({}),
    })
  );
}

export async function rejectKnowledge(id: string): Promise<KnowledgeItem> {
  return handle(
    await fetch(`/api/knowledge/${id}/reject`, {
      method: "POST",
      headers: headers(),
      body: JSON.stringify({}),
    })
  );
}

export async function archiveKnowledge(id: string): Promise<KnowledgeItem> {
  return handle(
    await fetch(`/api/knowledge/${id}/archive`, {
      method: "POST",
      headers: headers(),
      body: JSON.stringify({}),
    })
  );
}

export async function newKnowledgeVersion(id: string, text: string): Promise<KnowledgeItem> {
  return handle(
    await fetch(`/api/knowledge/${id}/new-version`, {
      method: "POST",
      headers: headers(),
      body: JSON.stringify({ text }),
    })
  );
}

export async function reindexKnowledge(id: string): Promise<{ indexed: boolean; warning?: string }> {
  return handle(
    await fetch(`/api/knowledge/${id}/reindex`, { method: "POST", headers: headers() })
  );
}
