# ARCHITECTURE

Frontend:
- React
- TypeScript
- React Flow
- Tailwind
- shadcn/ui

Backend:
- Python
- FastAPI
- LangGraph
- LangChain

Storage:
- JSON
- JSONL
- YAML
- Markdown
- FAISS (или Chroma)
- Локальная папка документов

Граф:
START
 -> Router Agent
 -> Retrieval Agent
 -> Answer Agent
 -> Citation Agent
 -> Quality Agent
 -> Employee OR Methodologist
 -> Knowledge Agent
 -> END

Все агенты независимы, имеют собственный prompt, config и handler.
