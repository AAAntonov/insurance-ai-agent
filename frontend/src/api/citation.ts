import type { CitationAgentOutput, CitationRunResponse } from "@/types/citation";
import type { AnswerAgentOutput } from "@/types/answer";
import type { RetrievalAgentOutput } from "@/types/retrieval";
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

export async function runCitationAgent(body: {
  question: string;
  insurance_type: string;
  answer_result: AnswerAgentOutput;
  retrieval_result: RetrievalAgentOutput;
  question_id?: string;
}): Promise<CitationRunResponse> {
  return handle(
    await fetch("/api/agents/citation/run", {
      method: "POST",
      headers: headers(),
      body: JSON.stringify(body),
    })
  );
}

export async function runCitationPreview(body: {
  question: string;
  conversation_context?: string;
}): Promise<Record<string, unknown>> {
  return handle(
    await fetch("/api/pipeline/citation-preview", {
      method: "POST",
      headers: headers(),
      body: JSON.stringify(body),
    })
  );
}

export async function fetchCitationConfig(): Promise<Record<string, unknown>> {
  return handle(await fetch("/api/agents/citation/config", { headers: headers() }));
}

export type { CitationAgentOutput };
