import uuid
import shutil
from pathlib import Path
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, UploadFile, File, Form, Depends, BackgroundTasks, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from app.core.config import settings
from app.core.database import get_db
from app.services.rag_service import rag_service
from app.services.whisper_service import whisper_service
from app.services.vision_service import vision_service
from app.services.llm_service import llm_service
from app.tasks.worker_tasks import TaskManager
from app.models.entities import UserHistory, DocumentRecord, DocumentChunk
from app.schemas.pydantic_models import AgentProcessResponse

router = APIRouter(prefix="/agent", tags=["Multimodal Agentic Pipeline (RAG + LLM + API)"])


@router.post(
    "/process",
    response_model=AgentProcessResponse,
    summary="Unified Multimodal RAG & LLM Processing",
    description=(
        "Processes multimodal inputs with 2 user modes (Student Mode & Professional Mode). "
        "Integrates RAG vector retrieval, LLM reasoning, and answers questions directly based on input."
    )
)
async def process_multimodal_request(
    background_tasks: BackgroundTasks,
    prompt: Optional[str] = Form(default="Summarize this input and extract key takeaways.", description="User question or instruction"),
    session_id: Optional[str] = Form(default=None, description="Conversation session ID for persistent Q&A memory"),
    user_mode: str = Form(default="student", description="'student' for study mode or 'professional' for executive mode"),
    file: Optional[UploadFile] = File(default=None, description="Optional attached document, image, or audio file"),
    use_background: bool = Form(default=False, description="Set true to run in non-blocking background queue"),
    db: AsyncSession = Depends(get_db)
):
    session_id = session_id or str(uuid.uuid4())
    task_id = str(uuid.uuid4())

    media_type = "text"
    saved_path: Optional[Path] = None
    mime_type: Optional[str] = None
    raw_document_text = ""

    if file and file.filename:
        ext = Path(file.filename).suffix.lower()
        mime_type = file.content_type or ""

        if ext == ".pdf":
            media_type = "pdf"
        elif ext in settings.ALLOWED_AUDIO_EXTENSIONS or "audio" in mime_type:
            media_type = "audio"
        elif ext in settings.ALLOWED_IMAGE_EXTENSIONS or "image" in mime_type:
            media_type = "image"
        else:
            media_type = "document"

        saved_filename = f"{task_id}_{file.filename}"
        saved_path = settings.UPLOAD_DIR / saved_filename
        with open(saved_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

    # ----------------------------------------------------
    # Case A: Background Queue Execution (Celery / Async)
    # ----------------------------------------------------
    if use_background:
        TaskManager.register_task(
            task_id=task_id,
            task_name="multimodal_rag_workflow",
            metadata={"session_id": session_id, "media_type": media_type, "user_mode": user_mode, "prompt": prompt}
        )

        background_tasks.add_task(
            TaskManager.run_async_multimodal_pipeline,
            task_id=task_id,
            session_id=session_id,
            user_prompt=prompt,
            file_path=saved_path,
            media_type=media_type,
            mime_type=mime_type
        )

        return AgentProcessResponse(
            session_id=session_id,
            status="QUEUED",
            media_type=media_type,
            user_mode=user_mode,
            user_prompt=prompt,
            ai_response=f"Task queued with ID: {task_id}. Poll /api/v1/tasks/{task_id} for completion.",
            task_id=task_id
        )

    # ----------------------------------------------------
    # Case B: Direct Real-Time Synchronous Execution (RAG + LLM)
    # ----------------------------------------------------
    transcription = None
    extracted_data = None

    # Step 1: Multimodal Extraction & Parsing
    if media_type == "pdf" and saved_path:
        raw_document_text = rag_service.extract_text_from_pdf(saved_path)
    elif media_type == "audio" and saved_path:
        transcription = await whisper_service.transcribe_audio_file(saved_path)
        raw_document_text = transcription
    elif media_type == "image" and saved_path:
        with open(saved_path, "rb") as f:
            img_bytes = f.read()
        try:
            import io
            from PIL import Image
            img = Image.open(io.BytesIO(img_bytes))
            raw_document_text = f"Visual Document: {file.filename if file else saved_path.name} (Format: {img.format}, Resolution: {img.size[0]}x{img.size[1]}px)."
        except Exception:
            raw_document_text = f"Visual Document: {file.filename if file else saved_path.name} uploaded."
    elif saved_path:
        # Plain text
        try:
            with open(saved_path, "r", encoding="utf-8", errors="ignore") as f:
                raw_document_text = f.read()
        except Exception:
            raw_document_text = f"Text document: {saved_path.name}"

    # Step 2: RAG Ingestion & Chunking if new file uploaded
    if raw_document_text:
        await rag_service.ingest_document(
            session_id=session_id,
            filename=file.filename if file else "document.txt",
            raw_text=raw_document_text,
            file_type=media_type,
            file_path=str(saved_path) if saved_path else None,
            db_session=db
        )

    # Step 3: RAG Retrieval - Fetch Top Relevant Chunks for the Prompt
    retrieved_chunks = await rag_service.retrieve_relevant_chunks(
        query=prompt,
        session_id=session_id,
        db_session=db,
        top_k=5
    )

    # Step 4: LLM Generation grounded on retrieved chunks
    response: AgentProcessResponse = await llm_service.run_agentic_flow(
        user_message=prompt,
        session_id=session_id,
        db_session=db,
        media_type=media_type,
        user_mode=user_mode,
        transcription=transcription,
        extracted_data=extracted_data,
        retrieved_chunks=retrieved_chunks,
        document_text=raw_document_text or None
    )
    response.task_id = task_id

    # Step 5: Save interaction history
    history_entry = UserHistory(
        session_id=session_id,
        user_prompt=prompt,
        media_type=media_type,
        media_filename=file.filename if file else None,
        media_path=str(saved_path) if saved_path else None,
        transcription=transcription,
        ai_response=response.ai_response,
        user_mode=user_mode,
        retrieved_sources=retrieved_chunks,
        tool_called=response.tool_executed,
        status="completed",
        task_id=task_id
    )
    db.add(history_entry)
    await db.commit()

    return response
