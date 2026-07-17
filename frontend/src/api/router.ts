import type {
  RouterAgentOutput,
  RouterConfigResponse,
  RouterRunResponse,
} from "@/types/router";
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

export async function runRouterAgent(
  question: string,
  conversationContext = ""
): Promise<RouterRunResponse> {
  const response = await fetch("/api/agents/router/run", {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify({ question, conversation_context: conversationContext }),
  });
  return handleResponse<RouterRunResponse>(response);
}

export async function fetchRouterConfig(): Promise<RouterConfigResponse> {
  const response = await fetch("/api/agents/router/config", {
    headers: authHeaders(),
  });
  return handleResponse<RouterConfigResponse>(response);
}

export type { RouterAgentOutput, RouterConfigResponse, RouterRunResponse };
