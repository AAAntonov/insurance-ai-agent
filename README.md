# Insurance AI Agent — MVP

Локальная многоагентная AI-платформа для помощи сотрудникам урегулирования страховых случаев (ОСАГО, КАСКО, ДМС).

**Стек:** FastAPI · LangGraph · React · FAISS · JSON/YAML файловое хранилище  
**Без:** SQL · Redis · Celery · обязательного Docker

## Архитектура

```
Сотрудник → Чат (Runtime) → Router → Retrieval → Answer → Citation → Quality
                ↓                              ↓
         Уточнение / Эскалация          База знаний (методолог)
```

- **Runtime** выполняет граф из `graphs/active_graph.yaml`
- **Retrieval** ищет по документам и знаниям (FAISS + keyword hybrid)
- **Tasks** — очередь методолога с human-in-the-loop
- **Knowledge** — черновики → одобрение → reindex
- **Dashboard** — аналитика из JSON/JSONL + кэш

## Роли

| Роль | Интерфейс |
|------|-----------|
| employee | Чат, Мои вопросы, feedback |
| methodologist | Задачи, ограниченный Dashboard |
| admin | Документы, Knowledge, Agent Builder, Runtime, Settings, полный Dashboard |

## Требования

- Python 3.11+
- Node.js 20+
- 4+ GB RAM (FAISS на CPU)
- OpenRouter API key (только для real mode, https://openrouter.ai/keys)

## Установка

```powershell
# Backend
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt

# Frontend
cd ..\frontend
npm install

# Конфигурация
cd ..
Copy-Item .env.example .env
```

## Быстрый запуск (Windows)

```powershell
start_demo.bat      # backend + frontend в DEMO mode
start_backend.bat   # только backend
start_frontend.bat  # только frontend
run_tests.bat       # все тесты
```

Аналоги для shell: `start_demo.sh`, `run-all-tests.sh`

## Без Node.js (только Python)

Если Node.js установить нельзя — используйте **встроенный чат** в backend:

```powershell
start_backend.bat
```

Откройте в браузере: **http://localhost:8000/app**

- Вход: выберите пользователя (например, Анна Смирнова — emp-001)
- Задайте вопрос в чате
- API-документация: http://localhost:8000/docs

Node.js нужен только для полного React-интерфейса (Agent Builder, Dashboard с графиками).

## Demo mode

```env
DEMO_MODE=true
ROUTER_MOCK_MODE=true
RETRIEVAL_MOCK_MODE=true
ANSWER_MOCK_MODE=true
CITATION_MOCK_MODE=true
QUALITY_MOCK_MODE=true
KNOWLEDGE_MOCK_MODE=true
```

В demo mode приложение работает без внешнего API. Заполнить данные:

```powershell
cd backend
python scripts/seed_demo_data.py
python scripts/seed_demo_data.py --reset --confirm  # откат demo-данных
```

## Real mode

1. Установите `OPENROUTER_API_KEY` в `.env` или через Admin → **Настройки**
2. Отключите `DEMO_MODE` и mock-флаги
3. Проверьте `GET /api/health/details` и `/api/settings/summary`

## Загрузка документов

Admin → **Документы** → загрузка PDF/DOCX/MD/TXT (до 20 МБ) → индексация.

API: `POST /api/documents` (multipart), `POST /api/documents/{id}/reindex`

## Тесты

```powershell
run-backend-tests.bat    # pytest
run-frontend-tests.bat   # vitest
run-all-tests.bat
```

## Структура проекта

```
backend/app/     — API, agents, runtime, retrieval, dashboard
frontend/src/    — React UI
config/          — YAML конфигурация
data/            — JSON хранилище
graphs/          — active graph + versions
documents/       — файлы документов
prompts/         — промпты агентов
runtime/         — checkpoints, runs, events
docs/            — документация
```

## API

- `GET /api/health` — liveness
- `GET /api/health/details` — startup validation (без секретов)
- `GET /api/settings/summary` — admin settings
- `POST /api/admin/backup` — ZIP backup data/config/graphs
- `POST /api/runtime/runs` — запуск workflow
- См. `docs/API_OVERVIEW.md`

## Troubleshooting

| Проблема | Решение |
|----------|---------|
| Backend не стартует | Проверьте `GET /api/health/details`, YAML в `config/` |
| Индекс пуст | Admin → Retrieval rebuild или `POST /api/retrieval/index/rebuild` |
| PermissionError на Windows | Atomic write с fallback уже встроен; проверьте права на `data/` |
| 401 в UI | Перелогиньтесь; сессия in-memory, сбрасывается при restart |

## Ограничения MVP

- In-memory сессии (не для production)
- Один процесс backend
- Mock embeddings в demo mode
- Нет OCR, email, WebSocket, SSO
- См. `docs/KNOWN_LIMITATIONS.md`

## Документация

- `docs/PROJECT.md` — обзор
- `docs/FUNCTIONALITY.md` — описание текущего функционала
- `docs/ARCHITECTURE.md` — архитектура
- `docs/RUNBOOK.md` — эксплуатация
- `docs/TESTING.md` — тестирование
- `docs/DEMO_SCENARIOS.md` — сценарии демо
- `docs/ACCEPTANCE_CHECKLIST.md` — чеклист MVP
