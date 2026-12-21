import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_check_endpoint(async_client: AsyncClient):
    """Verify system health endpoint returns 200 OK and expected architecture flags."""
    response = await async_client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "FastAPI" in data["async_architecture"]


@pytest.mark.asyncio
async def test_agent_text_process_endpoint(async_client: AsyncClient):
    """Verify unified multimodal agent endpoint with text query."""
    response = await async_client.post(
        "/api/v1/agent/process",
        data={
            "prompt": "I spent $25.50 at Subway for lunch. Please save this receipt.",
            "use_background": False
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "COMPLETED"
    assert data["tool_executed"] == "insert_extracted_receipt_data"
    assert data["database_record_id"] is not None


@pytest.mark.asyncio
async def test_agent_summary_query(async_client: AsyncClient):
    """Verify agent query asking for spending summary."""
    response = await async_client.post(
        "/api/v1/agent/process",
        data={
            "prompt": "What is my total spending summary so far?",
            "use_background": False
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["tool_executed"] == "query_expenses_summary"
    assert "receipts" in data["ai_response"].lower()


@pytest.mark.asyncio
async def test_data_receipts_endpoint(async_client: AsyncClient):
    """Verify receipts listing endpoint."""
    response = await async_client.get("/api/v1/data/receipts")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_audit_logs_endpoint(async_client: AsyncClient):
    """Verify audit logs listing endpoint."""
    response = await async_client.get("/api/v1/data/audit-logs")
    assert response.status_code == 200
    assert isinstance(response.json(), list)
