# Acceptance Checklist — MVP Stage 14

| ID | Требование | Статус | Проверка | Тест | Ограничение |
|----|------------|--------|----------|------|-------------|
| A1 | Автоответ employee (Router→Retrieval→Answer→Citation→Quality→deliver) | passed | Чат, mock mode | test_runtime.py | Mock LLM в demo |
| A2 | Эскалация методологу при недостатке источников | passed | Quality→escalate→task | test_runtime_integration.py | — |
| A3 | Уточняющий вопрос и resume | passed | Чат clarification | test_runtime.py | — |
| A4 | Unsupported response | partially passed | Router unsupported route | test_runtime_integration.py | Зависит от mock router |
| A5 | Negative feedback в аналитике | passed | Feedback + Dashboard | test_dashboard.py | — |
| A6 | Knowledge: draft→approve→reindex | passed | Knowledge UI + API | test_knowledge.py | — |
| A7 | Agent Builder: save version, runtime uses graph | passed | Graph API + runtime | test_graphs.py | — |
| B1 | Flaky tests устранены | passed | Full pytest suite | conftest isolation | Windows path edge cases |
| B2 | run-*-tests scripts | passed | .bat/.sh в корне | — | — |
| C1 | Documents upload UI | passed | Admin Documents | test_stage14.py | Max 20MB, no OCR |
| C2 | Settings admin screen | passed | Settings panel | test_stage14.py | Read-only YAML |
| C3 | Unified API errors | passed | 422/403 format | test_stage14.py | — |
| C4 | Health/details startup | passed | GET /api/health/details | test_stage14.py | — |
| C5 | Admin backup/restore | passed | Settings backup | test_stage14.py | ZIP без .env |
| C6 | DEMO_MODE | passed | start_demo.bat | seed_demo_data.py | — |
| C7 | Role security matrix | passed | API 403 tests | test_auth.py | In-memory sessions |
| C8 | No secrets in logs/API | passed | export/dashboard | test_dashboard.py | — |
| D1 | Employee chat main UI | passed | HomePage chat | frontend tests | — |
| D2 | Test panels hidden from employee | passed | NAV_SECTIONS roles | — | Admin sees in collapsible |
| D3 | Methodologist tasks flow | passed | TaskQueuePanel | test_tasks.py | — |
| D4 | Dashboard cache | passed | cache/rebuild | test_dashboard.py | File cache |
| E1 | SQL/Redis/Celery not used | passed | Code review | — | By design |
| E2 | Production SSO | not implemented | — | — | Out of scope |
| E3 | OCR | not implemented | — | — | Out of scope |
| E4 | WebSocket realtime | not implemented | Polling 1.5s | — | MVP polling |

**Summary:** 22 passed · 1 partially passed · 3 not implemented (by design)
