import type { FinalAnswerResponse, QuestionRecord } from "@/types/task";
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

export async function fetchMyQuestions(): Promise<QuestionRecord[]> {
  return handle(await fetch("/api/questions/my", { headers: headers() }));
}

export async function fetchQuestion(questionId: string): Promise<QuestionRecord> {
  return handle(await fetch(`/api/questions/${questionId}`, { headers: headers() }));
}

export async function fetchFinalAnswer(questionId: string): Promise<FinalAnswerResponse> {
  return handle(await fetch(`/api/questions/${questionId}/final-answer`, { headers: headers() }));
}

export async function submitClarificationForQuestion(
  taskId: string,
  clarificationResponse: string
): Promise<unknown> {
  return handle(
    await fetch(`/api/tasks/${taskId}/clarification-response`, {
      method: "POST",
      headers: headers(),
      body: JSON.stringify({ clarification_response: clarificationResponse }),
    })
  );
}
