export type UserRole = "employee" | "methodologist" | "admin";

export interface UserPublic {
  id: string;
  name: string;
  email: string;
  role: UserRole;
  insurance_types: string[];
}

export interface LoginResponse {
  session_token: string;
  user: UserPublic;
}

export const SESSION_TOKEN_KEY = "session_token";

export const ROLE_LABELS: Record<UserRole, string> = {
  employee: "Сотрудник",
  methodologist: "Методолог",
  admin: "Администратор",
};

export interface NavSection {
  id: string;
  label: string;
  roles: UserRole[];
}

export const NAV_SECTIONS: NavSection[] = [
  { id: "chat", label: "Чат", roles: ["employee"] },
  { id: "my-questions", label: "Мои вопросы", roles: ["employee"] },
  { id: "tasks", label: "Задачи", roles: ["methodologist"] },
  { id: "dashboard", label: "Dashboard", roles: ["admin", "methodologist"] },
  { id: "documents", label: "Документы", roles: ["admin"] },
  { id: "knowledge", label: "База знаний", roles: ["admin"] },
  { id: "runtime", label: "Runtime runs", roles: ["admin"] },
  { id: "agent-builder", label: "Конструктор агентов", roles: ["admin"] },
  { id: "settings", label: "Настройки", roles: ["admin"] },
];

export function canAccessSection(role: UserRole, section: NavSection): boolean {
  if (role === "admin") return true;
  return section.roles.includes(role);
}

export const STATUS_LABELS: Record<string, string> = {
  created: "Создан",
  running: "Обработка",
  waiting_for_clarification: "Ожидание уточнения",
  waiting_for_methodologist: "У методолога",
  completed: "Завершён",
  unsupported: "Не поддерживается",
  failed: "Ошибка",
  cancelled: "Отменён",
};
