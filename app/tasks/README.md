# Tasks & Background Processing Layer (`app/tasks`)

## 1. Overview
The Tasks module handles background job offloading and distributed task management using **Celery** and **Redis**. It ensures that long-running media processing operations do not freeze the main web server or cause client HTTP timeouts.

---

## 2. Technologies Used & Why

### **1. Redis (Remote Dictionary Server)**
- **Why it is used**: Acts as the high-speed in-memory message broker and task result backend.
- **Advantages**:
  - **Microsecond Latency**: Because Redis stores data entirely in RAM, enqueueing jobs and checking task state introduces virtually zero overhead.
  - **Decoupled Architecture**: FastAPI only needs to write a lightweight JSON job ticket to Redis; it does not need to know where or when the task is executed.

### **2. Celery Distributed Task Queue**
- **Why it is used**: Manages background worker processes that pull job tickets from Redis and execute heavy AI inference outside the FastAPI process space.
- **Advantages**:
  - **Non-blocking Main Event Loop**: Transcribing a 5-minute audio file or running deep vision OCR takes 5 to 30 seconds. Offloading this work to Celery ensures the FastAPI HTTP server responds immediately with a `202 Accepted` status and a `task_id`.
  - **Horizontal Scalability**: If media processing traffic increases 100x, developers simply launch more Celery worker containers without altering any FastAPI API code.
  - **Task State & Retry Management**: Celery tracks states (`PENDING`, `PROCESSING`, `SUCCESS`, `FAILURE`) and provides built-in exponential backoff for transient API network failures.
  - **Dual-Mode Fallback**: Includes an in-process async `TaskManager` so developers can run and test the complete background pipeline even when Redis/Celery is not active locally.

---

## 3. Workflow Lifecycle

```mermaid
sequenceDiagram
    autonumber
    actor User as Client / Web UI
    participant API as FastAPI Web Server
    participant Redis as Redis Message Broker
    participant Worker as Celery Worker Process
    participant DB as PostgreSQL Database

    User->>API: POST /api/v1/agent/process (media file, use_background=true)
    API->>Redis: Enqueue Job Ticket (UUID task_id)
    API-->>User: HTTP 202 Accepted { "task_id": "...", "status": "QUEUED" }
    
    Worker->>Redis: Pop Next Job Ticket
    Worker->>Worker: Execute Whisper / Vision / Agent Tool Loop
    Worker->>DB: Persist Validated Data via SQLAlchemy
    Worker->>Redis: Store Result Payload & Status: SUCCESS

    loop Polling
        User->>API: GET /api/v1/tasks/{task_id}
        API->>Redis: Query AsyncResult(task_id)
        API-->>User: { "status": "PROCESSING", "progress": 70 }
    end
    User->>API: GET /api/v1/tasks/{task_id}
    API-->>User: { "status": "SUCCESS", "progress": 100, "result": {...} }
```
