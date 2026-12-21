from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc

from app.core.database import get_db
from app.models.entities import ReceiptRecord, UserHistory, AuditLog
from app.schemas.pydantic_models import ReceiptExtractionSchema, ReceiptInsertToolInput
from app.tools.interceptor import ToolInterceptor

router = APIRouter(prefix="/data", tags=["Database & Audit Logs (PostgreSQL)"])


@router.get(
    "/receipts",
    summary="List Extracted Receipts",
    description="Retrieve all structured receipt records saved in PostgreSQL/SQLite."
)
async def list_receipts(
    limit: int = Query(default=50, ge=1, le=200),
    vendor: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_db)
):
    stmt = select(ReceiptRecord)
    if vendor:
        stmt = stmt.where(ReceiptRecord.vendor_name.ilike(f"%{vendor}%"))
    if category:
        stmt = stmt.where(ReceiptRecord.category.ilike(f"%{category}%"))
    stmt = stmt.order_by(desc(ReceiptRecord.created_at)).limit(limit)

    res = await db.execute(stmt)
    records = res.scalars().all()
    return [r.to_dict() for r in records]


@router.post(
    "/receipts",
    summary="Direct Deterministic Receipt Insert",
    description="Insert a receipt directly using strict Pydantic V2 validation and database transaction."
)
async def create_receipt(
    payload: ReceiptInsertToolInput,
    db: AsyncSession = Depends(get_db)
):
    success, res, record_id = await ToolInterceptor.execute_tool(
        tool_name="insert_extracted_receipt_data",
        arguments_json_or_dict=payload.model_dump(),
        session=db,
        actor="DIRECT_API"
    )
    return res


@router.get(
    "/summary",
    summary="Financial Spending Summary",
    description="Aggregate analytics of all receipts: total amount, receipt count, and category breakdown."
)
async def get_summary(db: AsyncSession = Depends(get_db)):
    success, res, _ = await ToolInterceptor.execute_tool(
        tool_name="query_expenses_summary",
        arguments_json_or_dict={},
        session=db,
        actor="API_CLIENT"
    )
    return res


@router.get(
    "/history",
    summary="User Interaction History",
    description="View past multimodal sessions, user prompts, audio transcriptions, and agent outputs."
)
async def list_history(
    limit: int = Query(default=50, ge=1, le=200),
    session_id: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_db)
):
    stmt = select(UserHistory)
    if session_id:
        stmt = stmt.where(UserHistory.session_id == session_id)
    stmt = stmt.order_by(desc(UserHistory.created_at)).limit(limit)

    res = await db.execute(stmt)
    items = res.scalars().all()
    return [item.to_dict() for item in items]


@router.get(
    "/audit-logs",
    summary="Security Audit Trail",
    description="Inspect audit logs for all agent actions, intercepted tools, and security validation statuses."
)
async def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db)
):
    stmt = select(AuditLog).order_by(desc(AuditLog.created_at)).limit(limit)
    res = await db.execute(stmt)
    logs = res.scalars().all()
    return [log.to_dict() for log in logs]
