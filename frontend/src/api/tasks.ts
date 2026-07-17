import type { Task, TaskListResponse, TaskPriority, TaskStatus } from "@/types/task";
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

export async function fetchTasks(params: Record<string, string> = {}): Promise<TaskListResponse> {
  const qs = new URLSearchParams(params).toString();
  return handle(await fetch(`/api/tasks${qs ? `?${qs}` : ""}`, { headers: headers() }));
}

export async function fetchTask(taskId: string): Promise<Task> {
  return handle(await fetch(`/api/tasks/${taskId}`, { headers: headers() }));
}

export async function claimTask(taskId: string): Promise<Task> {
  return handle(
    await fetch(`/api/tasks/${taskId}/claim`, { method: "POST", headers: headers() })
  );
}

export async function releaseTask(taskId: string): Promise<Task> {
  return handle(
    await fetch(`/api/tasks/${taskId}/release`, { method: "POST", headers: headers() })
  );
}

export async function assignTask(taskId: string, methodologistId: string): Promise<Task> {
  return handle(
    await fetch(`/api/tasks/${taskId}/assign`, {
      method: "POST",
      headers: headers(),
      body: JSON.stringify({ methodologist_id: methodologistId }),
    })
  );
}

export async function saveDraft(
  taskId: string,
  body: { answer: string; short_answer: string; expert_comment?: string }
): Promise<Task> {
  return handle(
    await fetch(`/api/tasks/${taskId}/draft`, {
      method: "PUT",
      headers: headers(),
      body: JSON.stringify(body),
    })
  );
}

export async function submitAnswer(
  taskId: string,
  body: { answer: string; short_answer: string; expert_comment?: string; is_expert_opinion?: boolean }
): Promise<Task> {
  return handle(
    await fetch(`/api/tasks/${taskId}/answer`, {
      method: "POST",
      headers: headers(),
      body: JSON.stringify(body),
    })
  );
}

export async function requestClarification(
  taskId: string,
  clarificationQuestion: string
): Promise<Task> {
  return handle(
    await fetch(`/api/tasks/${taskId}/request-clarification`, {
      method: "POST",
      headers: headers(),
      body: JSON.stringify({ clarification_question: clarificationQuestion }),
    })
  );
}

export async function submitClarificationResponse(
  taskId: string,
  clarificationResponse: string
): Promise<Task> {
  return handle(
    await fetch(`/api/tasks/${taskId}/clarification-response`, {
      method: "POST",
      headers: headers(),
      body: JSON.stringify({ clarification_response: clarificationResponse }),
    })
  );
}

export async function closeTask(taskId: string, comment?: string): Promise<Task> {
  return handle(
    await fetch(`/api/tasks/${taskId}/close`, {
      method: "POST",
      headers: headers(),
      body: JSON.stringify({ comment }),
    })
  );
}

export async function changePriority(taskId: string, priority: TaskPriority): Promise<Task> {
  return handle(
    await fetch(`/api/tasks/${taskId}/priority`, {
      method: "POST",
      headers: headers(),
      body: JSON.stringify({ priority }),
    })
  );
}

export async function changeStatus(taskId: string, status: TaskStatus): Promise<Task> {
  return handle(
    await fetch(`/api/tasks/${taskId}/status`, {
      method: "POST",
      headers: headers(),
      body: JSON.stringify({ status }),
    })
  );
}
