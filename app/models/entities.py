from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import Column, Integer, String, Float, Text, DateTime, JSON, ForeignKey
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class DocumentRecord(Base):
    """
    RAG Document Store.
    Persists uploaded documents (PDFs, images, audio transcripts, text notes)
    and their generated summaries.
    """
    __tablename__ = "document_records"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    session_id = Column(String(64), index=True, nullable=False)
    filename = Column(String(255), nullable=False)
    file_type = Column(String(32), default="text")  # "pdf", "image", "audio", "text"
    file_path = Column(String(512), nullable=True)
    raw_text = Column(Text, nullable=False)
    summary = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    chunks = relationship("DocumentChunk", back_populates="document", cascade="all, delete-orphan")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "session_id": self.session_id,
            "filename": self.filename,
            "file_type": self.file_type,
            "summary": self.summary,
            "chunk_count": len(self.chunks) if self.chunks else 0,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class DocumentChunk(Base):
    """
    RAG Chunk Store.
    Stores semantic chunks of documents for fast vector / similarity retrieval.
    """
    __tablename__ = "document_chunks"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    document_id = Column(Integer, ForeignKey("document_records.id"), nullable=False, index=True)
    session_id = Column(String(64), index=True, nullable=False)
    chunk_index = Column(Integer, nullable=False)
    content = Column(Text, nullable=False)
    metadata_json = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    document = relationship("DocumentRecord", back_populates="chunks")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "document_id": self.document_id,
            "session_id": self.session_id,
            "chunk_index": self.chunk_index,
            "content": self.content,
            "metadata": self.metadata_json or {},
        }


class UserHistory(Base):
    """
    Tracks multimodal questions, answers, and RAG retrieved source citations.
    """
    __tablename__ = "user_history"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    session_id = Column(String(64), index=True, nullable=False)
    user_prompt = Column(Text, nullable=True)
    media_type = Column(String(32), default="text")
    media_filename = Column(String(255), nullable=True)
    media_path = Column(String(512), nullable=True)
    transcription = Column(Text, nullable=True)
    ai_response = Column(Text, nullable=True)
    user_mode = Column(String(32), default="student")  # "student" or "professional"
    retrieved_sources = Column(JSON, nullable=True)  # List of relevant chunks used for RAG
    tool_called = Column(String(128), nullable=True)
    status = Column(String(32), default="completed")
    task_id = Column(String(64), nullable=True, index=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "session_id": self.session_id,
            "user_prompt": self.user_prompt,
            "media_type": self.media_type,
            "media_filename": self.media_filename,
            "transcription": self.transcription,
            "ai_response": self.ai_response,
            "user_mode": self.user_mode,
            "retrieved_sources": self.retrieved_sources or [],
            "tool_called": self.tool_called,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# Kept for compatibility with audit and test systems
class ReceiptRecord(Base):
    __tablename__ = "receipt_records"
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    vendor_name = Column(String(255), index=True, nullable=False)
    total_amount = Column(Float, nullable=False)
    tax_amount = Column(Float, nullable=True, default=0.0)
    currency = Column(String(16), default="USD")
    category = Column(String(64), index=True, default="General")
    receipt_date = Column(String(32), nullable=True)
    items = Column(JSON, nullable=True)
    notes = Column(Text, nullable=True)
    confidence_score = Column(Float, default=1.0)
    raw_json = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "vendor_name": self.vendor_name,
            "total_amount": self.total_amount,
            "currency": self.currency,
            "category": self.category,
            "receipt_date": self.receipt_date,
            "items": self.items or [],
        }


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    action = Column(String(128), nullable=False, index=True)
    actor = Column(String(64), default="AI_AGENT")
    status = Column(String(32), default="SUCCESS")
    payload = Column(JSON, nullable=True)
    details = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "action": self.action,
            "actor": self.actor,
            "status": self.status,
            "payload": self.payload,
            "details": self.details,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
