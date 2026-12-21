import asyncio
import os
import uuid
import logging
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime, timezone
from celery.result import AsyncResult

from app.tasks.celery_app import celery_app
from app.services.whisper_service import whisper_service
from app.services.vision_service import vision_service
from app.services.llm_service import llm_service
from app.core.database import async_session_factory
from app.models.entities import UserHistory

logger = logging.getLogger(__name__)

# In-memory store for fallback/in-process background execution tracking
IN_MEMORY_TASK_STORE: Dict[str, Dict[str, Any]] = {}


# ==========================================
# 1. Celery Tasks (Multi-container Worker)
# ==========================================

@celery_app.task(bind=True, name="app.tasks.worker_tasks.celery_audio_transcription")
def celery_audio_transcription(self, file_path_str: str) -> Dict[str, Any]:
    """
    Celery background worker task for audio transcription.
    Offloads heavy Whisper model inference so FastAPI event loop never freezes.
    """
    self.update_state(state="PROCESSING", meta={"progress": 20, "stage": "Loading audio buffer"})
    file_path = Path(file_path_str)

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        self.update_state(state="PROCESSING", meta={"progress": 50, "stage": "Transcribing with Whisper"})
        transcription = loop.run_until_complete(whisper_service.transcribe_audio_file(file_path))
        return {
            "task_id": self.request.id,
            "status": "SUCCESS",
            "progress": 100,
            "filename": file_path.name,
            "transcription": transcription
        }
    finally:
        loop.close()


@celery_app.task(bind=True, name="app.tasks.worker_tasks.celery_vision_analysis")
def celery_vision_analysis(self, file_path_str: str, mime_type: str, user_hint: Optional[str] = None) -> Dict[str, Any]:
    """
    Celery background worker task for visual document extraction.
    """
    self.update_state(state="PROCESSING", meta={"progress": 25, "stage": "Encoding image"})
    file_path = Path(file_path_str)

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        with open(file_path, "rb") as f:
            image_bytes = f.read()

        self.update_state(state="PROCESSING", meta={"progress": 60, "stage": "Analyzing with Vision LLM"})
        extracted = loop.run_until_complete(
            vision_service.analyze_document_image(
                image_bytes=image_bytes,
                mime_type=mime_type,
                filename=file_path.name,
                user_hint=user_hint
            )
        )
        return {
            "task_id": self.request.id,
            "status": "SUCCESS",
            "progress": 100,
            "filename": file_path.name,
            "extracted_data": extracted.model_dump()
        }
    finally:
        loop.close()


# ==========================================
# 2. Unified Task Manager & In-Process Runner
# ==========================================

class TaskManager:
    """
    Unified manager that handles task dispatch and status checking.
    Supports both Celery + Redis distributed execution and in-process async background tasks.
    """

    @classmethod
    def register_task(cls, task_id: str, task_name: str, metadata: Optional[Dict[str, Any]] = None) -> None:
        IN_MEMORY_TASK_STORE[task_id] = {
            "task_id": task_id,
            "task_name": task_name,
            "status": "PENDING",
            "progress": 0,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "result": None,
            "error": None,
            "metadata": metadata or {}
        }

    @classmethod
    def update_task_progress(cls, task_id: str, status: str, progress: int, result: Any = None, error: Any = None) -> None:
        if task_id in IN_MEMORY_TASK_STORE:
            IN_MEMORY_TASK_STORE[task_id]["status"] = status
            IN_MEMORY_TASK_STORE[task_id]["progress"] = progress
            if result is not None:
                IN_MEMORY_TASK_STORE[task_id]["result"] = result
            if error is not None:
                IN_MEMORY_TASK_STORE[task_id]["error"] = str(error)

    @classmethod
    def get_task_status(cls, task_id: str) -> Dict[str, Any]:
        """
        Retrieves task status. First checks Celery AsyncResult; if not found, checks in-memory store.
        """
        # Try checking Celery
        try:
            res = AsyncResult(task_id, app=celery_app)
            if res.state in ("PENDING", "PROCESSING", "STARTED", "SUCCESS", "FAILURE"):
                info = res.info
                meta = info if isinstance(info, dict) else {}
                progress = 100 if res.state == "SUCCESS" else meta.get("progress", 50)
                result_payload = info if res.state == "SUCCESS" else None
                error_msg = str(info) if res.state == "FAILURE" else None

                return {
                    "task_id": task_id,
                    "status": res.state,
                    "progress": progress,
                    "result": result_payload,
                    "error": error_msg,
                    "backend": "celery"
                }
        except Exception:
            pass

        # Check in-memory store
        if task_id in IN_MEMORY_TASK_STORE:
            data = IN_MEMORY_TASK_STORE[task_id]
            data["backend"] = "in_process"
            return data

        return {
            "task_id": task_id,
            "status": "NOT_FOUND",
            "progress": 0,
            "error": f"No background task found with ID: {task_id}"
        }

    @classmethod
    async def run_async_multimodal_pipeline(
        cls,
        task_id: str,
        session_id: str,
        user_prompt: str,
        file_path: Optional[Path] = None,
        media_type: str = "text",
        mime_type: Optional[str] = None
    ) -> None:
        """
        Executes end-to-end multimodal pipeline in background.
        Step 1 Intake -> Step 2 Delegation -> Step 3 AI Inference -> Step 4 Pydantic Structuring -> Step 5 Agentic Action -> Step 6 Final Result
        """
        try:
            cls.update_task_progress(task_id, status="PROCESSING", progress=15)
            transcription = None
            extracted_data = None

            # Audio branch (Whisper)
            if media_type == "audio" and file_path and file_path.exists():
                cls.update_task_progress(task_id, status="PROCESSING", progress=35)
                transcription = await whisper_service.transcribe_audio_file(file_path)

            # Vision branch (Vision LLM)
            elif media_type == "image" and file_path and file_path.exists():
                cls.update_task_progress(task_id, status="PROCESSING", progress=40)
                with open(file_path, "rb") as f:
                    img_bytes = f.read()
                extracted_obj = await vision_service.analyze_document_image(
                    image_bytes=img_bytes,
                    mime_type=mime_type or "image/jpeg",
                    filename=file_path.name,
                    user_hint=user_prompt
                )
                extracted_data = extracted_obj.model_dump()

            # Agentic reasoning branch (Pydantic deterministic tool call + PostgreSQL insertion)
            cls.update_task_progress(task_id, status="PROCESSING", progress=70)
            async with async_session_factory() as db_session:
                response = await llm_service.run_agentic_flow(
                    user_message=user_prompt or "Process attached media file",
                    session_id=session_id,
                    db_session=db_session,
                    media_type=media_type,
                    transcription=transcription,
                    extracted_data=extracted_data
                )
                response.task_id = task_id

                # Save interaction history
                history_entry = UserHistory(
                    session_id=session_id,
                    user_prompt=user_prompt,
                    media_type=media_type,
                    media_filename=file_path.name if file_path else None,
                    media_path=str(file_path) if file_path else None,
                    transcription=transcription,
                    ai_response=response.ai_response,
                    tool_called=response.tool_executed,
                    status="completed",
                    task_id=task_id
                )
                db_session.add(history_entry)
                await db_session.commit()

            cls.update_task_progress(
                task_id,
                status="SUCCESS",
                progress=100,
                result=response.model_dump()
            )
            logger.info(f"Background task {task_id} completed successfully.")

        except Exception as e:
            logger.error(f"Background task {task_id} failed: {e}", exc_info=True)
            cls.update_task_progress(
                task_id,
                status="FAILURE",
                progress=100,
                error=str(e)
            )
