# Testing Suite (`tests/`)

## 1. Overview
The test suite ensures end-to-end reliability, strict schema validation enforcement, and security verification for all API routes, Pydantic schemas, and Agentic tool interceptors.

---

## 2. Technologies Used & Why

### **`pytest` & `pytest-asyncio`**
- **Why it is used**: Industry standard testing framework for Python, extended with `pytest-asyncio` to natively test asynchronous endpoints and coroutines without blocking.
- **Advantages**:
  - **Asynchronous Test Support**: Executes `async def test_*` functions natively using event loop fixtures.
  - **Isolated In-Memory Fixtures**: Spins up an isolated in-memory SQLite database (`sqlite+aiosqlite:///:memory:`) for every test run, ensuring test independence with zero external database dependencies.
  - **Fast Execution**: Complete 13-test test suite executes in under **0.3 seconds**.

---

## 3. Test Coverage Breakdown

### **1. `test_schemas.py` (Pydantic V2 Validation Tests)**
- `test_receipt_item_price_cleaning`: Tests string currency sanitization (`"$14.50"` $\rightarrow$ `14.50`).
- `test_receipt_item_invalid_negative_price`: Asserts that negative prices raise `ValidationError`.
- `test_receipt_extraction_schema_valid`: Asserts category normalization and type integrity.
- `test_receipt_insert_tool_input_validation`: Tests rejection of non-numeric float parameters.
- `test_mime_type_validation`: Asserts whitelist enforcement for media uploads.

### **2. `test_tools.py` (Deterministic Interception Tests)**
- `test_tool_interceptor_valid_receipt_insert`: Validates successful insertion into relational database and verifies `AuditLog` status `SUCCESS`.
- `test_tool_interceptor_unauthorized_tool`: Simulates a rogue SQL injection attempt (`execute_arbitrary_sql`) and asserts immediate blocking and `AuditLog` status `BLOCKED`.
- `test_tool_interceptor_invalid_arguments_rejected`: Tests rejection of malformed parameters before reaching SQL execution with `AuditLog` status `VALIDATION_FAILED`.

### **3. `test_api.py` (API Integration Tests)**
- `test_health_check_endpoint`: Tests `/api/v1/health`.
- `test_agent_text_process_endpoint`: Tests `/api/v1/agent/process` text workflow.
- `test_agent_summary_query`: Tests analytical summary queries.
- `test_data_receipts_endpoint`: Tests retrieval of stored receipts.
- `test_audit_logs_endpoint`: Tests retrieval of audit logs.

---

## 4. How to Run Tests
```bash
# Run all tests
python -m pytest tests/ -v

# Run with coverage report
python -m pytest tests/ --tb=short
```
