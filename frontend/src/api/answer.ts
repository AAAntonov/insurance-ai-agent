import type {
  AnswerPreviewResponse,
  AnswerRunResponse,
} from "@/types/answer";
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

export async function runAnswerAgent(body: {
  question: string;
  insurance_type: string;
  topic?: string;
  conversation_context?: string;
  retrieval_result: RetrievalAgentOutput;
  question_id?: string;
}): Promise<AnswerRunResponse> {
  return handle(
    await fetch("/api/agents/answer/run", {
      method: "POST",
      headers: headers(),
      body: JSON.stringify(body),
    })
  );
}

export async function runAnswerPreview(body: {
  question: string;
  conversation_context?: string;
}): Promise<AnswerPreviewResponse> {
  return handle(
    await fetch("/api/pipeline/answer-preview", {
      method: "POST",
      headers: headers(),
      body: JSON.stringify(body),
    })
  );
}

export async function fetchAnswerConfig(): Promise<Record<string, unknown>> {
  return handle(await fetch("/api/agents/answer/config", { headers: headers() }));
}
