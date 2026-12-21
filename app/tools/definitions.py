from typing import List, Dict, Any

# OpenAI Function Calling / Tools Specifications
AVAILABLE_TOOLS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "insert_extracted_receipt_data",
            "description": (
                "Insert an extracted and validated receipt into the PostgreSQL database. "
                "Use this tool when the user provides an image or voice description of a receipt "
                "and wants it saved to their financial records."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "vendor_name": {
                        "type": "string",
                        "description": "Name of the merchant, vendor, or store"
                    },
                    "total_amount": {
                        "type": "number",
                        "description": "Total amount paid (numeric float, without currency symbols)"
                    },
                    "tax_amount": {
                        "type": "number",
                        "description": "Sales tax or VAT amount included"
                    },
                    "currency": {
                        "type": "string",
                        "description": "3-letter currency code (e.g. USD, EUR, INR)",
                        "default": "USD"
                    },
                    "category": {
                        "type": "string",
                        "description": "Expense category (e.g. Dining, Groceries, Office Supplies, Travel, Utilities, General)"
                    },
                    "receipt_date": {
                        "type": "string",
                        "description": "Date of transaction in YYYY-MM-DD or readable format"
                    },
                    "items": {
                        "type": "array",
                        "description": "List of items purchased",
                        "items": {
                            "type": "object",
                            "properties": {
                                "item_name": {"type": "string"},
                                "quantity": {"type": "integer"},
                                "price": {"type": "number"}
                            },
                            "required": ["item_name", "price"]
                        }
                    },
                    "notes": {
                        "type": "string",
                        "description": "Any additional context, remarks, or notes"
                    }
                },
                "required": ["vendor_name", "total_amount"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "query_expenses_by_vendor",
            "description": "Search the database for previously recorded receipts and expenses matching a specific vendor name.",
            "parameters": {
                "type": "object",
                "properties": {
                    "vendor_name": {
                        "type": "string",
                        "description": "Name or partial name of vendor to search for"
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of records to retrieve (default 10)",
                        "default": 10
                    }
                },
                "required": ["vendor_name"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "query_expenses_summary",
            "description": (
                "Compute aggregated financial analytics from the PostgreSQL database: "
                "total sum spent, number of receipts logged, and breakdown by expense category."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "log_audit_event",
            "description": "Record a security or workflow audit event in the system audit trail table.",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "description": "Action name or identifier"},
                    "status": {"type": "string", "description": "Status code e.g. SUCCESS, WARNING, INFO"},
                    "details": {"type": "string", "description": "Detailed explanation of the event"}
                },
                "required": ["action", "details"]
            }
        }
    }
]
