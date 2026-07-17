import { useEffect, useState } from "react";

import { fetchUsers } from "@/api/auth";
import { useAuth } from "@/context/AuthContext";
import { ROLE_LABELS, type UserPublic } from "@/types/auth";

export function LoginPage() {
  const { login } = useAuth();
  const [users, setUsers] = useState<UserPublic[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState<string | null>(null);

  useEffect(() => {
    fetchUsers()
      .then(setUsers)
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  const handleLogin = async (userId: string) => {
    setSubmitting(userId);
    setError(null);
    try {
      await login(userId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ошибка входа");
    } finally {
      setSubmitting(null);
    }
  };

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-gray-50">
        <p className="text-gray-500">Загрузка пользователей...</p>
      </div>
    );
  }

  if (error && users.length === 0) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-gray-50">
        <div className="rounded-lg border border-red-200 bg-white p-8 text-center shadow-sm">
          <h1 className="text-lg font-semibold text-red-700">Нет доступных пользователей</h1>
          <p className="mt-2 text-sm text-gray-600">{error}</p>
        </div>
      </div>
    );
  }

  if (users.length === 0) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-gray-50">
        <div className="rounded-lg border bg-white p-8 text-center shadow-sm">
          <h1 className="text-lg font-semibold text-gray-900">Нет активных пользователей</h1>
          <p className="mt-2 text-sm text-gray-600">
            Добавьте активных пользователей в файл data/users.json
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-gray-50 px-4">
      <div className="w-full max-w-md rounded-lg border bg-white p-8 shadow-sm">
        <h1 className="text-xl font-semibold text-gray-900">Вход в систему</h1>
        <p className="mt-1 text-sm text-gray-500">Выберите пользователя для прототипного входа</p>

        {error && (
          <div className="mt-4 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            {error}
          </div>
        )}

        <ul className="mt-6 space-y-2">
          {users.map((user) => (
            <li key={user.id}>
              <button
                type="button"
                disabled={submitting !== null}
                onClick={() => handleLogin(user.id)}
                className="w-full rounded-lg border border-gray-200 px-4 py-3 text-left transition hover:border-blue-300 hover:bg-blue-50 disabled:opacity-50"
              >
                <div className="font-medium text-gray-900">{user.name}</div>
                <div className="text-sm text-gray-500">{user.email}</div>
                <div className="mt-1 text-xs text-blue-600">{ROLE_LABELS[user.role]}</div>
              </button>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
