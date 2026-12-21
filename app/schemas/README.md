# Schemas Layer (`app/schemas`)

## 1. Overview
The Schemas layer implements strict runtime data validation and schema enforcement using **Pydantic V2**. It acts as the deterministic boundary between untrusted external inputs (users and LLMs) and internal application logic.

---

## 2. Technologies Used & Why

### **Pydantic V2 (Rust-Powered Core)**
- **Why it is used**: LLMs are probabilistic token predictors that frequently hallucinate, omit required keys, or produce inconsistent types (e.g., returning string `"$124.99"` or `"one hundred dollars"` instead of numeric float `124.99`). Pydantic V2 forces all inputs and outputs through rigid validation contracts.
- **Advantages**:
  - **Rust Performance**: Core validation logic is implemented in Rust (`pydantic-core`), executing 5x–50x faster than pure Python validation libraries like Marshmallow or Pydantic V1.
  - **Automated Type Coercion & Sanitization**: `@field_validator` hooks clean string symbols, strip dollar signs, normalize categories, and enforce positive numbers.
  - **OpenAPI Schema Generation**: Automatically translates Python type hints into JSON Schema objects utilized by FastAPI's Swagger UI and OpenAI's Function Calling specifications.

---

## 3. Schema Classifications

### **1. Ingestion Schemas**
- `TextPromptRequest`: Validates incoming user instructions and session IDs.
- `MediaUploadValidation`: Validates MIME types against whitelisted formats (`audio/wav`, `image/jpeg`, etc.) and enforces file size boundaries.

### **2. Structured LLM Output Schemas**
- `ReceiptExtractionSchema`: Defines the exact JSON structure expected from OpenAI Vision / GPT-4o:
  - `vendor_name`: Non-empty string.
  - `total_amount`: Float with automatic currency symbol stripping.
  - `tax_amount`: Non-negative float.
  - `category`: Automatically normalized into standard categories (`Dining`, `Groceries`, `Office Supplies`, `Travel`, `Utilities`, `Healthcare`, `General`).
  - `items`: List of validated `ReceiptItem` objects.
  - `confidence_score`: Float bounded between `0.0` and `1.0`.

### **3. Deterministic Interceptor Schemas**
- `ReceiptInsertToolInput`: Validates arguments before executing database insertions. If the LLM generates a string for amount that cannot be coerced to a float, Pydantic halts execution immediately.
- `ExpenseQueryToolInput`: Validates search filters (vendor name, limit bounded between 1 and 100).
- `AuditLogToolInput`: Validates administrative audit entries.

### **4. Response Schemas**
- `TaskStatusResponse`: Response schema for polling background job progress (`PENDING`, `PROCESSING`, `SUCCESS`, `FAILURE`).
- `AgentProcessResponse`: Complete response contract returning conversational output, tool execution results, extracted visual data, and database record IDs.
