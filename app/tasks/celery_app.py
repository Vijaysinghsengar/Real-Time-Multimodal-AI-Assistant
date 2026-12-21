import os
from celery import Celery
from app.core.config import settings

broker_url = settings.get_celery_broker()
result_backend = settings.get_celery_backend()

celery_app = Celery(
    "multimodal_assistant",
    broker=broker_url,
    backend=result_backend,
    include=["app.tasks.worker_tasks"]
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=300,  # 5 minutes maximum for heavy audio/vision inference
    task_soft_time_limit=240,
    worker_prefetch_multiplier=1,
    worker_concurrency=4
)
