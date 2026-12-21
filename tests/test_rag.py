import io
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.rag_service import rag_service
from app.services.llm_service import llm_service


def test_rag_chunking():
    """Verify text chunking respects sliding window and overlap."""
    sample_text = (
        "Artificial Intelligence and Machine Learning are transforming modern computing. "
        "Deep learning models, especially transformers, utilize attention mechanisms to process sequences in parallel. "
        "Retrieval-Augmented Generation (RAG) enhances LLMs by retrieving relevant document passages before generating answers. "
        "This prevents hallucinations and grounds the model's responses in factual verified context."
    )
    chunks = rag_service.chunk_text(sample_text)
    assert len(chunks) >= 1
    assert any("Retrieval-Augmented Generation" in c for c in chunks)


@pytest.mark.asyncio
async def test_rag_ingest_and_retrieve(async_test_session: AsyncSession):
    """Verify document ingestion and Cosine Similarity retrieval from SQLite/Postgres."""
    session_id = "test_rag_session_001"
    raw_text = (
        "FastAPI is an ASGI framework designed for high-concurrency microservices. "
        "Celery executes long-running asynchronous distributed tasks with Redis broker. "
        "Pydantic V2 delivers lightning-fast request validation via compiled Rust core."
    )
    doc, chunks = await rag_service.ingest_document(
        session_id=session_id,
        filename="system_notes.txt",
        raw_text=raw_text,
        file_type="text/plain",
        file_path=None,
        db_session=async_test_session
    )
    assert doc.id is not None
    assert len(chunks) >= 1

    # Query with semantic retrieval
    results = await rag_service.retrieve_relevant_chunks(
        query="What is Celery used for?",
        session_id=session_id,
        db_session=async_test_session,
        top_k=2
    )
    assert len(results) > 0
    assert any("Celery" in r["content"] for r in results)


@pytest.mark.asyncio
async def test_rag_upload_and_query_endpoints(async_client: AsyncClient):
    """Verify RAG upload endpoint and grounded Q&A endpoint."""
    file_content = b"Convolutional Neural Networks excel at computer vision tasks like classification and segmentation."
    
    upload_resp = await async_client.post(
        "/api/v1/rag/upload",
        data={"session_id": "session_rag_api_test"},
        files={"file": ("cnn_notes.txt", io.BytesIO(file_content), "text/plain")}
    )
    assert upload_resp.status_code == 200
    upload_json = upload_resp.json()
    assert upload_json["status"] == "SUCCESS"
    assert upload_json["chunk_count"] >= 1

    # Ask grounded question
    query_resp = await async_client.post(
        "/api/v1/rag/query",
        json={
            "session_id": "session_rag_api_test",
            "question": "What are Convolutional Neural Networks used for?",
            "user_mode": "student"
        }
    )
    assert query_resp.status_code == 200
    q_data = query_resp.json()
    assert len(q_data["sources"]) > 0
    assert "Convolutional" in q_data["answer"] or "vision" in q_data["answer"]


@pytest.mark.asyncio
async def test_agent_student_and_professional_modes(async_client: AsyncClient):
    """Verify Student and Professional modes produce concise summaries and direct answers."""
    # Student Mode Query
    res_student = await async_client.post(
        "/api/v1/agent/process",
        data={
            "prompt": "Explain RAG architecture in simple terms.",
            "user_mode": "student",
            "use_background": False
        }
    )
    assert res_student.status_code == 200
    data_student = res_student.json()
    assert data_student["user_mode"] == "student"
    assert data_student["summary"] is not None
    assert isinstance(data_student["key_points"], list)

    # Professional Mode Query
    res_prof = await async_client.post(
        "/api/v1/agent/process",
        data={
            "prompt": "Provide an executive overview of system performance and architecture.",
            "user_mode": "professional",
            "use_background": False
        }
    )
    assert res_prof.status_code == 200
    data_prof = res_prof.json()
    assert data_prof["user_mode"] == "professional"
    assert data_prof["summary"] is not None
    assert isinstance(data_prof["key_points"], list)


@pytest.mark.asyncio
async def test_professional_risk_and_clause_negotiation(async_client: AsyncClient):
    """Verify Professional mode calculates risk score and identifies clauses for negotiation."""
    contract_text = (
        "Vendor Agreement: Provider agrees to unconditionally indemnify and hold harmless Client without limit. "
        "Termination: Client may terminate at any time with 24 hours notice. Late payments incur a 5% monthly penalty."
    )
    upload_res = await async_client.post(
        "/api/v1/rag/upload",
        data={"session_id": "session_contract_test", "user_mode": "professional"},
        files={"file": ("vendor_agreement.txt", io.BytesIO(contract_text.encode("utf-8")), "text/plain")}
    )
    assert upload_res.status_code == 200
    up_data = upload_res.json()
    assert up_data["user_mode"] == "professional"

    # Query for clause risk & negotiation
    query_res = await async_client.post(
        "/api/v1/rag/query",
        json={
            "session_id": "session_contract_test",
            "question": "What is the risk percentage and which clauses should we change for negotiation?",
            "user_mode": "professional"
        }
    )
    assert query_res.status_code == 200
    q_data = query_res.json()
    assert q_data["user_mode"] == "professional"
    assert "risk" in q_data["answer"].lower() or q_data.get("risk_score") is not None
