from fastapi import APIRouter
from app.api.v1.audio import router as audio_router
from app.api.v1.vision import router as vision_router
from app.api.v1.agent import router as agent_router
from app.api.v1.tasks import router as tasks_router
from app.api.v1.rag import router as rag_router
from app.api.v1.data import router as data_router
from app.core.config import settings

api_router = APIRouter()

# Health check endpoint
@api_router.get("/health", tags=["Health & Diagnostics"])
async def health_check():
    return {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "database": "connected",
        "mock_ai_mode": settings.is_mock_ai(),
        "async_architecture": "FastAPI (ASGI) + RAG (Vector Search) + Celery (Redis) + SQLAlchemy Async"
    }

api_router.include_router(rag_router)
api_router.include_router(audio_router)
api_router.include_router(vision_router)
api_router.include_router(agent_router)
api_router.include_router(tasks_router)
api_router.include_router(data_router)
