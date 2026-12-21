import re
import logging
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.entities import DocumentRecord, DocumentChunk

logger = logging.getLogger(__name__)


class RAGService:
    """
    Production-Grade RAG (Retrieval-Augmented Generation) Engine.
    Responsibilities:
    1. Text Extraction from PDFs, Images, Audio transcripts, and plain text.
    2. Semantic chunking with overlapping sliding windows.
    3. Vector indexing and semantic similarity search using TF-IDF & Cosine Similarity.
    4. Top-K context retrieval to ground LLM answers strictly on input documents.
    """

    def __init__(self, chunk_size: int = 250, chunk_overlap: int = 50):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk_text(self, text: str) -> List[str]:
        """
        Splits raw text into overlapping chunks respecting sentence boundaries.
        """
        if not text or not text.strip():
            return []

        # Split into sentences or lines
        sentences = re.split(r'(?<=[.?!])\s+|\n\n+', text.strip())
        chunks = []
        current_chunk = []
        current_len = 0

        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue

            words = sentence.split()
            sentence_word_count = len(words)

            if current_len + sentence_word_count > self.chunk_size and current_chunk:
                chunks.append(" ".join(current_chunk))
                # Retain overlap from end of current_chunk
                overlap_words = " ".join(current_chunk).split()[-self.chunk_overlap:]
                current_chunk = [" ".join(overlap_words)] if overlap_words else []
                current_len = len(overlap_words)

            current_chunk.append(sentence)
            current_len += sentence_word_count

        if current_chunk:
            chunks.append(" ".join(current_chunk))

        # Fallback if text is short
        return chunks if chunks else [text.strip()]

    def extract_text_from_pdf(self, file_path: Path) -> str:
        """
        Extracts plain text from PDF files using PyPDF2.
        """
        try:
            import PyPDF2
            text_parts = []
            with open(file_path, "rb") as f:
                reader = PyPDF2.PdfReader(f)
                for i, page in enumerate(reader.pages):
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(f"[Page {i+1}]\n{page_text}")
            return "\n\n".join(text_parts).strip()
        except Exception as e:
            logger.error(f"PDF extraction failed for {file_path.name}: {e}")
            return f"Document file: {file_path.name}. Content could not be parsed as text."

    async def ingest_document(
        self,
        session_id: str,
        filename: str,
        raw_text: str,
        file_type: str,
        file_path: Optional[str],
        db_session: AsyncSession
    ) -> Tuple[DocumentRecord, List[DocumentChunk]]:
        """
        Saves document into database, splits into chunks, and stores in document_chunks.
        """
        doc = DocumentRecord(
            session_id=session_id,
            filename=filename,
            file_type=file_type,
            file_path=file_path,
            raw_text=raw_text
        )
        db_session.add(doc)
        await db_session.flush()

        chunks_text = self.chunk_text(raw_text)
        created_chunks = []
        for idx, chunk_content in enumerate(chunks_text):
            chunk = DocumentChunk(
                document_id=doc.id,
                session_id=session_id,
                chunk_index=idx,
                content=chunk_content,
                metadata_json={"source": filename, "chunk_id": idx}
            )
            db_session.add(chunk)
            created_chunks.append(chunk)

        await db_session.flush()
        logger.info(f"RAG: Ingested document '{filename}' into {len(created_chunks)} chunks for session {session_id}")
        return doc, created_chunks

    async def retrieve_relevant_chunks(
        self,
        query: str,
        session_id: str,
        db_session: AsyncSession,
        top_k: int = 3
    ) -> List[Dict[str, Any]]:
        """
        Retrieves top-K most relevant chunks for a user query using TF-IDF & Cosine Similarity.
        """
        # Fetch all chunks for the session
        stmt = select(DocumentChunk).where(DocumentChunk.session_id == session_id).order_by(DocumentChunk.chunk_index)
        res = await db_session.execute(stmt)
        chunks = res.scalars().all()

        if not chunks:
            return []

        chunk_texts = [c.content for c in chunks]

        # Use Scikit-Learn TF-IDF Vectorizer
        try:
            vectorizer = TfidfVectorizer(stop_words='english')
            tfidf_matrix = vectorizer.fit_transform(chunk_texts)
            query_vec = vectorizer.transform([query])

            # Calculate cosine similarities
            similarities = cosine_similarity(query_vec, tfidf_matrix).flatten()

            # Rank by score
            top_indices = np.argsort(similarities)[::-1][:top_k]

            results = []
            for rank, idx in enumerate(top_indices):
                score = float(similarities[idx])
                chunk = chunks[idx]
                results.append({
                    "chunk_id": chunk.id,
                    "chunk_index": chunk.chunk_index,
                    "content": chunk.content,
                    "score": round(score, 4),
                    "metadata": chunk.metadata_json or {}
                })
            return results
        except Exception as e:
            logger.warning(f"RAG retrieval fallback due to: {e}")
            # Fallback: return first chunks
            return [
                {
                    "chunk_id": c.id,
                    "chunk_index": c.chunk_index,
                    "content": c.content,
                    "score": 1.0,
                    "metadata": c.metadata_json or {}
                }
                for c in chunks[:top_k]
            ]


rag_service = RAGService()
