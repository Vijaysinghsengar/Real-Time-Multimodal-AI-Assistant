# API Layer (`app/api`)

## 1. Overview
The API layer defines the HTTP/REST routing infrastructure for the **Real-Time Multimodal AI Assistant**. It organizes all endpoints under a versioned namespace (`/api/v1`) using FastAPI's modular `APIRouter`.

---

## 2. Technologies Used & Why

### **FastAPI `APIRouter`**
- **Why it is used**: Provides clean modularization of routes without circular imports, allowing audio, vision, agent workflows, task polling, and database entities to be maintained in isolated files.
- **Advantages**:
  - **Automatic OpenAPI / Swagger Specification**: Automatically documents endpoint schemas, query parameters, request bodies, and response models at `/docs` and `/redoc`.
  - **Dependency Injection**: Seamlessly passes database sessions (`Depends(get_db)`) and background task queues (`BackgroundTasks`) directly into controller functions.
  - **High Concurrency via `async def`**: Routes execute non-blockingly on the asyncio event loop, permitting high throughput for concurrent I/O operations.

---

## 3. Module Breakdown
- `router.py`: The root router combining all sub-routers and exposing the `/health` diagnostic endpoint.
- `v1/audio.py`: Audio intake and transcription routing (Whisper STT).
- `v1/vision.py`: Image and document intake and structured extraction routing (Vision LLM).
- `v1/agent.py`: Unified multimodal agent endpoint accepting text, audio, and images.
- `v1/tasks.py`: Asynchronous polling endpoint for background Celery/Redis tasks.
- `v1/data.py`: Direct database management for receipts, user interaction history, and security audit logs.

---

## 4. Architectural Advantages
1. **Decoupled Business Logic**: Controllers do not contain raw SQL or heavy machine learning models; they delegate to `services/`, `tasks/`, and `tools/`.
2. **Deterministic Status Codes**: Proper HTTP status codes (`200 OK`, `202 Accepted` for background jobs, `400 Bad Request` for MIME errors, `404 Not Found`, and `422 Unprocessable Entity` for schema validation failures).
3. **MIME & Payload Safety**: Restricts incoming media to whitelisted audio and image formats before reading payloads into memory.
