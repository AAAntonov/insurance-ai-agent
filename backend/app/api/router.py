from fastapi import APIRouter

from app.api.agents_answer import router as agents_answer_router
from app.api.agents_citation import router as agents_citation_router
from app.api.agents_quality import router as agents_quality_router
from app.api.agents_retrieval import router as agents_retrieval_router
from app.api.agents_router import router as agents_router
from app.api.auth import router as auth_router
from app.api.config import router as config_router
from app.api.graphs import router as graphs_router
from app.api.health import router as health_router
from app.api.agents_knowledge import router as agents_knowledge_router
from app.api.knowledge import router as knowledge_router
from app.api.pipeline import router as pipeline_router
from app.api.questions import router as questions_router
from app.api.retrieval_index import router as retrieval_router
from app.api.tasks import router as tasks_router
from app.api.dashboard import router as dashboard_router
from app.api.feedback import router as feedback_router
from app.api.runtime import router as runtime_router
from app.api.documents import router as documents_router
from app.api.settings import router as settings_router
from app.api.admin import router as admin_router

api_router = APIRouter()
api_router.include_router(health_router, tags=["health"])
api_router.include_router(config_router, tags=["config"])
api_router.include_router(auth_router, tags=["auth"])
api_router.include_router(agents_router, tags=["agents"])
api_router.include_router(agents_retrieval_router, tags=["agents"])
api_router.include_router(agents_answer_router, tags=["agents"])
api_router.include_router(agents_citation_router, tags=["agents"])
api_router.include_router(agents_quality_router, tags=["agents"])
api_router.include_router(agents_knowledge_router, tags=["agents"])
api_router.include_router(knowledge_router, tags=["knowledge"])
api_router.include_router(tasks_router, tags=["tasks"])
api_router.include_router(questions_router, tags=["questions"])
api_router.include_router(pipeline_router, tags=["pipeline"])
api_router.include_router(graphs_router, tags=["graphs"])
api_router.include_router(runtime_router, tags=["runtime"])
api_router.include_router(dashboard_router, tags=["dashboard"])
api_router.include_router(feedback_router, tags=["feedback"])
api_router.include_router(retrieval_router, tags=["retrieval"])
api_router.include_router(documents_router, tags=["documents"])
api_router.include_router(settings_router, tags=["settings"])
api_router.include_router(admin_router, tags=["admin"])
