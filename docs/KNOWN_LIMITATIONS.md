# Known Limitations — MVP

## Infrastructure

- **In-memory sessions** — restart backend = logout all users
- **Single process** — no horizontal scaling
- **File locking** — best-effort, not distributed
- **No SQL/Redis** — all state in JSON/YAML files

## AI & Search

- **Mock mode** — deterministic responses, not production quality
- **FAISS CPU** — slow on large corpora
- **No OCR** — PDF must contain extractable text
- **No fine-tuning** — prompts only via Agent Builder

## Security (prototype)

- Session token in header, no HTTPS enforcement
- No rate limiting
- No audit trail immutability
- Role checks on backend; frontend nav is UX only

## UX

- Polling (1.5s) instead of WebSocket
- No mobile app
- Agent test panels visible to admin only (collapsible)

## Not implemented (by design)

SQL, Redis, Celery, Kubernetes, mandatory Docker, production SSO, email notifications, WebSocket, mobile app, automatic learning without human approval
