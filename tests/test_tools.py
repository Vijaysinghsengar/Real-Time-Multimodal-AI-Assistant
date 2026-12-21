import pytest
from sqlalchemy import select
from app.tools.interceptor import ToolInterceptor
from app.models.entities import ReceiptRecord, AuditLog


@pytest.mark.asyncio
async def test_tool_interceptor_valid_receipt_insert(async_test_session):
    """
    Test that a valid tool proposal is intercepted, validated,
    persisted to database, and logged in the audit trail.
    """
    args = {
        "vendor_name": "Costco Wholesale",
        "total_amount": 154.30,
        "tax_amount": 11.20,
        "currency": "USD",
        "category": "Groceries",
        "receipt_date": "2026-11-16",
        "items": [{"item_name": "Paper Towels", "quantity": 1, "price": 24.99}]
    }

    success, res, record_id = await ToolInterceptor.execute_tool(
        tool_name="insert_extracted_receipt_data",
        arguments_json_or_dict=args,
        session=async_test_session,
        actor="AI_AGENT"
    )

    assert success is True
    assert record_id is not None
    assert res["vendor_name"] == "Costco Wholesale"

    # Verify database persistence
    stmt = select(ReceiptRecord).where(ReceiptRecord.id == record_id)
    rec = (await async_test_session.execute(stmt)).scalar_one()
    assert rec.total_amount == 154.30

    # Verify audit log was recorded
    audit_stmt = select(AuditLog).where(AuditLog.action == "TOOL_CALL:insert_extracted_receipt_data")
    audit = (await async_test_session.execute(audit_stmt)).scalar_one()
    assert audit.status == "SUCCESS"


@pytest.mark.asyncio
async def test_tool_interceptor_unauthorized_tool(async_test_session):
    """
    Test that unauthorized tools (e.g. rogue SQL execution attempts)
    are immediately blocked by the interceptor.
    """
    success, res, record_id = await ToolInterceptor.execute_tool(
        tool_name="execute_arbitrary_sql",
        arguments_json_or_dict={"query": "DROP TABLE receipts;"},
        session=async_test_session,
        actor="MALICIOUS_PROMPT"
    )

    assert success is False
    assert record_id is None
    assert "blocked" in res["error"].lower()

    # Verify security audit entry
    stmt = select(AuditLog).where(AuditLog.status == "BLOCKED")
    audit = (await async_test_session.execute(stmt)).scalar_one()
    assert audit.actor == "MALICIOUS_PROMPT"


@pytest.mark.asyncio
async def test_tool_interceptor_invalid_arguments_rejected(async_test_session):
    """
    Test that invalid parameters fail Pydantic validation before SQL execution.
    """
    bad_args = {
        "vendor_name": "Target",
        "total_amount": "not_a_valid_number"
    }

    success, res, _ = await ToolInterceptor.execute_tool(
        tool_name="insert_extracted_receipt_data",
        arguments_json_or_dict=bad_args,
        session=async_test_session,
        actor="AI_AGENT"
    )

    assert success is False
    assert "validation failed" in res["error"].lower()

    # Verify audit trail logs validation failure
    stmt = select(AuditLog).where(AuditLog.status == "VALIDATION_FAILED")
    audit = (await async_test_session.execute(stmt)).scalar_one()
    assert "validation error" in audit.details.lower()
