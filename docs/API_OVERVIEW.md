# API Overview

Base: `/api`

## Health & Config

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | /health | — | Liveness |
| GET | /health/details | — | Startup validation |
| GET | /config/summary | — | Public config summary |

## Auth

| Method | Path | Description |
|--------|------|-------------|
| POST | /auth/login | Login by user_id |
| GET | /auth/me | Current user |
| POST | /auth/logout | Logout |

## Runtime

| Method | Path | Roles |
|--------|------|-------|
| POST | /runtime/runs | employee+ |
| GET | /runtime/runs/{id} | owner/admin |
| POST | /runtime/runs/{id}/resume | owner/admin |
| POST | /runtime/runs/{id}/cancel | admin |

## Documents (admin)

| Method | Path |
|--------|------|
| GET | /documents |
| POST | /documents | multipart upload |
| PATCH | /documents/{id} |
| POST | /documents/{id}/archive |
| POST | /documents/{id}/reindex |

## Admin

| Method | Path |
|--------|------|
| POST | /admin/backup |
| GET | /admin/backups |
| POST | /admin/backups/{id}/restore?confirm=true |

## Settings (admin)

| Method | Path |
|--------|------|
| GET | /settings/summary |

## Error format

```json
{
  "code": "validation_error",
  "message": "Некорректные данные запроса",
  "details": [],
  "request_id": "abc123",
  "timestamp": "2026-07-16T12:00:00+00:00"
}
```

См. также Swagger: `http://localhost:8000/docs`
