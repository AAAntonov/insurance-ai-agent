import type {
  IndexStatus,
  RetrievalRunResponse,
  RetrievalSearchResult,
} from "@/types/retrieval";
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

export async function fetchIndexStatus(): Promise<IndexStatus> {
  return handle(await fetch("/api/retrieval/index/status", { headers: headers() }));
}

export async function rebuildIndex(): Promise<unknown> {
  return handle(await fetch("/api/retrieval/index/rebuild", { method: "POST", headers: headers() }));
}

export async function searchRetrieval(body: {
  query: string;
  insurance_type: string;
  search_mode?: string;
  max_results?: number;
}): Promise<RetrievalSearchResult> {
  return handle(
    await fetch("/api/retrieval/search", {
      method: "POST",
      headers: headers(),
      body: JSON.stringify(body),
    })
  );
}

export async function runRetrievalAgent(
  question: string,
  insurance_type: string
): Promise<RetrievalRunResponse> {
  return handle(
    await fetch("/api/agents/retrieval/run", {
      method: "POST",
      headers: headers(),
      body: JSON.stringify({ question, insurance_type, route: "retrieval" }),
    })
  );
}
