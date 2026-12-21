import uuid
import shutil
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, status

from app.core.config import settings
from app.services.vision_service import vision_service
from app.tasks.worker_tasks import TaskManager, celery_vision_analysis
from app.schemas.pydantic_models import ReceiptExtractionSchema

router = APIRouter(prefix="/vision", tags=["Vision Document Analysis"])


@router.post(
    "/analyze",
    response_model=ReceiptExtractionSchema,
    summary="Analyze Document / Receipt Image",
    description="Upload an image (jpg, png, webp) for visual OCR and extraction into a deterministic Pydantic schema."
)
async def analyze_image(
    file: UploadFile = File(..., description="Receipt or document image"),
    user_hint: Optional[str] = Form(default=None, description="Optional contextual hint for extraction")
):
    ext = Path(file.filename or "receipt.jpg").suffix.lower()
    if ext not in settings.ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid image format '{ext}'. Allowed extensions: {settings.ALLOWED_IMAGE_EXTENSIONS}"
        )

    task_id = str(uuid.uuid4())
    saved_filename = f"{task_id}{ext}"
    dest_path = settings.UPLOAD_DIR / saved_filename

    # Save to disk
    with open(dest_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # Read bytes for direct vision model inference
    with open(dest_path, "rb") as f:
        image_bytes = f.read()

    mime_type = file.content_type or "image/jpeg"
    extracted: ReceiptExtractionSchema = await vision_service.analyze_document_image(
        image_bytes=image_bytes,
        mime_type=mime_type,
        filename=file.filename or "receipt.jpg",
        user_hint=user_hint
    )
    return extracted
