import pytest
from pydantic import ValidationError
from app.schemas.pydantic_models import (
    ReceiptExtractionSchema,
    ReceiptItem,
    ReceiptInsertToolInput,
    MediaUploadValidation
)


def test_receipt_item_price_cleaning():
    """Verify that string dollar amounts are cleaned and coerced into floats."""
    item = ReceiptItem(item_name="Coffee Beans", quantity=2, price="$14.50")
    assert item.price == 14.50
    assert item.quantity == 2


def test_receipt_item_invalid_negative_price():
    """Verify that negative price violates ge=0.0 constraint."""
    with pytest.raises(ValidationError):
        ReceiptItem(item_name="Bad Item", quantity=1, price=-5.0)


def test_receipt_extraction_schema_valid():
    """Verify strict validation and category normalization."""
    data = {
        "vendor_name": "Trader Joe's",
        "total_amount": "$42.75",
        "tax_amount": 2.50,
        "currency": "USD",
        "category": "grocery shopping",
        "receipt_date": "2026-11-15",
        "items": [
            {"item_name": "Almond Butter", "quantity": 1, "price": 6.99},
            {"item_name": "Organic Apples", "quantity": 1, "price": 4.99}
        ]
    }
    schema = ReceiptExtractionSchema(**data)
    assert schema.vendor_name == "Trader Joe's"
    assert schema.total_amount == 42.75
    assert schema.category == "Groceries"  # Normalized
    assert len(schema.items) == 2


def test_receipt_insert_tool_input_validation():
    """Verify that deterministic interceptor schema prevents invalid non-numeric totals."""
    valid_input = {
        "vendor_name": "Home Depot",
        "total_amount": "89.20",
        "category": "Hardware"
    }
    obj = ReceiptInsertToolInput(**valid_input)
    assert obj.total_amount == 89.20

    with pytest.raises(ValidationError):
        ReceiptInsertToolInput(vendor_name="Home Depot", total_amount="invalid_currency_string")


def test_mime_type_validation():
    """Verify that allowed media MIME types pass and unsupported MIME types fail."""
    valid = MediaUploadValidation(
        filename="audio.wav",
        content_type="audio/wav",
        file_size_bytes=1024
    )
    assert valid.content_type == "audio/wav"

    with pytest.raises(ValidationError):
        MediaUploadValidation(
            filename="malicious.exe",
            content_type="application/x-msdownload",
            file_size_bytes=5000
        )
