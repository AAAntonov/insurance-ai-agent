import { SESSION_TOKEN_KEY } from "@/types/auth";

function authHeaders(): HeadersInit {
  const token = localStorage.getItem(SESSION_TOKEN_KEY);
  return token ? { "X-Session-Token": token, "Content-Type": "application/json" } : { "Content-Type": "application/json" };
}

export async function submitFeedback(questionId: string, rating: "positive" | "negative", reason?: string): Promise<void> {
  const response = await fetch("/api/feedback", {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify({ question_id: questionId, rating, reason }),
  });
  if (!response.ok) throw new Error("Не удалось отправить оценку");
}
