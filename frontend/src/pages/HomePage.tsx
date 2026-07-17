import { AnswerTestPanel } from "@/components/answer/AnswerTestPanel";
import { DashboardPanel } from "@/components/dashboard/DashboardPanel";
import { DocumentsPanel } from "@/components/documents/DocumentsPanel";
import { GraphRunPanel } from "@/components/agent-builder/GraphRunPanel";
import { CitationTestPanel } from "@/components/citation/CitationTestPanel";
import { KnowledgeBasePanel } from "@/components/knowledge/KnowledgeBasePanel";
import { EmployeeChatPanel, RuntimeAdminPanel } from "@/components/runtime/RuntimePanels";
import { MyQuestionsPanel } from "@/components/questions/MyQuestionsPanel";
import { QualityTestPanel } from "@/components/quality/QualityTestPanel";
import { RouterTestPanel } from "@/components/router/RouterTestPanel";
import { RetrievalAdminPanel, RetrievalTestPanel } from "@/components/retrieval/RetrievalPanels";
import { SettingsPanel } from "@/components/settings/SettingsPanel";
import { TaskQueuePanel } from "@/components/tasks/TaskQueuePanel";
import { useAuth } from "@/context/AuthContext";
import { AgentBuilderPage } from "@/pages/AgentBuilderPage";
import { ROLE_LABELS } from "@/types/auth";

const SECTION_DESCRIPTIONS: Record<string, string> = {
  chat: "Задайте вопрос — система выполнит полный workflow агентов.",
  "my-questions": "История ваших вопросов и ответов.",
  tasks: "Очередь задач методолога по вашим направлениям страхования.",
  dashboard: "Панель администратора и мониторинг системы.",
  documents: "Загрузка и управление нормативными документами.",
  knowledge: "Управление экспертными знаниями, версиями и индексацией.",
  runtime: "Мониторинг запусков LangGraph workflow.",
  "agent-builder": "Редактирование графа агентов, промптов и маршрутов.",
  settings: "Безопасный обзор конфигурации и резервное копирование.",
};

function SectionHeader({ sectionId }: { sectionId: string }) {
  const { visibleSections } = useAuth();
  const label = visibleSections.find((s) => s.id === sectionId)?.label ?? sectionId;
  return (
    <div>
      <h2 className="text-lg font-semibold text-gray-900">{label}</h2>
      <p className="mt-2 text-gray-600">{SECTION_DESCRIPTIONS[sectionId] ?? ""}</p>
    </div>
  );
}

export function HomePage() {
  const { user, logout, visibleSections, activeSection, setActiveSection } = useAuth();

  if (!user) return null;

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="border-b bg-white px-6 py-4">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-xl font-semibold text-gray-900">Insurance AI Agent</h1>
            <p className="text-sm text-gray-500">
              {user.name} · {ROLE_LABELS[user.role]}
              {user.insurance_types.length > 0 && (
                <span> · {user.insurance_types.join(", ")}</span>
              )}
            </p>
          </div>
          <button
            type="button"
            onClick={() => logout()}
            className="rounded-md border border-gray-300 px-4 py-2 text-sm text-gray-700 hover:bg-gray-100"
          >
            Выйти
          </button>
        </div>
      </header>

      <div className="flex">
        <nav className="w-56 shrink-0 border-r bg-white p-4">
          <ul className="space-y-1">
            {visibleSections.map((section) => (
              <li key={section.id}>
                <button
                  type="button"
                  onClick={() => setActiveSection(section.id)}
                  className={`w-full rounded-md px-3 py-2 text-left text-sm ${
                    activeSection === section.id
                      ? "bg-blue-50 font-medium text-blue-700"
                      : "text-gray-700 hover:bg-gray-100"
                  }`}
                >
                  {section.label}
                </button>
              </li>
            ))}
          </ul>
        </nav>

        <main className="flex-1 p-6">
          {activeSection === "chat" && (
            <div className="space-y-4">
              <SectionHeader sectionId="chat" />
              <EmployeeChatPanel />
            </div>
          )}

          {activeSection === "my-questions" && (
            <div className="space-y-4">
              <SectionHeader sectionId="my-questions" />
              <MyQuestionsPanel />
            </div>
          )}

          {activeSection === "tasks" && (
            <div className="space-y-4">
              <SectionHeader sectionId="tasks" />
              <TaskQueuePanel />
            </div>
          )}

          {activeSection === "dashboard" && (
            <div className="space-y-4">
              <SectionHeader sectionId="dashboard" />
              <DashboardPanel />
            </div>
          )}

          {activeSection === "documents" && (
            <div className="space-y-4">
              <SectionHeader sectionId="documents" />
              <DocumentsPanel />
            </div>
          )}

          {activeSection === "knowledge" && (
            <div className="space-y-4">
              <SectionHeader sectionId="knowledge" />
              <KnowledgeBasePanel />
            </div>
          )}

          {activeSection === "runtime" && (
            <div className="space-y-4">
              <SectionHeader sectionId="runtime" />
              <RuntimeAdminPanel />
            </div>
          )}

          {activeSection === "settings" && (
            <div className="space-y-4">
              <SectionHeader sectionId="settings" />
              <SettingsPanel />
            </div>
          )}

          {activeSection === "agent-builder" && (
            <div className="flex flex-col gap-4">
              <SectionHeader sectionId="agent-builder" />
              <AgentBuilderPage />
              <details className="rounded border bg-white p-3">
                <summary className="cursor-pointer text-sm font-medium text-gray-700">
                  Технические панели (тесты агентов)
                </summary>
                <div className="mt-4 space-y-4">
                  <GraphRunPanel />
                  <RouterTestPanel />
                  <RetrievalAdminPanel />
                  <RetrievalTestPanel />
                  <AnswerTestPanel />
                  <CitationTestPanel />
                  <QualityTestPanel />
                </div>
              </details>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
