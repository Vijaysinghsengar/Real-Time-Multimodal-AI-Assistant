from typing import List, Optional, Dict, Any, Union
from pydantic import BaseModel, Field, field_validator, model_validator
from datetime import datetime


# ==========================================
# 1. Incoming Request Models
# ==========================================

class TextPromptRequest(BaseModel):
    """
    Standard incoming user prompt request.
    """
    session_id: Optional[str] = Field(default=None, description="Client session identifier")
    prompt: str = Field(..., min_length=1, max_length=4000, description="User instruction or question")
    use_background_task: bool = Field(default=False, description="Whether to dispatch to Celery background queue")


class MediaUploadValidation(BaseModel):
    """
    Validates uploaded file metadata (MIME type and size) before reading full payload.
    """
    filename: str
    content_type: str
    file_size_bytes: int

    @field_validator("content_type")
    @classmethod
    def validate_mime(cls, v: str) -> str:
        allowed = [
            "image/jpeg", "image/png", "image/webp", "image/jpg",
            "audio/wav", "audio/mpeg", "audio/mp3", "audio/ogg", "audio/x-m4a", "audio/m4a", "audio/webm"
        ]
        if v.lower() not in allowed:
            raise ValueError(f"Unsupported MIME type: {v}. Allowed formats: {allowed}")
        return v.lower()


# ==========================================
# 2. Strict LLM Structured Output Models
# ==========================================

class ReceiptItem(BaseModel):
    """
    Individual line item in an extracted receipt.
    """
    item_name: str = Field(..., description="Name or description of the purchased item")
    quantity: int = Field(default=1, ge=1, description="Quantity purchased")
    price: float = Field(..., ge=0.0, description="Unit price or total item cost")

    @field_validator("price", mode="before")
    @classmethod
    def parse_price(cls, v: Any) -> float:
        if isinstance(v, str):
            # Clean string price representations like "$12.99" or " 12.99 USD "
            cleaned = v.replace("$", "").replace("USD", "").replace(",", "").strip()
            return float(cleaned)
        return float(v)


class ReceiptExtractionSchema(BaseModel):
    """
    Strict deterministic schema for LLM structured output.
    Used by OpenAI JSON mode / instructor to guarantee data integrity before SQL operations.
    """
    vendor_name: str = Field(..., min_length=1, description="Name of the merchant or store")
    total_amount: float = Field(..., ge=0.0, description="Total transaction amount")
    tax_amount: float = Field(default=0.0, ge=0.0, description="Sales tax amount")
    currency: str = Field(default="USD", max_length=10, description="Currency code (USD, EUR, etc.)")
    category: str = Field(default="General", description="Expense category e.g. Dining, Groceries, Electronics")
    receipt_date: Optional[str] = Field(default=None, description="Transaction date (YYYY-MM-DD or readable)")
    items: List[ReceiptItem] = Field(default_factory=list, description="Extracted line items")
    confidence_score: float = Field(default=0.95, ge=0.0, le=1.0, description="Model extraction confidence")
    notes: Optional[str] = Field(default=None, description="Additional contextual notes or remarks")

    @field_validator("total_amount", mode="before")
    @classmethod
    def clean_total_amount(cls, v: Any) -> float:
        if isinstance(v, str):
            cleaned = v.replace("$", "").replace(",", "").replace("USD", "").strip()
            return float(cleaned)
        return float(v)

    @field_validator("category")
    @classmethod
    def normalize_category(cls, v: str) -> str:
        standard = [
            ("din", "Dining"),
            ("grocer", "Groceries"),
            ("office", "Office Supplies"),
            ("travel", "Travel"),
            ("util", "Utilities"),
            ("health", "Healthcare"),
            ("general", "General")
        ]
        v_low = v.lower()
        for prefix, cat in standard:
            if prefix in v_low:
                return cat
        return v.title()


# ==========================================
# 3. Agentic Function Calling / Tool Inputs
# ==========================================

class ReceiptInsertToolInput(BaseModel):
    """
    Deterministic interception schema for 'insert_extracted_receipt_data'.
    Guarantees the AI cannot inject malformed parameters or rogue types.
    """
    vendor_name: str = Field(..., min_length=1, max_length=255)
    total_amount: float = Field(..., ge=0.0)
    tax_amount: Optional[float] = Field(default=0.0, ge=0.0)
    currency: str = Field(default="USD", max_length=10)
    category: str = Field(default="General", max_length=64)
    receipt_date: Optional[str] = None
    items: Optional[List[Dict[str, Any]]] = None
    notes: Optional[str] = None

    @field_validator("total_amount", mode="before")
    @classmethod
    def validate_amount_float(cls, v: Any) -> float:
        try:
            return float(str(v).replace("$", "").replace(",", "").strip())
        except (ValueError, TypeError):
            raise ValueError(f"Invalid total_amount '{v}'. Must be a valid numeric float.")


class ExpenseQueryToolInput(BaseModel):
    """
    Deterministic interception schema for querying expenses.
    """
    vendor_name: Optional[str] = Field(default=None, description="Optional vendor filter")
    category: Optional[str] = Field(default=None, description="Optional category filter")
    limit: int = Field(default=10, ge=1, le=100, description="Max records to return")


class AuditLogToolInput(BaseModel):
    """
    Deterministic interception schema for logging audit actions.
    """
    action: str = Field(..., min_length=3)
    status: str = Field(default="SUCCESS")
    details: str = Field(..., min_length=1)


# ==========================================
# 4. Outgoing Response Models
# ==========================================

class TaskStatusResponse(BaseModel):
    """
    Polling response for Celery/Background task queue.
    """
    task_id: str
    status: str  # "PENDING", "PROCESSING", "SUCCESS", "FAILURE"
    progress: int = Field(default=0, ge=0, le=100)
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    created_at: Optional[str] = None


class ClauseNegotiationAnalysis(BaseModel):
    """
    Detailed clause breakdown for contract negotiation and risk analysis.
    """
    clause_title: str
    current_clause: str
    risk_level: str = "Medium"  # "Low", "Medium", "High", "Critical"
    risk_reason: str
    suggested_revision: str


class AgentProcessResponse(BaseModel):
    """
    Unified multimodal agent response model.
    """
    session_id: str
    status: str
    media_type: str
    user_mode: str = Field(default="student", description="'student' or 'professional'")
    user_prompt: Optional[str] = None
    transcription: Optional[str] = None
    summary: Optional[str] = Field(default=None, description="Concise mode-specific summary")
    key_points: Optional[List[str]] = Field(default=None, description="Key bullet takeaways")
    qa_answer: Optional[str] = Field(default=None, description="Direct answer to follow-up questions")
    ai_response: str
    tool_executed: Optional[str] = None
    tool_result: Optional[Dict[str, Any]] = None
    extracted_data: Optional[Dict[str, Any]] = None
    database_record_id: Optional[int] = None
    task_id: Optional[str] = None
    retrieved_sources: Optional[List[Dict[str, Any]]] = Field(default=None, description="RAG retrieved context chunks")
    
    # Professional Risk & Contract Negotiation Analytics
    risk_score: Optional[int] = Field(default=None, description="Calculated risk percentage (0-100%)")
    risk_level: Optional[str] = Field(default=None, description="Risk category: Low, Moderate, High, Critical")
    risky_clauses: Optional[List[Dict[str, Any]]] = Field(default=None, description="Clauses requiring amendment with suggested replacements")
    negotiation_tips: Optional[List[str]] = Field(default=None, description="Actionable negotiation tactics and leverage points")


class RAGQueryRequest(BaseModel):
    """
    RAG Question Asking Request schema.
    """
    session_id: str
    question: str
    user_mode: str = "student"


class RAGQueryResponse(BaseModel):
    """
    RAG Grounded Answer Response schema.
    """
    session_id: str
    question: str
    answer: str
    user_mode: str
    sources: List[Dict[str, Any]]
    risk_score: Optional[int] = None
    risk_level: Optional[str] = None
    risky_clauses: Optional[List[Dict[str, Any]]] = None
    negotiation_tips: Optional[List[str]] = None
