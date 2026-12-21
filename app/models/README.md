# Models Layer (`app/models`)

## 1. Overview
The Models layer defines the relational schema for PostgreSQL using SQLAlchemy 2.0 declarative models. It provides strong data structures for storing chat interactions, extracted financial receipts, and system security audit trails.

---

## 2. Technologies Used & Why

### **SQLAlchemy Declarative Base**
- **Why it is used**: Provides an Object-Relational Mapping (ORM) layer that maps Python classes to PostgreSQL tables.
- **Advantages**:
  - **ACID Adherence**: Encapsulates all data operations within transactions (Atomicity, Consistency, Isolation, Durability).
  - **Schema Evolution & Portability**: Compatible with PostgreSQL and SQLite without changing model definitions.
  - **Strong Typing & Indexing**: Uses B-tree indexes on foreign keys, vendor names, and session IDs to guarantee $O(\log N)$ query performance.

---

## 3. Entity Breakdown

### **1. `UserHistory` (`user_history` table)**
- **Purpose**: Persists multimodal conversation sessions and interaction history.
- **Attributes**:
  - `id`: Primary key (autoincrement).
  - `session_id`: Client UUID for conversation thread tracking (indexed).
  - `user_prompt`: The user's input instruction or query.
  - `media_type`: `"text"`, `"audio"`, `"image"`, or `"multimodal"`.
  - `media_filename` / `media_path`: Stored path to uploaded assets.
  - `transcription`: Output from OpenAI Whisper API.
  - `ai_response`: Final textual response from the assistant.
  - `tool_called`: Name of the backend tool executed (if any).
  - `task_id`: Celery/Background task UUID for status correlation.
  - `created_at`: UTC timestamp.

### **2. `ReceiptRecord` (`receipt_records` table)**
- **Purpose**: Stores deterministic financial receipt data extracted by Vision LLMs or parsed from audio.
- **Attributes**:
  - `id`: Primary key.
  - `vendor_name`: Merchant or company name (indexed).
  - `total_amount`: Float transaction sum (guaranteed numeric by Pydantic interceptor).
  - `tax_amount`: Sales tax / VAT.
  - `currency`: 3-letter currency code (e.g., USD, EUR).
  - `category`: Expense classification (e.g., Groceries, Dining, Travel).
  - `items`: JSON array of line items (`item_name`, `quantity`, `price`).
  - `confidence_score`: Extraction certainty metric from LLM (0.0 to 1.0).

### **3. `AuditLog` (`audit_logs` table)**
- **Purpose**: Immutable security audit trail recording all Agentic Tool proposals.
- **Attributes**:
  - `id`: Primary key.
  - `action`: The tool requested (e.g. `TOOL_CALL:insert_extracted_receipt_data`).
  - `actor`: Entity initiating the action (`AI_AGENT`, `DIRECT_API`, `USER`).
  - `status`: Interception outcome (`SUCCESS`, `BLOCKED`, `VALIDATION_FAILED`).
  - `payload`: Exact JSON arguments evaluated.
  - `details`: Human-readable diagnostics or validation error traces.
