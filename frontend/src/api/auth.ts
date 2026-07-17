import type { LoginResponse, UserPublic } from "@/types/auth";
import { SESSION_TOKEN_KEY } from "@/types/auth";

const AUTH_HEADERS = (): HeadersInit => {
  const token = localStorage.getItem(SESSION_TOKEN_KEY);
  return token ? { "X-Session-Token": token } : {};
};

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const detail = body.detail ?? response.statusText;
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return response.json() as Promise<T>;
}

export async function fetchUsers(): Promise<UserPublic[]> {
  const response = await fetch("/api/auth/users");
  return handleResponse<UserPublic[]>(response);
}

export async function login(userId: string): Promise<LoginResponse> {
  const response = await fetch("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ user_id: userId }),
  });
  return handleResponse<LoginResponse>(response);
}

export async function fetchMe(): Promise<UserPublic> {
  const response = await fetch("/api/auth/me", {
    headers: AUTH_HEADERS(),
  });
  return handleResponse<UserPublic>(response);
}

export async function logout(): Promise<void> {
  const response = await fetch("/api/auth/logout", {
    method: "POST",
    headers: AUTH_HEADERS(),
  });
  await handleResponse<{ message: string }>(response);
}
