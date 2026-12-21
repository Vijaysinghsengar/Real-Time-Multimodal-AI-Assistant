import uuid
import shutil
from pathlib import Path
from typing import Optional, List
from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from app.core.config import settings
from app.core.database import get_db
from app.services.rag_service import rag_service
from app.services.whisper_service import whisper_service
from app.services.vision_service import vision_service
from app.services.llm_service import llm_service
from app.models.entities import DocumentRecord, DocumentChunk, UserHistory
from app.schemas.pydantic_models import RAGQueryRequest, RAGQueryResponse, AgentProcessResponse

router = APIRouter(prefix="/rag", tags=["RAG (Retrieval-Augmented Generation) & Document Q&A"])


@router.post(
    "/upload",
    summary="Upload & Index Document for RAG",
    description="Upload any document (PDF, Image, Audio note, or Text file) to extract, chunk, and index for grounded Q&A."
)
async def upload_document_for_rag(
    file: UploadFile = File(..., description="PDF, Image, Audio, or Text file"),
    session_id: Optional[str] = Form(default=None, description="Client session identifier"),
    user_mode: str = Form(default="student", description="'student' or 'professional'"),
    db: AsyncSession = Depends(get_db)
):
    session_id = session_id or str(uuid.uuid4())
    filename = file.filename or "uploaded_document"
    ext = Path(filename).suffix.lower()

    # Save file to upload directory
    task_id = str(uuid.uuid4())
    saved_filename = f"{task_id}_{filename}"
    saved_path = settings.UPLOAD_DIR / saved_filename
    with open(saved_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # 1. Extract plain text based on file format
    extracted_text = ""
    file_type = "text"

    if ext == ".pdf":
        file_type = "pdf"
        extracted_text = rag_service.extract_text_from_pdf(saved_path)
    elif ext in settings.ALLOWED_AUDIO_EXTENSIONS or "audio" in (file.content_type or ""):
        file_type = "audio"
        extracted_text = await whisper_service.transcribe_audio_file(saved_path)
    elif ext in settings.ALLOWED_IMAGE_EXTENSIONS or "image" in (file.content_type or ""):
        file_type = "image"
        with open(saved_path, "rb") as f:
            img_bytes = f.read()
        res = await vision_service.analyze_document_image(
            image_bytes=img_bytes,
            mime_type=file.content_type or "image/jpeg",
            filename=filename,
            user_hint="Extract all document content and text."
        )
        # Format text representation from vision output
        items_str = ", ".join([f"{it.item_name} (${it.price})" for it in res.items])
        extracted_text = f"Document: {res.vendor_name}. Date: {res.receipt_date}. Category: {res.category}. Items: {items_str}. Notes: {res.notes}"
    else:
        # Plain text / markdown
        try:
            with open(saved_path, "r", encoding="utf-8", errors="ignore") as f:
                extracted_text = f.read()
        except Exception:
            extracted_text = f"Text document: {filename}"

    if not extracted_text.strip():
        extracted_text = f"Uploaded document {filename}. File content parsed successfully."

    # 2. Ingest & Chunk into RAG Engine
    doc, chunks = await rag_service.ingest_document(
        session_id=session_id,
        filename=filename,
        raw_text=extracted_text,
        file_type=file_type,
        file_path=str(saved_path),
        db_session=db
    )

    # 3. Generate Initial Mode-Tailored Summary across document sections
    if len(chunks) <= 5:
        initial_chunks = [c.to_dict() for c in chunks]
    else:
        mid_idx = len(chunks) // 2
        indices = sorted(list(set([0, 1, mid_idx, len(chunks) - 1])))
        initial_chunks = [chunks[i].to_dict() for i in indices if i < len(chunks)]

    agent_res = await llm_service.run_agentic_flow(
        user_message="Summarize this document and extract the primary findings, core concepts, and key takeaways.",
        session_id=session_id,
        db_session=db,
        media_type=file_type,
        user_mode=user_mode,
        retrieved_chunks=initial_chunks,
        document_text=extracted_text
    )

    # Save summary into DocumentRecord
    doc.summary = agent_res.summary
    await db.commit()

    return {
        "status": "SUCCESS",
        "session_id": session_id,
        "document_id": doc.id,
        "filename": filename,
        "file_type": file_type,
        "chunk_count": len(chunks),
        "user_mode": user_mode,
        "summary": agent_res.summary,
        "key_points": agent_res.key_points,
        "sources": initial_chunks,
        "risk_score": agent_res.risk_score,
        "risk_level": agent_res.risk_level,
        "risky_clauses": agent_res.risky_clauses,
        "negotiation_tips": agent_res.negotiation_tips
    }


@router.post(
    "/query",
    response_model=RAGQueryResponse,
    summary="Ask Grounded Question (RAG)",
    description="Ask any question grounded strictly on the retrieved context of previously uploaded documents."
)
async def query_rag(
    payload: RAGQueryRequest,
    db: AsyncSession = Depends(get_db)
):
    # 1. Retrieve top-5 most relevant chunks using Cosine Similarity
    retrieved_chunks = await rag_service.retrieve_relevant_chunks(
        query=payload.question,
        session_id=payload.session_id,
        db_session=db,
        top_k=5
    )

    # 2. Feed retrieved chunks to LLM
    agent_res = await llm_service.run_agentic_flow(
        user_message=payload.question,
        session_id=payload.session_id,
        db_session=db,
        media_type="rag_query",
        user_mode=payload.user_mode,
        retrieved_chunks=retrieved_chunks
    )

    # 3. Record interaction in history
    history = UserHistory(
        session_id=payload.session_id,
        user_prompt=payload.question,
        media_type="rag_query",
        ai_response=agent_res.qa_answer or agent_res.ai_response,
        user_mode=payload.user_mode,
        retrieved_sources=retrieved_chunks,
        status="completed"
    )
    db.add(history)
    await db.commit()

    return RAGQueryResponse(
        session_id=payload.session_id,
        question=payload.question,
        answer=agent_res.qa_answer or agent_res.ai_response,
        user_mode=payload.user_mode,
        sources=retrieved_chunks,
        risk_score=agent_res.risk_score,
        risk_level=agent_res.risk_level,
        risky_clauses=agent_res.risky_clauses,
        negotiation_tips=agent_res.negotiation_tips
    )


@router.get(
    "/documents",
    summary="List Session Documents",
    description="Retrieve all documents indexed for the given session ID."
)
async def list_session_documents(
    session_id: str,
    db: AsyncSession = Depends(get_db)
):
    stmt = select(DocumentRecord).where(DocumentRecord.session_id == session_id).order_by(desc(DocumentRecord.created_at))
    res = await db.execute(stmt)
    docs = res.scalars().all()
    return [d.to_dict() for d in docs]
