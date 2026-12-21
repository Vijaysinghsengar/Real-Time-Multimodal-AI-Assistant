from fastapi import APIRouter, HTTPException, status
from app.tasks.worker_tasks import TaskManager
from app.schemas.pydantic_models import TaskStatusResponse

router = APIRouter(prefix="/tasks", tags=["Task Queues & Celery Polling"])


@router.get(
    "/{task_id}",
    response_model=TaskStatusResponse,
    summary="Get Background Task Status",
    description="Poll task execution status, progress, and result from Redis/Celery or background worker."
)
async def get_task_status(task_id: str):
    info = TaskManager.get_task_status(task_id)
    if info.get("status") == "NOT_FOUND":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task ID '{task_id}' not found."
        )

    return TaskStatusResponse(
        task_id=task_id,
        status=info.get("status", "UNKNOWN"),
        progress=info.get("progress", 0),
        result=info.get("result"),
        error=info.get("error"),
        created_at=info.get("created_at")
    )
