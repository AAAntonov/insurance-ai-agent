# Testing

## Backend

```powershell
cd backend
python -m pytest tests -q
```

Или из корня: `run-backend-tests.bat`

### Ключевые наборы

| Файл | Область |
|------|---------|
| test_auth.py | Роли, сессии |
| test_graphs.py | Graph CRUD, atomic write |
| test_retrieval.py | Index, search, readers |
| test_runtime.py | Runtime API |
| test_runtime_integration.py | E2E flows |
| test_dashboard.py | Analytics, cache |
| test_knowledge.py | Knowledge lifecycle |
| test_stage14.py | Health, documents, backup, errors |

### Изоляция тестов

- `conftest.py`: autouse restore JSON data files
- `test_retrieval.py`: backup documents.json, temp indexes
- `test_runtime.py`: clean runtime dirs, mock modes
- `graph_backup` fixture: restore active_graph.yaml

## Frontend

```powershell
cd frontend
npm test
```

## Smoke test

1. `GET /api/health` → ok
2. `GET /api/health/details` → no fatal
3. Login emp-001 → create runtime run → terminal status

## No-secrets scan

- Dashboard export CSV: no `sk-`, no `OPENAI`
- Runtime events: no full prompts
- Settings/health: secrets_configured boolean only
