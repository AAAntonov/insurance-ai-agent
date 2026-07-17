# Runbook

## Запуск

| Команда | Описание |
|---------|----------|
| `start_demo.bat` | DEMO_MODE + mock providers |
| `start_backend.bat` | Backend :8000 |
| `start_frontend.bat` | Vite :5173 |

## Health

```http
GET /api/health
GET /api/health/details
```

Fatal errors блокируют старт. Warnings — ограниченный режим.

## Backup

```http
POST /api/admin/backup
GET /api/admin/backups
POST /api/admin/backups/{id}/restore?confirm=true
```

Restore создаёт pre-restore backup автоматически.

## Index rebuild

```http
POST /api/retrieval/index/rebuild
POST /api/retrieval/index/documents/{id}
POST /api/documents/{id}/reindex
```

## Demo data

```powershell
cd backend
python scripts/seed_demo_data.py
python scripts/seed_demo_data.py --reset --confirm
```

## Cache

```http
POST /api/dashboard/cache/rebuild
GET /api/dashboard/cache/status
```

## Логи

- `logs/agent_runs.jsonl` — метаданные агентов (без полных промптов)
- `logs/user_actions.jsonl` — действия пользователей
- Correlation: header `X-Request-Id`

## Recovery

1. Corrupted JSON → restore from `*.bak.json` in data/
2. Corrupted graph → restore from `graphs/active_graph.*.bak.yaml`
3. Full restore → admin backup restore
