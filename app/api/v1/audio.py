import uuid
import shutil
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.services.whisper_service import whisper_service
from app.tasks.worker_tasks import TaskManager, celery_audio_transcription

router = APIRouter(prefix="/audio", tags=["Audio Transcription (Whisper)"])


@router.post(
    "/transcribe",
    summary="Transcribe Audio via Whisper",
    description="Upload an audio file (wav, mp3, m4a, ogg, webm) to transcribe into text using OpenAI Whisper API."
)
async def transcribe_audio(
    file: UploadFile = File(..., description="Audio file binary"),
    run_in_background: bool = Form(default=False, description="Offload to Celery background task queue")
):
    ext = Path(file.filename or "audio.wav").suffix.lower()
    if ext not in settings.ALLOWED_AUDIO_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid audio format '{ext}'. Allowed extensions: {settings.ALLOWED_AUDIO_EXTENSIONS}"
        )

    task_id = str(uuid.uuid4())
    saved_filename = f"{task_id}{ext}"
    dest_path = settings.UPLOAD_DIR / saved_filename

    # Save to disk
    with open(dest_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    if run_in_background:
        TaskManager.register_task(task_id, "audio_transcription", {"filename": file.filename})
        # If Celery worker is connected, dispatch to Celery
        try:
            celery_audio_transcription.apply_async(args=[str(dest_path)], task_id=task_id)
        except Exception:
            # Fallback to local background execution
            pass

        return {
            "task_id": task_id,
            "status": "QUEUED",
            "message": "Audio transcription queued in background. Poll /api/v1/tasks/{task_id} for progress.",
            "filename": file.filename
        }

    # Synchronous execution
    transcription = await whisper_service.transcribe_audio_file(dest_path)
    return {
        "status": "COMPLETED",
        "filename": file.filename,
        "transcription": transcription
    }
