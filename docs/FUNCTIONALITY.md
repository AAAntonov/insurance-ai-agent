# Описание функционала Insurance AI Agent (MVP)

Документ описывает, **как работает система сейчас** — с точки зрения пользователя, бизнес-процессов и технической логики.

**Версия:** MVP (локальная установка)  
**Дата:** июль 2026

---

## 1. Назначение системы

Insurance AI Agent — локальная многоагентная платформа для сотрудников урегулирования страховых случаев (ОСАГО, КАСКО, ДМС).

Система помогает:

- отвечать на вопросы по нормативным документам и внутренним правилам;
- находить релевантные фрагменты документов (RAG);
- проверять качество ответа автоматически;
- эскалировать сложные вопросы методологам;
- накапливать одобренные знания для повторного использования.

**Стек:** FastAPI + LangGraph (backend), React (frontend), FAISS (поиск), JSON/YAML (хранение), OpenRouter (LLM в real mode).

---

## 2. Роли пользователей

| Роль | Кто это | Что может делать |
|------|---------|------------------|
| **employee** (сотрудник) | Специалист урегулирования | Задавать вопросы в чате, смотреть историю своих вопросов, отвечать на уточнения, оставлять feedback |
| **methodologist** (методолог) | Эксперт по продукту | Работать с очередью задач, отвечать на эскалированные вопросы, управлять базой знаний (API), смотреть Dashboard по своим продуктам |
| **admin** (администратор) | Администратор системы | Всё выше + документы, индексация, конструктор агентов, runtime, настройки LLM, backup, полный Dashboard |

**Вход в систему:** выбор пользователя по ID (пароль в MVP не используется). Сессия хранится в памяти backend и сбрасывается при его перезапуске.

### Тестовые пользователи

| ID | Имя | Роль |
|----|-----|------|
| emp-001 | Анна Смирнова | employee |
| meth-001 | Дмитрий Волков | methodologist (ОСАГО) |
| meth-002 | Елена Кузнецова | methodologist (КАСКО) |
| admin-001 | Сергей Орлов | admin |

---

## 3. Интерфейсы: два способа работы

### 3.1. Полный React-интерфейс (рекомендуется)

- URL: **http://localhost:5173**
- Требует Node.js
- Все разделы по ролям: чат, задачи, dashboard, документы, база знаний, конструктор агентов, настройки

### 3.2. Встроенный чат (только Python)

- URL: **http://localhost:8000/app**
- Не требует Node.js
- Упрощённый чат для сотрудника: вход, вопрос, статус, ответ
- Swagger API: **http://localhost:8000/docs**

Корневой URL `/` перенаправляет на `/app`.

---

## 4. Разделы интерфейса

| Раздел | Роли | Назначение |
|--------|------|------------|
| **Чат** | employee | Основной сценарий: вопрос → workflow агентов → ответ или эскалация |
| **Мои вопросы** | employee | История вопросов и финальных ответов |
| **Задачи** | methodologist | Очередь эскалированных вопросов, ответ методолога |
| **Dashboard** | methodologist, admin | Метрики, графики, аналитика (у методолога — только его продукты) |
| **Документы** | admin | Загрузка PDF/DOCX/MD/TXT, архивирование, переиндексация |
| **База знаний** | admin | Черновики, модерация, версии, reindex в поиск |
| **Runtime runs** | admin | Мониторинг и отладка выполнения workflow |
| **Конструктор агентов** | admin | Визуальный редактор графа + тестовые панели агентов |
| **Настройки** | admin | OpenRouter, demo/mock, backup/restore |

---

## 5. Главный сценарий: чат сотрудника

### 5.1. Что происходит при отправке вопроса

1. Сотрудник вводит вопрос и нажимает «Отправить».
2. Frontend вызывает `POST /api/runtime/runs` с текстом вопроса.
3. Backend создаёт **run** (запуск workflow) и выполняет граф агентов из `graphs/active_graph.yaml`.
4. UI опрашивает статус run каждые ~1,5 секунды, пока не получит финальный статус или паузу.
5. Результат сохраняется в `data/questions.json` и в `runtime/runs/`.

**Защита от двойной отправки:** frontend передаёт `idempotency_key` (UUID), чтобы один клик не создавал несколько run.

### 5.2. Цепочка агентов (happy path)

```mermaid
flowchart LR
    A[Вопрос сотрудника] --> B[Router]
    B --> C[Retrieval]
    C --> D[Answer]
    D --> E[Citation]
    E --> F[Quality]
    F --> G[Employee Answer]
    G --> H[Ответ сотруднику]
```

| Агент | Что делает |
|-------|------------|
| **Router** | Определяет тип страхования (ОСАГО/КАСКО/ДМС), тему, маршрут: поиск / уточнение / методолог / не поддерживается |
| **Retrieval** | Ищет релевантные фрагменты в документах и базе знаний (FAISS + keyword hybrid) |
| **Answer** | Формирует черновик ответа на основе найденных источников |
| **Citation** | Привязывает ответ к конкретным фрагментам документов |
| **Quality** | Оценивает качество по scorecard: можно выдать, повторить поиск/ответ, уточнить, эскалировать |
| **Employee Answer** | Финализирует ответ для сотрудника |

### 5.3. Решения Quality Agent

После проверки качества workflow может пойти по разным веткам:

| Решение | Что происходит |
|---------|----------------|
| `deliver_answer` | Ответ выдаётся сотруднику |
| `ask_clarification` | Система просит уточнение → пауза → сотрудник отвечает → workflow продолжается |
| `retry_retrieval` | Повторный поиск (до 2 попыток) |
| `retry_answer` | Повторная генерация ответа (до 2 попыток) |
| `escalate_methodologist` | Создаётся задача методологу → пауза до ответа эксперта |
| `unsupported` | Вопрос не поддерживается системой |
| `fail` | Критическая ошибка pipeline |

### 5.4. Сценарий с уточнением

```mermaid
flowchart TD
    Q[Quality: ask_clarification] --> W[clarification_wait — пауза]
    W --> R[Сотрудник отвечает через resume]
    R --> RT[Router снова]
    RT --> P[Дальше по pipeline]
```

Максимум циклов уточнения: **3** (настраивается в `config/runtime.yaml`).

### 5.5. Сценарий с методологом

```mermaid
flowchart TD
    Q[Quality: escalate] --> T[create_methodologist_task]
    T --> H[human_wait — пауза]
    H --> M[Методолог отвечает в Задачах]
    M --> K[Knowledge Agent]
    K --> A[employee_answer]
    A --> E[Ответ сотруднику]
```

- Задача попадает в очередь методолога с полным контекстом (router, retrieval, answer, citation, quality).
- После ответа методолога Knowledge Agent может предложить обновление базы знаний.
- Run возобновляется (`POST /api/runtime/runs/{id}/resume`), когда задача получает статус `answered` или `closed`.

---

## 6. Статусы выполнения (Runtime Run)

| Статус | Значение для пользователя |
|--------|----------------------------|
| `running` | Workflow выполняется |
| `waiting_for_clarification` | Нужен ответ на уточняющий вопрос |
| `waiting_for_methodologist` | Вопрос передан методологу |
| `completed` | Есть финальный ответ |
| `unsupported` | Вопрос вне компетенции системы |
| `failed` | Ошибка выполнения |
| `cancelled` | Run отменён |

### Операции над run

| Действие | Кто | API |
|----------|-----|-----|
| Создать | employee | `POST /api/runtime/runs` |
| Посмотреть | владелец / admin | `GET /api/runtime/runs/{id}` |
| Возобновить | владелец / admin | `POST /api/runtime/runs/{id}/resume` |
| Отменить | владелец / admin | `POST /api/runtime/runs/{id}/cancel` |
| Повторить с узла | admin | `POST /api/runtime/runs/{id}/retry` |

Данные run хранятся в `runtime/runs/`, checkpoint'ы — в `runtime/checkpoints/`, события — в `runtime/events/`.

---

## 7. Документы и поиск (RAG)

### 7.1. Загрузка документов

**Кто:** admin  
**Форматы:** PDF, DOCX, MD, TXT  
**Лимит:** 20 МБ на файл  
**Хранение:** `documents/{тип_страхования}/`  
**Метаданные:** `data/documents.json`

### 7.2. Индексация

- Документ разбивается на chunks (размер ~1000 символов, overlap ~200).
- Строится FAISS-индекс + keyword-индекс для гибридного поиска.
- Индекс лежит в `indexes/`.
- Веса: semantic 0.7 + keyword 0.3, top_k = 5.

### 7.3. Операции admin

- Загрузить документ
- Архивировать
- Переиндексировать один документ
- Полная пересборка индекса (`POST /api/retrieval/index/rebuild`)

### 7.4. Embeddings

- **Real mode:** OpenRouter (`openai/text-embedding-3-small`)
- **Demo/mock mode:** детерминированные mock-embeddings (без внешнего API)

---

## 8. Задачи методолога

**Хранилище:** `data/tasks.json`

### Жизненный цикл задачи

```
new → assigned → in_progress → waiting_for_clarification → answered → closed
                                                          ↘ cancelled
```

### Приоритеты и SLA

| Приоритет | SLA (часы) |
|-----------|------------|
| low | 72 |
| normal | 24 |
| high | 8 |
| critical | 2 |

### Типичный workflow методолога

1. Открыть раздел **Задачи**
2. Взять задачу (`claim`)
3. Изучить контекст (вопрос, результаты агентов)
4. Написать ответ или запросить уточнение у сотрудника
5. Закрыть задачу

Группы методологов (`osago_team`, `kasko_team`, `dms_team`) привязаны к типам страхования в `config/methodologist_groups.yaml`.

---

## 9. База знаний

**Хранилище:** `data/knowledge.json` + markdown-файлы в `knowledge/`

### Типы записей

`expert_explanation`, `faq`, `rule`, `exception`, `temporary_rule`, `process_instruction`

### Жизненный цикл

```
draft → pending_review → active → archived
                      ↘ rejected
```

### Как знания попадают в поиск

1. Методолог или admin создаёт/редактирует запись.
2. Запись проходит модерацию (`submit` → `approve`).
3. При одобрении выполняется **reindex** — запись добавляется в FAISS-индекс.
4. Retrieval Agent находит её при следующих вопросах.

Knowledge Agent в runtime после ответа методолога может автоматически предложить черновик, если quality указал `requires_knowledge_update`.

---

## 10. Dashboard (аналитика)

**Кто:** methodologist (свои продукты), admin (всё)

**Источники данных:** questions, tasks, feedback, knowledge, documents, agent_runs, runtime runs

**Что показывает:**

- KPI-сводка (вопросы, задачи, качество)
- Временные ряды
- Метрики агентов
- Retrieval / quality breakdown
- Обратная связь сотрудников
- Проблемные темы

**Admin-only:** экспорт CSV, пересборка кэша dashboard.

---

## 11. Конструктор агентов (Agent Builder)

**Кто:** admin

**Что можно делать:**

- Визуально редактировать граф (React Flow): узлы, связи, условные переходы
- Сохранять активный граф (`graphs/active_graph.yaml`)
- Создавать версии и откатываться
- Валидировать граф перед сохранением
- Тестировать отдельных агентов и полный graph run

**Типы узлов:** start, end, llm_agent, retrieval_agent, knowledge_agent, human_task, response, action

Изменения активного графа влияют на **новые** run; уже запущенные используют snapshot графа на момент создания.

---

## 12. Настройки (admin)

### 12.1. OpenRouter (LLM)

- API-ключ сохраняется в `.env` как `OPENROUTER_API_KEY`
- Модели задаются в `config/models.yaml` (по умолчанию — бесплатные модели OpenRouter)
- Кнопка **«Проверить подключение»** делает тестовый запрос к OpenRouter

### 12.2. Demo mode и mock-режимы

| Режим | Поведение |
|-------|-----------|
| `DEMO_MODE=true` | Все агенты работают на mock-провайдерах, внешний API не нужен |
| `*_MOCK_MODE=true` | Mock только для конкретного агента (router, retrieval, answer, citation, quality, knowledge) |

**Demo mode** удобен для демонстрации и разработки без API-ключа.

**Real mode:** ключ задан, `DEMO_MODE=false`, mock-флаги выключены → агенты вызывают OpenRouter.

### 12.3. Backup / Restore

- **Создать backup** — ZIP с data, config, graphs, prompts, knowledge, runtime, documents
- **Восстановить** — с подтверждением; текущее состояние сохраняется автоматически
- `.env` в backup **не включается** (секреты остаются локально)

---

## 13. Режимы работы: Demo vs Real

| | Demo / Mock | Real |
|--|-------------|------|
| API-ключ | Не нужен | OpenRouter обязателен |
| LLM-агенты | Заготовленные mock-ответы | OpenRouter API |
| Embeddings | Mock | OpenRouter embeddings |
| Качество ответов | Демонстрационное | Зависит от модели и документов |
| Запуск | `start_demo.bat` или mock-флаги в `.env` | Ключ в `.env` + mock выключены |

Для наполнения demo-данными:

```powershell
cd backend
python scripts/seed_demo_data.py
```

---

## 14. Конфигурация и данные

### YAML-конфиги (`config/`)

| Файл | Содержание |
|------|------------|
| `app.yaml` | Имя приложения, порты, пути к папкам |
| `agents.yaml` | Модели и промпты агентов |
| `models.yaml` | Маппинг моделей OpenRouter |
| `storage.yaml` | FAISS, embeddings, RAG, hybrid search |
| `quality.yaml` | Лимиты retry, scorecard, правила эскалации |
| `runtime.yaml` | Лимиты выполнения, clarification cycles |
| `knowledge.yaml` | Пороги duplicate/merge |
| `insurance_types.yaml` | ОСАГО, КАСКО, ДМС |
| `methodologist_groups.yaml` | Команды методологов |
| `tasks.yaml` | SLA, приоритеты задач |

### JSON-данные (`data/`)

| Файл | Содержание |
|------|------------|
| `users.json` | Пользователи и роли |
| `questions.json` | Вопросы сотрудников и результаты pipeline |
| `tasks.json` | Задачи методологов |
| `knowledge.json` | Записи базы знаний |
| `documents.json` | Метаданные документов |
| `feedback.json` | Оценки ответов |

### Промпты (`prompts/`)

`router.md`, `retrieval.md`, `answer.md`, `citation.md`, `quality.md`, `knowledge.md`

---

## 15. API (краткий обзор)

Базовый префикс: `/api`  
Авторизация: заголовок `X-Session-Token` (после login)

| Группа | Основные endpoints |
|--------|-------------------|
| Health | `GET /health`, `GET /health/details` |
| Auth | `POST /auth/login`, `GET /auth/me`, `POST /auth/logout` |
| Runtime | `POST /runtime/runs`, `GET /runtime/runs/{id}`, `POST .../resume`, `POST .../cancel` |
| Questions | `GET /questions/my`, `GET /questions/{id}` |
| Tasks | `GET /tasks`, `POST /tasks/{id}/claim`, `POST /tasks/{id}/answer` |
| Documents | `GET/POST /documents`, `POST /documents/{id}/reindex` |
| Retrieval | `GET /retrieval/index/status`, `POST /retrieval/index/rebuild`, `POST /retrieval/search` |
| Knowledge | CRUD + workflow (`submit`, `approve`, `archive`, `reindex`) |
| Graphs | `GET/PUT /graphs/active`, версии и restore |
| Dashboard | `/dashboard/summary`, timeseries, export |
| Settings | `GET /settings/summary`, `PUT /settings/llm`, `POST /settings/llm/test` |
| Admin | `POST /admin/backup`, restore |

Подробнее: `docs/API_OVERVIEW.md`, Swagger: http://localhost:8000/docs

---

## 16. Запуск системы

### Windows

```powershell
start_demo.bat       # backend + frontend в demo mode
start_backend.bat    # только backend (⚠ включает demo/mock)
start_frontend.bat   # только frontend
```

### Ручной запуск (real mode)

```powershell
cd backend
py -3 -m uvicorn app.main:app --reload --reload-exclude "data/*" --reload-exclude "runtime/*" --port 8000
```

```powershell
cd frontend
npm run dev
```

### URL после запуска

| Сервис | URL |
|--------|-----|
| Backend API | http://localhost:8000 |
| Встроенный чат | http://localhost:8000/app |
| React UI | http://localhost:5173 |
| Swagger | http://localhost:8000/docs |

---

## 17. Ограничения MVP

- Сессии in-memory — при перезапуске backend нужен повторный вход
- Один процесс backend
- Нет SSO, email, WebSocket, OCR
- На Windows возможны блокировки файлов при записи JSON (встроены retry и fallback)
- OpenRouter может быть недоступен из корпоративной сети (ошибка 403)

Полный список: `docs/KNOWN_LIMITATIONS.md`

---

## 18. Типичные сценарии использования

### Сценарий A: сотрудник задаёт вопрос по ОСАГО

1. Вход как `emp-001`
2. Раздел **Чат** → «Какой лимит выплаты по ОСАГО?»
3. Система: router → retrieval → answer → citation → quality
4. Если confidence достаточный → ответ с цитатами
5. Если нет → уточнение или эскалация методологу

### Сценарий B: admin загружает новый документ

1. Вход как `admin-001`
2. **Документы** → загрузка PDF
3. **Reindex** документа или полная пересборка индекса
4. Новые вопросы начинают находить фрагменты из документа

### Сценарий C: методолог отвечает на эскалацию

1. Сотрудник получил статус `waiting_for_methodologist`
2. Методолог (`meth-001`) видит задачу в **Задачах**
3. Отвечает → run возобновляется → сотрудник получает финальный ответ
4. Knowledge Agent может создать черновик для базы знаний

### Сценарий D: admin настраивает OpenRouter

1. **Настройки** → вставить ключ OpenRouter
2. Отключить Demo mode и mock-флаги
3. **Сохранить** → **Проверить подключение**
4. Перезапустить backend

---

## 19. Связанная документация

| Документ | О чём |
|----------|-------|
| `README.md` | Быстрый старт |
| `docs/ARCHITECTURE.md` | Архитектура |
| `docs/DATA_MODEL.md` | Модель данных |
| `docs/RUNBOOK.md` | Эксплуатация и troubleshooting |
| `docs/DEMO_SCENARIOS.md` | Сценарии демонстрации |
| `docs/API_OVERVIEW.md` | API |
| `docs/TESTING.md` | Тестирование |
