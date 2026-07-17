import type { QualityRunResponse } from "@/types/quality";
import type { AnswerAgentOutput } from "@/types/answer";
import type { CitationAgentOutput } from "@/types/citation";
import type { RetrievalAgentOutput } from "@/types/retrieval";
import type { RouterAgentOutput } from "@/types/router";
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

export async function runQualityAgent(body: {
  question: string;
  router_result: RouterAgentOutput;
  retrieval_result: RetrievalAgentOutput;
  answer_result: AnswerAgentOutput;
  citation_result: CitationAgentOutput;
}): Promise<QualityRunResponse> {
  return handle(
    await fetch("/api/agents/quality/run", {
      method: "POST",
      headers: headers(),
      body: JSON.stringify(body),
    })
  );
}

export async function runQualityPreview(body: {
  question: string;
  conversation_context?: string;
}): Promise<Record<string, unknown>> {
  return handle(
    await fetch("/api/pipeline/quality-preview", {
      method: "POST",
      headers: headers(),
      body: JSON.stringify(body),
    })
  );
}
