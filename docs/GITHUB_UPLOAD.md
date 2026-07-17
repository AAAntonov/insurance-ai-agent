# Загрузка проекта на GitHub

Локальный git-репозиторий уже инициализирован. Файл `.env` с ключами **не попадает** в git (только `.env.example`).

## Шаг 1. Создайте репозиторий на GitHub

1. Откройте https://github.com/new
2. Имя репозитория, например: `insurance-ai-agent`
3. **Private** (рекомендуется) или Public
4. **Не** добавляйте README, .gitignore и license — они уже есть локально
5. Нажмите **Create repository**

## Шаг 2. Загрузите код (PowerShell)

```powershell
$env:Path = "C:\Users\aantonov004\AppData\Local\Programs\Git\cmd;" + $env:Path

cd "C:\Users\aantonov004\Desktop\ИИ агент - страхование\ТЗ - insurance-ai-agent"

git branch -M main
git remote add origin https://github.com/ВАШ_ЛОГИН/insurance-ai-agent.git
git push -u origin main
```

Замените `ВАШ_ЛОГИН` на ваш GitHub username.

При `git push` браузер или окно Git Credential Manager попросит войти в GitHub.

## Альтернатива: GitHub Desktop

1. Установите https://desktop.github.com/
2. File → Add local repository → выберите папку проекта
3. Publish repository

## Что загружается / что исключено

| Включено | Исключено (.gitignore) |
|----------|------------------------|
| Исходный код backend/frontend | `.env` (секреты) |
| config/, prompts/, graphs/ | `node_modules/` |
| docs/, README | `.venv/`, `indexes/` |
| data/ (demo JSON) | `runtime/`, `logs/`, `backups/` |

## Для проверки другими ИИ

После push отправьте ссылку вида:

```
https://github.com/ВАШ_ЛОГИН/insurance-ai-agent
```

Полезные файлы для review:
- `README.md` — быстрый старт
- `docs/FUNCTIONALITY.md` — описание функционала
- `docs/ARCHITECTURE.md` — архитектура
- `graphs/active_graph.yaml` — workflow агентов

## Безопасность

- **Не коммитьте** `.env` с `OPENROUTER_API_KEY`
- Если ключ уже попал в git — отзовите его на https://openrouter.ai/keys и создайте новый
