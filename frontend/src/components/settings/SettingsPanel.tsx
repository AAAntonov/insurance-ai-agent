import { useCallback, useEffect, useState } from "react";

import {
  createBackup,
  fetchBackups,
  fetchSettingsSummary,
  restoreBackup,
  testLlmConnection,
  updateLlmSettings,
  type SettingsSummary,
} from "@/api/settings";

const MOCK_AGENTS = [
  "router",
  "retrieval",
  "answer",
  "citation",
  "quality",
  "knowledge",
] as const;

export function SettingsPanel() {
  const [summary, setSummary] = useState<SettingsSummary | null>(null);
  const [backups, setBackups] = useState<Array<{ backup_id: string; created_at: string; size_bytes: number }>>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const [apiKey, setApiKey] = useState("");
  const [defaultModel, setDefaultModel] = useState("");
  const [demoMode, setDemoMode] = useState(true);
  const [mockModes, setMockModes] = useState<Record<string, boolean>>({});
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [s, b] = await Promise.all([fetchSettingsSummary(), fetchBackups()]);
      setSummary(s);
      setBackups(b);
      setDefaultModel(s.default_model);
      setDemoMode(s.demo_mode);
      const modes: Record<string, boolean> = {};
      for (const name of MOCK_AGENTS) {
        modes[name] = s.agents[name]?.mock_mode ?? true;
      }
      setMockModes(modes);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка загрузки");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleSaveLlm = async () => {
    setSaving(true);
    setMessage(null);
    setError(null);
    try {
      await updateLlmSettings({
        openrouter_api_key: apiKey.trim() || undefined,
        default_model: defaultModel,
        demo_mode: demoMode,
        router_mock_mode: mockModes.router,
        retrieval_mock_mode: mockModes.retrieval,
        answer_mock_mode: mockModes.answer,
        citation_mock_mode: mockModes.citation,
        quality_mock_mode: mockModes.quality,
        knowledge_mock_mode: mockModes.knowledge,
      });
      setApiKey("");
      setMessage("Настройки LLM сохранены. Перезапустите backend, если подключение не обновилось сразу.");
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка сохранения");
    } finally {
      setSaving(false);
    }
  };

  const handleTestLlm = async () => {
    setTesting(true);
    setError(null);
    try {
      const result = await testLlmConnection();
      setMessage(
        result.mode === "mock"
          ? "Mock mode — внешний API не вызывается"
          : `Подключение OK (${result.openrouter_model ?? result.model ?? "LLM"})`
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка проверки");
    } finally {
      setTesting(false);
    }
  };

  const handleBackup = async () => {
    setMessage(null);
    try {
      const result = await createBackup();
      setMessage(result.message);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка");
    }
  };

  const handleRestore = async (id: string) => {
    if (!window.confirm(`Восстановить из копии ${id}? Текущее состояние будет сохранено автоматически.`)) return;
    try {
      const result = await restoreBackup(id);
      setMessage(result.message);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Ошибка восстановления");
    }
  };

  if (loading) return <p className="text-sm text-gray-500">Загрузка настроек...</p>;
  if (!summary) return <p className="text-sm text-red-600">{error}</p>;

  return (
    <div className="space-y-6">
      {message && <p className="text-sm text-green-700">{message}</p>}
      {error && <p className="text-sm text-red-600">{error}</p>}

      <section className="rounded-lg border bg-white p-4">
        <h3 className="font-medium">Подключение LLM (OpenRouter)</h3>
        <p className="mt-1 text-sm text-gray-500">
          Ключ OpenRouter сохраняется в `.env` локально и не отображается после сохранения.
          Получить ключ: openrouter.ai/keys
        </p>
        <dl className="mt-3 grid gap-2 text-sm md:grid-cols-2">
          <div>
            <dt className="text-gray-500">Статус ключа</dt>
            <dd>{summary.llm?.api_key_configured ? "Настроен" : "Не задан"}</dd>
          </div>
          <div>
            <dt className="text-gray-500">Подсказка</dt>
            <dd>{summary.llm?.api_key_hint ?? "—"}</dd>
          </div>
        </dl>
        <div className="mt-4 grid gap-3 md:grid-cols-2">
          <div>
            <label className="text-sm text-gray-600">API-ключ OpenRouter</label>
            <input
              type="password"
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              placeholder="sk-or-..."
              className="mt-1 w-full rounded border px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="text-sm text-gray-600">Модель по умолчанию</label>
            <select
              value={defaultModel}
              onChange={(e) => setDefaultModel(e.target.value)}
              className="mt-1 w-full rounded border px-3 py-2 text-sm"
            >
              {summary.available_models.map((m) => (
                <option key={m} value={m}>{m}</option>
              ))}
            </select>
          </div>
        </div>
        <label className="mt-3 flex items-center gap-2 text-sm">
          <input type="checkbox" checked={demoMode} onChange={(e) => setDemoMode(e.target.checked)} />
          Demo mode (все mock, без внешнего API)
        </label>
        <div className="mt-3 grid gap-2 sm:grid-cols-2 md:grid-cols-3">
          {MOCK_AGENTS.map((agent) => (
            <label key={agent} className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={mockModes[agent] ?? false}
                disabled={demoMode}
                onChange={(e) => setMockModes((prev) => ({ ...prev, [agent]: e.target.checked }))}
              />
              {agent} — mock
            </label>
          ))}
        </div>
        <div className="mt-4 flex flex-wrap gap-2">
          <button
            type="button"
            onClick={handleSaveLlm}
            disabled={saving}
            className="rounded bg-blue-600 px-4 py-2 text-sm text-white disabled:opacity-50"
          >
            {saving ? "Сохранение..." : "Сохранить LLM"}
          </button>
          <button
            type="button"
            onClick={handleTestLlm}
            disabled={testing}
            className="rounded border px-4 py-2 text-sm disabled:opacity-50"
          >
            {testing ? "Проверка..." : "Проверить подключение"}
          </button>
        </div>
      </section>

      <section className="rounded-lg border bg-white p-4">
        <h3 className="font-medium">Приложение</h3>
        <dl className="mt-2 grid gap-2 text-sm md:grid-cols-2">
          <div><dt className="text-gray-500">Название</dt><dd>{summary.app.name}</dd></div>
          <div><dt className="text-gray-500">Graph version</dt><dd>{summary.graph_version ?? "—"}</dd></div>
        </dl>
      </section>

      <section className="rounded-lg border bg-white p-4">
        <div className="flex items-center justify-between">
          <h3 className="font-medium">Резервные копии</h3>
          <button type="button" onClick={handleBackup} className="rounded bg-blue-600 px-3 py-1 text-sm text-white">
            Создать backup
          </button>
        </div>
        {backups.length === 0 ? (
          <p className="mt-2 text-sm text-gray-500">Копий пока нет</p>
        ) : (
          <ul className="mt-2 space-y-2 text-sm">
            {backups.map((b) => (
              <li key={b.backup_id} className="flex items-center justify-between rounded bg-gray-50 p-2">
                <span>{b.backup_id} · {(b.size_bytes / 1024).toFixed(1)} KB</span>
                <button type="button" className="text-blue-600" onClick={() => handleRestore(b.backup_id)}>
                  Восстановить
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
