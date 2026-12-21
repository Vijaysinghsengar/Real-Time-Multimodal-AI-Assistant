# Real-Time Multimodal AI Assistant with RAG & Contract Risk Intelligence

[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Groq LPU](https://img.shields.io/badge/Groq_LPU-120B_LLM-F55036.svg?logo=groq&logoColor=white)](https://groq.com)
[![Whisper](https://img.shields.io/badge/Whisper-large--v3--turbo-00A67E.svg?logo=openai&logoColor=white)](https://openai.com)
[![Pydantic V2](https://img.shields.io/badge/Pydantic-V2_Rust_Core-e92063.svg?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/latest/)
[![RAG Engine](https://img.shields.io/badge/RAG-TF--IDF_&_Cosine_Similarity-FF6F00.svg?logo=scikitlearn&logoColor=white)](https://scikit-learn.org)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16_Asyncpg-336791.svg?logo=postgresql&logoColor=white)](https://www.postgresql.org)
[![SQLite Fallback](https://img.shields.io/badge/SQLite-Async_Auto--Healing-003B57.svg?logo=sqlite&logoColor=white)](https://www.sqlite.org)
[![Celery](https://img.shields.io/badge/Celery-Distributed_Tasks-37814A.svg?logo=celery&logoColor=white)](https://docs.celeryq.dev)
[![Redis](https://img.shields.io/badge/Redis-Broker_%26_Cache-DC382D.svg?logo=redis&logoColor=white)](https://redis.io)
[![Docker](https://img.shields.io/badge/Docker-Compose_Ready-2496ED.svg?logo=docker&logoColor=white)](https://www.docker.com)
[![Tests](https://img.shields.io/badge/Tests-18%20Passed%20(100%25)-brightgreen.svg)]()

> **Enterprise-Grade Multimodal AI Architecture**: Built strictly in accordance with modern distributed systems design. Concurrently ingests heterogeneous documents (PDFs, images, audio recordings, plain text), indexes content via sliding-window semantic chunking and TF-IDF vectorization, and powers two specialized operational modes:
> 1. 🎓 **Student Mode**: Synthesizes concise study notes and answers revision questions in plain, accessible English with source citations.
> 2. 💼 **Professional Mode**: Delivers boardroom executive briefings, evaluates **overall contractual risk percentages (0–100%)**, flags hazardous clauses, and drafts **negotiated redline clauses** with 1-click clipboard copying.

---

## Table of Contents
1. [Executive Summary & Core Objectives](#1-executive-summary--core-objectives)
2. [Exhaustive Technology Stack Justification & Advantages](#2-exhaustive-technology-stack-justification--advantages)
3. [End-to-End System Architecture Pipelines](#3-end-to-end-system-architecture-pipelines)
   - [3.1 Multimodal Ingestion Pipeline](#31-multimodal-ingestion-pipeline)
   - [3.2 RAG Vector Search & Chunk Retrieval Pipeline](#32-rag-vector-search--chunk-retrieval-pipeline)
   - [3.3 Dual-Persona Reasoning & Prompt Routing Engine](#33-dual-persona-reasoning--prompt-routing-engine)
   - [3.4 Professional Contract Risk & Clause Negotiation Engine](#34-professional-contract-risk--clause-negotiation-engine)
   - [3.5 Deterministic Security & Tool Interception Firewall](#35-deterministic-security--tool-interception-firewall)
   - [3.6 Asynchronous Task Offloading (Celery + Redis)](#36-asynchronous-task-offloading-celery--redis)
4. [System Architecture & Visual Diagrams](#4-system-architecture--visual-diagrams)
   - [4.1 High-Level Architecture Flowchart](#41-high-level-architecture-flowchart)
   - [4.2 End-to-End Data Processing Pipeline Flowchart](#42-end-to-end-data-processing-pipeline-flowchart)
   - [4.3 Professional Risk & Clause Negotiation Flowchart](#43-professional-risk--clause-negotiation-flowchart)
   - [4.4 Full Request-Response Sequence Diagram](#44-full-request-response-sequence-diagram)
   - [4.5 Relational Database Schema (ER Diagram)](#45-relational-database-schema-er-diagram)
5. [Detailed Walkthrough of the Two Operating Modes](#5-detailed-walkthrough-of-the-two-operating-modes)
   - [5.1 Student Study Notes & Tutoring Mode](#51-student-study-notes--tutoring-mode)
   - [5.2 Professional Executive Briefing & Contract Negotiation Mode](#52-professional-executive-briefing--contract-negotiation-mode)
6. [Complete REST API Reference](#6-complete-rest-api-reference)
7. [Installation, Setup & Quickstart Guide](#7-installation-setup--quickstart-guide)
8. [Automated Verification & Test Suite](#8-automated-verification--test-suite)
9. [Project Directory & File Structure](#9-project-directory--file-structure)
10. [Viva & Technical Interview Defense Guide](#10-viva--technical-interview-defense-guide)

---

## 1. Executive Summary & Core Objectives

### 1.1 The Problem
The overwhelming majority of generative AI applications are fragile **"wrapper scripts"** that synchronously send raw user prompts to an external API. This naive design suffers from critical production failure modes:
1. **Unbounded Hallucination**: Without contextual grounding, LLMs fabricate facts, numbers, citations, and legal commitments.
2. **Synchronous Thread Starvation**: Processing multimodal files (PDF extraction, audio transcription, vector search) synchronously inside web request handlers blocks the server worker pool, collapsing throughput.
3. **Database Corruption & Security Risks**: Allowing probabilistic LLM outputs to directly execute SQL or mutate database records risks data integrity failures and parameter injection.
4. **Lack of Contextual Specialization**: Generic chat interfaces cannot distinguish between a student reviewing lecture materials and a corporate executive negotiating an indemnity clause in a Master Services Agreement.

### 1.2 Our Solution
This project implements a **Real-Time Multimodal AI Assistant** engineered as a resilient, production-ready distributed system:
- **Multimodal Ingestion**: Concurrently accepts academic papers, commercial contracts, lecture voice memos, scans, and notes across PDF, TXT, WAV, MP3, PNG, and JPG.
- **RAG Grounding**: Implements sliding-window semantic chunking with **Scikit-Learn TF-IDF vectorization and Cosine Similarity** ranking to ground every assertion strictly on retrieved evidence.
- **Ultra-Fast LLM Inference**: Powered by **Groq LPU hardware running the 120-Billion parameter `openai/gpt-oss-120b` model** and **`whisper-large-v3-turbo`**, yielding sub-second reasoning latency.
- **Dual-Persona Interface**:
  - **Student Mode**: Creates clean study notes, explains complex concepts in plain language, and answers revision queries.
  - **Professional Mode**: Calculates a quantitative **Risk Score Percentage (0–100%)**, excerpts dangerous clauses, and drafts **negotiated redline clauses** with 1-click clipboard copying.
- **Deterministic Interception Firewall**: Uses compiled **Pydantic V2** schemas to validate and sanitize parameters before committing any database transaction.
- **Zero-Downtime Database Architecture**: Employs **SQLAlchemy 2.0 Async** targeting **PostgreSQL via `asyncpg`** with an automatic SQLite async fallback.

---

## 2. Exhaustive Technology Stack Justification & Advantages

The table below details every technology used in the codebase, its specific responsibility, why it was chosen, and its technical advantage over alternatives:

| Technology | Category | Role in This Project | Why Chosen & Technical Advantage |
| :--- | :--- | :--- | :--- |
| **FastAPI** `0.110+` | Web Framework (ASGI) | Powers all REST API endpoints, file uploads, OpenAPI auto-docs, and async dependency injection. | **Asynchronous ASGI Standard**: Built on Starlette and Pydantic. Handles thousands of concurrent non-blocking HTTP requests per process, outperforming synchronous WSGI frameworks like Flask or Django by up to 300%. |
| **Uvicorn** | ASGI Web Server | Production async HTTP/WebSocket server running on `http://127.0.0.1:8000`. | **High-Throughput Event Loop**: Uses `uvloop` (compiled C-binding to `libuv`), providing high concurrency and minimal latency under heavy I/O loads. |
| **Groq LPU & API** | Inference Acceleration | High-speed inference engine for LLM chat completions and speech-to-text. | **Language Processing Units (LPUs)**: Groq's Tensor Streaming Processors execute open-weight foundation models at 300–500 tokens/second, eliminating waiting times compared to traditional GPU cloud instances. |
| **`openai/gpt-oss-120b`** | Foundation LLM | Core reasoning model for RAG summarization, grounded Q&A, risk scoring, and clause redlining. | **120B Parameter Open-Weight Architecture**: Outperforms smaller 8B/70B models in legal analysis, contractual nuances, multi-step deductive reasoning, and structured markdown synthesis. |
| **`whisper-large-v3-turbo`** | Speech Recognition (ASR) | Converts audio recordings and voice notes into text. | **Noise-Robust Multilingual Transcription**: State-of-the-art transformer-based speech recognition model. Accurate across technical jargon, accents, and background acoustic noise. |
| **Pydantic V2** | Schema Enforcement & Validation | Defines, validates, and serializes all API schemas, tool payloads, and incoming form data. | **Rust-Compiled Core**: Rewritten in Rust (`pydantic-core`), delivering 5x to 20x faster data validation than Pydantic V1 and standard Python dataclasses, guaranteeing strict runtime type safety. |
| **Scikit-Learn** | RAG Vector Search & Embeddings | Implements `TfidfVectorizer` and `cosine_similarity` for top-$K$ semantic chunk retrieval. | **Deterministic, Zero-External-Dependency Retrieval**: Provides local semantic ranking across document chunks without requiring heavy external vector database microservices (e.g. Milvus, Pinecone). |
| **PyPDF2** | Document Parsing | Extracts text, page numbers, and structural metadata from multi-page PDF documents. | **Lightweight Native Python Extraction**: Extracts raw text streams directly from PDF files without requiring external system binaries or cloud dependencies. |
| **Pillow (PIL)** | Image Processing | Validates document scans, extracts image dimensions, resolutions, and MIME headers. | **Standard Python Imaging Library**: Fast byte-level inspection and validation of visual media formats (`.png`, `.jpg`, `.webp`). |
| **SQLAlchemy 2.0 (Async)** | Object-Relational Mapping (ORM) | Manages database models (`DocumentRecord`, `DocumentChunk`, `UserHistory`, `AuditLog`) and ACID transactions. | **Modern Async/Await ORM**: Fully compatible with Python `asyncio`, connection pooling, dynamic statement generation, and automatic transaction rollback on failure. |
| **Asyncpg** | PostgreSQL Database Driver | High-speed native asynchronous driver connecting SQLAlchemy to PostgreSQL. | **Binary Protocol Driver**: The fastest PostgreSQL driver available for Python. Communicates over the native PostgreSQL wire protocol without Python-C wrapping overhead. |
| **Aiosqlite** | Local Database Fallback Driver | Provides asynchronous SQLite connection handling when running without PostgreSQL. | **Auto-Healing Local Resilience**: Enables zero-configuration development; if PostgreSQL is unreachable, the system automatically falls back to local SQLite without crashing. |
| **Celery** | Distributed Task Queue | Dispatches long-running background tasks (e.g., massive multi-page document pipelines). | **Decoupled Asynchronous Compute**: Offloads CPU-intensive operations away from the HTTP request-response cycle, preventing request timeouts. |
| **Redis** | In-Memory Broker & Cache | Message broker and result backend for Celery distributed tasks. | **Microsecond In-Memory Latency**: Extremely fast in-memory key-value data structure store, enabling non-blocking task delivery and status polling. |
| **Docker & Docker Compose** | Containerization | Packages the application, Celery workers, PostgreSQL, and Redis into an orchestrated multi-container stack. | **Reproducible Production Environment**: Eliminates "works on my machine" issues by isolating dependencies, networking, and environment variables into portable containers. |
| **Pytest & Pytest-Asyncio** | Automated Testing | Comprehensive automated unit, integration, and endpoint test suite (18 tests). | **Asynchronous Test Execution**: Native testing of async routes, in-memory SQLite fixtures, schema validations, and end-to-end RAG workflows. |
| **HTML5 / CSS3 / Vanilla JS** | Web Interface (Frontend) | Interactive dark-mode dashboard with dual-mode toggle, drag-and-drop uploads, risk gauge, and redlines. | **Zero-Framework Architecture**: No heavy Node.js, Webpack, or React build step required. Loads in milliseconds, handles reactive DOM updates, and includes 1-click clipboard copy. |

---

## 3. End-to-End System Architecture Pipelines

```mermaid
flowchart TD
    subgraph INGESTION["1. Multimodal Ingestion Layer"]
        PDF["PDF Documents"]
        AUDIO["Audio Notes (WAV, MP3)"]
        IMG["Document Images (PNG, JPG)"]
        TXT["Plain Text & Markdown"]
    end

    subgraph PROCESSING["2. Parsing & Speech-to-Text"]
        P_PDF["PyPDF2 Page Parser"]
        P_WHISPER["Groq Whisper-Large-v3-Turbo"]
        P_IMG["Pillow Image Inspection"]
        P_TXT["UTF-8 Stream Reader"]
    end

    subgraph RAG_INDEX["3. RAG Semantic Chunking & Vector Engine"]
        CHUNKER["Sliding-Window Sentence Chunker (250w / 50w overlap)"]
        TFIDF["Scikit-Learn TF-IDF Vectorizer"]
        COSINE["Cosine Similarity Scoring Engine"]
        DB_CHUNKS["SQLAlchemy Async Database (Chunks Table)"]
    end

    subgraph ROUTER["4. Dual-Persona Intelligence Router"]
        STUDENT["🎓 Student Mode\n• Study Notes Summary\n• Plain English Concepts\n• Revision Q&A"]
        PROFESSIONAL["💼 Professional Mode\n• Executive Briefing\n• Risk Score % Gauge\n• Clause Redline Cards\n• Negotiation Tactics"]
    end

    subgraph INFERENCE["5. Ultra-Fast Foundation LLM Layer"]
        GROQ["Groq LPU Acceleration\n(openai/gpt-oss-120b)"]
    end

    subgraph PRESENTATION["6. Modern Reactive UI Dashboard"]
        UI_SUM["Structured Summary Card"]
        UI_QA["Grounded Answer Bubble"]
        UI_RISK["🛡️ Risk Assessment Meter"]
        UI_REDLINE["⚠️ Clause Comparison & Redline Cards"]
        UI_SOURCES["🔍 Retrieved Document Sources Preview"]
    end

    PDF --> P_PDF
    AUDIO --> P_WHISPER
    IMG --> P_IMG
    TXT --> P_TXT

    P_PDF --> CHUNKER
    P_WHISPER --> CHUNKER
    P_IMG --> CHUNKER
    P_TXT --> CHUNKER

    CHUNKER --> DB_CHUNKS
    CHUNKER --> TFIDF
    TFIDF --> COSINE

    COSINE -->|Top-5 Context Chunks| ROUTER
    ROUTER --> GROQ
    GROQ --> UI_SUM
    GROQ --> UI_QA
    GROQ --> UI_RISK
    GROQ --> UI_REDLINE
    COSINE --> UI_SOURCES
```

### 3.1 Multimodal Ingestion Pipeline
1. **Multi-Format Ingestion**: The unified endpoint accepts files up to 25 MB.
2. **Format-Specific Extraction**:
   - **PDFs**: Extracted page-by-page via `PyPDF2.PdfReader`.
   - **Audio Files**: Processed by Groq's cloud-hosted `whisper-large-v3-turbo` model.
   - **Images**: Validated for corruption, format, and dimensions via `PIL.Image`.
   - **Plain Text**: Decoded using robust UTF-8 fallback readers.
3. **Storage**: Raw files are assigned UUID prefixes and persisted to the configured `uploads/` directory.

### 3.2 RAG Vector Search & Chunk Retrieval Pipeline
1. **Sliding-Window Chunking Algorithm**:
   To prevent semantic truncation at section boundaries, the raw document text is partitioned using a sliding word window:
   - Nominal Window Size ($W$): **250 words**
   - Window Overlap ($S$): **50 words**
   - Effective Step Size ($\Delta = W - S$): **200 words**
   - For a document of $N$ words, total chunks generated: $K = \lceil \max(0, N - S) / (W - S) \rceil$
2. **Database Persistence**:
   Each chunk is assigned an incremental `chunk_index` and stored in the `document_chunks` table linked by foreign key to its parent `document_records` entry.
3. **TF-IDF Mathematical Vectorization**:
   When a user query is submitted, `sklearn.feature_extraction.text.TfidfVectorizer(stop_words='english')` computes the term-frequency inverse-document-frequency matrix across all session chunks:
   - **Term Frequency**: $TF(t, d) = f_{t,d} / \sum_{t' \in d} f_{t',d}$
   - **Inverse Document Frequency**: $IDF(t, D) = \ln((1 + |D|) / (1 + |\{d \in D : t \in d\}|)) + 1$
   - **Composite TF-IDF Weight**: $w_{t,d} = TF(t, d) \times IDF(t, D)$
   - **Euclidean $L_2$ Normalization**: $\mathbf{v}_d = \mathbf{w}_d / \|\mathbf{w}_d\|_2$
4. **Cosine Similarity Context Ranking**:
   The query vector $\mathbf{q}$ and chunk vectors $\mathbf{d}$ are evaluated using `sklearn.metrics.pairwise.cosine_similarity`:
   $$\text{CosineSim}(\mathbf{q}, \mathbf{d}) = \frac{\mathbf{q} \cdot \mathbf{d}}{\|\mathbf{q}\|_2 \|\mathbf{d}\|_2} = \sum_{i=1}^{M} q_i d_i$$
5. **Top-$K$ Context Assembly**:
   The top-5 highest-scoring chunks are retrieved and formatted into an authoritative context block (`[Source Chunk #X]: "..."`), ensuring every response is mathematically grounded.

### 3.3 Dual-Persona Reasoning & Prompt Routing Engine
The engine routes queries dynamically based on the user's selected mode:
- **Student Mode (`student`)**:
  - Directs the LLM to act as a supportive educational tutor.
  - Generates clear study notes summaries.
  - Extracts 3–4 key concepts with intuitive real-world analogies.
  - Answers specific revision questions in simple, plain English without jargon.
- **Professional Mode (`professional`)**:
  - Directs the LLM to act as an executive legal, financial, and contract intelligence analyst.
  - Produces an executive briefing summarizing strategic impact and metrics.
  - Triggers the automated **Risk Assessment & Clause Negotiation Engine**.

### 3.4 Professional Contract Risk & Clause Negotiation Engine
When operating in Professional Mode on legal agreements, MSAs, proposals, or corporate policies, the system performs a three-tier risk evaluation:

```mermaid
flowchart LR
    A["Contract Context Chunks"] --> B["LLM Risk Analysis"]
    B --> C["1. Quantitative Risk Score\n(0 - 100% & Risk Level)"]
    B --> D["2. Clause Anomaly Detection\n(Indemnity, Termination, IP, Payment)"]
    B --> E["3. Strategic Counter-Proposals\n(Market Benchmarks & Leverage)"]

    D --> F["Redline Drafting Engine"]
    F --> G["Current Excerpt\nvs.\nNegotiated Replacement Clause"]
```

#### Contract Risk Scoring Formula & Weighting Matrix
The risk engine evaluates contract exposure according to the weighted hazard formula:

$$\text{Risk Score} = \min\left(100, \sum_{i=1}^{5} w_i \times \text{Severity}_i\right)$$

| Risk Category | Weight ($w_i$) | Hazardous Trigger Conditions | Recommended Counter-Strategy |
| :--- | :--- | :--- | :--- |
| **Financial Liability & Indemnity** | **35%** | Uncapped indemnity, unlimited liability, waiver of consequential damage exclusions. | Cap liability at 1x or 12-month aggregate fees paid; mandate mutual indemnification. |
| **Termination Asymmetry** | **25%** | Client immediate termination for convenience without notice or payment for work-in-progress. | Propose minimum 30-day notice with full milestone compensation. |
| **Intellectual Property Rights** | **20%** | Forced assignment of pre-existing background IP, unconditional work-for-hire transfers. | Preserve background IP; grant client non-exclusive license strictly to deliverables. |
| **Payment & Billing Terms** | **10%** | Net 90+ payment terms, subjective milestone approvals, compounding penalty fees. | Establish Net 30 terms with 1.5% late interest and objective acceptance criteria. |
| **Jurisdiction & Dispute Resolution** | **10%** | Distant foreign courts, unilateral arbitration clauses, waiver of jury trial. | Specify neutral local jurisdiction or mutual expedited AAA/ICC arbitration. |

1. **Risk Score & Severity Classification**: Classifies total exposure into **Low (0–30%)**, **Moderate (31–60%)**, **High (61–85%)**, or **Critical (86–100%)**.
2. **Clause Flagging**: Automatically excerpts the verbatim text of high-risk clauses.
3. **Redline Generation**: Generates market-standard, legally balanced counter-clauses with 1-click clipboard copying.
4. **Negotiation Tactics**: Supplies commercial leverage arguments and concession trade-offs for legal discussions.

### 3.5 Deterministic Security & Tool Interception Firewall
Probabilistic models must never be given unrestricted access to relational databases. This project employs a **Deterministic Tool Interception Firewall**:
1. When tool operations are detected (e.g., logging a receipt, querying historical spend), the engine intercepts the proposed parameters.
2. The payload is validated against strict Pydantic V2 models (`ReceiptInsertToolInput`, `ExpenseQueryToolInput`).
3. If parameters contain negative numbers, SQL injection characters, or invalid types, the firewall rejects the action *before* it reaches SQLAlchemy, preventing database corruption.

### 3.6 Asynchronous Task Offloading (Celery + Redis)
For processing massive documents (e.g., a 200-page book or hour-long lecture audio):
1. The client sets `use_background=true` in the request.
2. FastAPI immediately returns an HTTP 200 response with a `task_id` and status `QUEUED`.
3. The heavy extraction and vector indexing job is dispatched to a **Celery worker** via the **Redis** broker.
4. The client polls `GET /api/v1/tasks/{task_id}` until the state transitions to `SUCCESS`, ensuring the main web server threads remain free.

---

## 4. System Architecture & Visual Diagrams

### 4.1 High-Level Architecture Flowchart

```mermaid
flowchart TD
    CLIENT["Web Browser / Client Application"]

    subgraph FASTAPI_GATEWAY["FastAPI Application Gateway (ASGI)"]
        ROUTER["API Router (/api/v1)"]
        DEP_DB["Database Session Dependency (Scoped)"]
        CORS["CORS Middleware"]
    end

    subgraph ENGINE["Core Intelligence Engine"]
        RAG["RAG Service (TF-IDF & Cosine Similarity)"]
        LLM["LLM Service (Groq 120B / OpenAI)"]
        WHISPER["Whisper Service (Speech-to-Text)"]
        INTERCEPTOR["Deterministic Tool Interceptor"]
    end

    subgraph STORAGE["Persistence Layer"]
        PG[("PostgreSQL 16 (Asyncpg)\n[Primary]")]
        SQLITE[("SQLite Async (Aiosqlite)\n[Auto-Healing Fallback]")]
    end

    subgraph ASYNC_WORKER["Background Task Queue"]
        REDIS[("Redis Broker & Result Store")]
        CELERY["Celery Distributed Workers"]
    end

    CLIENT -->|HTTP REST / Multipart Upload| ROUTER
    ROUTER --> RAG
    ROUTER --> LLM
    ROUTER --> WHISPER
    LLM --> INTERCEPTOR

    ROUTER -.->|Offload Heavy Tasks| REDIS
    REDIS --> CELERY
    CELERY --> RAG

    DEP_DB --> PG
    PG -.->|Connection Failure| SQLITE
    INTERCEPTOR --> DEP_DB
    RAG --> DEP_DB
```

### 4.2 End-to-End Data Processing Pipeline Flowchart

```mermaid
flowchart LR
    FILE["Uploaded File / Prompt"] --> DETECT{"Detect Media Type"}
    
    DETECT -->|PDF| P_PDF["PyPDF2 Page Extraction"]
    DETECT -->|Audio| P_AUD["Groq Whisper Turbo Transcription"]
    DETECT -->|Image| P_IMG["PIL Header & Dimension Check"]
    DETECT -->|Text| P_TXT["UTF-8 Stream Parsing"]

    P_PDF --> CHUNK["Sliding Window Chunking\n(250 words / 50 overlap)"]
    P_AUD --> CHUNK
    P_IMG --> CHUNK
    P_TXT --> CHUNK

    CHUNK --> SAVE_DB["Store Chunks in Database"]
    SAVE_DB --> TFIDF["Compute TF-IDF Matrix"]
    
    USER_Q["User Question / Prompt"] --> VEC_Q["Vectorize Query"]
    TFIDF --> COS["Cosine Similarity Matrix Search"]
    VEC_Q --> COS
    
    COS --> TOP_K["Select Top-5 Semantic Chunks"]
    TOP_K --> PROMPT_BUILD["Assemble Grounded Prompt"]
    
    PROMPT_BUILD --> GROQ["Groq 120B LPU Inference"]
    GROQ --> PARSE["Parse Structured Sections"]
    
    PARSE --> RESP["JSON Response\n(Summary + Answer + Risk + Redlines)"]
```

### 4.3 Professional Risk & Clause Negotiation Flowchart

```mermaid
flowchart TD
    DOC["Contract / MSA / Legal Document"] --> CHUNKS["Retrieved Context Chunks"]
    
    subgraph ANALYSIS["Professional Risk Analysis"]
        EVAL["Evaluate Contractual Exposure"]
        EVAL --> SCORE["Calculate Risk Percentage (0 - 100%)"]
        EVAL --> LEVEL["Classify Risk Level: Low | Moderate | High | Critical"]
    end
    
    CHUNKS --> EVAL

    subgraph REDLINE["Clause Redline Engine"]
        FLAG["Flag Problematic Clauses\n(Indemnity, Termination, IP, Payment)"]
        FLAG --> EXCERPT["Extract Current Text"]
        FLAG --> RATIONALE["Analyze Risk & Legal Exposure"]
        FLAG --> DRAFT["Draft Negotiated Replacement Clause"]
    end
    
    CHUNKS --> FLAG

    subgraph TACTICS["Negotiation Strategy"]
        STRAT["Synthesize Market Benchmarks & Leverage Points"]
    end
    
    SCORE --> DASHBOARD["Professional Dashboard UI"]
    LEVEL --> DASHBOARD
    EXCERPT --> DASHBOARD
    RATIONALE --> DASHBOARD
    DRAFT --> DASHBOARD
    STRAT --> DASHBOARD
    
    DASHBOARD --> COPY["📋 1-Click Clipboard Copy to Counter-Offer"]
```

### 4.4 Full Request-Response Sequence Diagram

```mermaid
sequenceDiagram
    autonumber
    actor User as User / Browser
    participant API as FastAPI Gateway
    participant RAG as RAG Service
    participant Whisper as Groq Whisper
    participant DB as SQLAlchemy (Async)
    participant Groq as Groq LPU (120B LLM)

    User->>API: POST /api/v1/rag/upload (File + user_mode="professional")
    
    alt File is Audio
        API->>Whisper: Transcribe Audio Bytes
        Whisper-->>API: Transcribed Text Stream
    else File is PDF / Text
        API->>RAG: Extract Clean Document Text
        RAG-->>API: Raw Document Content
    end

    API->>RAG: Ingest Document & Generate Chunks
    RAG->>DB: INSERT into document_records & document_chunks
    DB-->>RAG: Records Committed (Flush)
    
    API->>Groq: Generate Initial Summary & Risk Overview (Top Chunks)
    Groq-->>API: Structured Response (Summary + Risk Assessment + Redlines)
    API-->>User: 200 OK (Summary, Risk %, Redlines, Source Chunks)

    opt User Asks Grounded Question
        User->>API: POST /api/v1/rag/query (Question + session_id)
        API->>RAG: Retrieve Top-5 Chunks (TF-IDF + Cosine Similarity)
        RAG->>DB: SELECT Chunks for Session
        DB-->>RAG: Session Chunks
        RAG-->>API: Top-5 Ranked Chunks
        API->>Groq: Prompt with Retrieved Context Chunks + Question
        Groq-->>API: Grounded Answer + Specific Clause Redlines
        API->>DB: INSERT into user_history
        API-->>User: 200 OK (Grounded Answer + Redline Cards)
    end
```

### 4.5 Relational Database Schema (ER Diagram)

```mermaid
erDiagram
    document_records ||--o{ document_chunks : "has many"
    document_records {
        int id PK
        string session_id
        string filename
        string file_type
        string file_path
        text raw_text
        text summary
        datetime created_at
    }

    document_chunks {
        int id PK
        int document_id FK
        string session_id
        int chunk_index
        text content
        json metadata_json
        datetime created_at
    }

    user_history {
        int id PK
        string session_id
        text user_prompt
        string media_type
        string media_filename
        string media_path
        text transcription
        text ai_response
        string user_mode
        text retrieved_sources
        string tool_called
        string status
        string task_id
        datetime created_at
    }

    receipt_records {
        int id PK
        string session_id
        string vendor_name
        float total_amount
        float tax_amount
        string currency
        string category
        date receipt_date
        json items_json
        text notes
        datetime created_at
    }

    audit_logs {
        int id PK
        string action
        string status
        text details
        datetime created_at
    }
```

---

## 5. Detailed Walkthrough of the Two Operating Modes

### 5.1 Student Study Notes & Tutoring Mode
Designed for high school and university students, self-directed learners, and researchers reviewing textbooks, lecture notes, or research papers:

```
+-----------------------------------------------------------------------+
|  🎓 Student Mode View                                                 |
+-----------------------------------------------------------------------+
|  • Summary: Clear, friendly, educational study notes summary           |
|  • Key Points: 💡 Core Concept, 📖 Revision Topic, 🎯 Exam Takeaway    |
|  • Q&A Tone: Explains difficult terms in plain English with analogies   |
|  • Citations: Explicitly references chunk numbers for verification    |
+-----------------------------------------------------------------------+
```

- **Clear Study Summaries**: Eliminates dense academic jargon while preserving core facts.
- **Key Revision Points**: Formats key concepts into scannable study bullet points.
- **Plain-English Explanations**: Defines technical terms using intuitive analogies.
- **Source Chunk References**: Points directly to source chunks so students can verify facts against original course material.

### 5.2 Professional Executive Briefing & Contract Negotiation Mode
Designed for corporate executives, legal counsel, procurement managers, and business leaders reviewing contracts, vendor agreements, and proposals:

```
+-----------------------------------------------------------------------+
|  💼 Professional Mode View                                            |
+-----------------------------------------------------------------------+
|  • Executive Briefing: High-impact summary of terms and exposure      |
|  • Risk Meter: 🛡️ Overall Risk Score (0-100%) and Severity Level      |
|  • Clause Comparison Cards:                                           |
|    - ⚠️ Current Problematic Excerpt from the document                 |
|    - 💡 Exposure Rationale (Why this clause is risky)                 |
|    - ✅ Suggested Negotiated Redline (Market-standard counter-clause)  |
|    - 📋 1-Click "Copy Revision" Button for immediate redlining        |
|  • Strategic Leverage Points: Commercial negotiation tactics          |
+-----------------------------------------------------------------------+
```

- **Boardroom Executive Briefings**: Concise synthesis of commercial terms and strategic implications.
- **Risk Score Percentage Gauge**: Quantifies document risk (e.g., `78% High Risk` or `35% Moderate Risk`) based on financial, legal, and operational exposure.
- **Redline Comparison Cards**: Automatically flags hazardous clauses (indemnity, termination, IP rights, payment penalties) and provides market-standard replacement text.
- **1-Click Copy**: Allows users to instantly copy negotiated clauses to their clipboard.
- **Negotiation Leverage Points**: Actionable negotiation tactics to use in discussions with counterparties.

---

## 6. Complete REST API Reference

The interactive Swagger/OpenAPI documentation is available at `http://127.0.0.1:8000/docs`.

### 6.1 `POST /api/v1/rag/upload`
Uploads and indexes any PDF, audio, image, or text file into the RAG engine and generates the initial mode-tailored summary and risk evaluation.

**Form Data Parameters**:
- `file`: Multipart file upload (PDF, TXT, WAV, MP3, PNG, JPG).
- `session_id` *(optional)*: Session UUID string. If omitted, one is generated automatically.
- `user_mode`: `"student"` or `"professional"` (default: `"student"`).

**Sample Response (`200 OK`)**:
```json
{
  "status": "SUCCESS",
  "session_id": "contract_session_live_01",
  "document_id": 4,
  "filename": "master_consulting_agreement.txt",
  "file_type": "text",
  "chunk_count": 4,
  "user_mode": "professional",
  "summary": "The Master Consulting Agreement imposes one-sided payment terms, uncapped indemnification, and a sweeping transfer of pre-existing intellectual property...",
  "key_points": [
    "Unlimited indemnity obligations without fault carve-outs",
    "One-sided 24-hour termination right in favor of Client",
    "Loss of pre-existing background IP upon deliverable handover"
  ],
  "risk_score": 78,
  "risk_level": "High",
  "risky_clauses": [
    {
      "clause_title": "Indemnification (Sec 5)",
      "current_clause": "Provider agrees to unconditionally indemnify, defend, and hold harmless Client against any and all claims, losses, or legal fees without any liability limitation.",
      "risk_level": "High",
      "risk_reason": "Unlimited liability exposes Provider to catastrophic financial loss; no carve-outs for third-party IP or gross negligence.",
      "suggested_revision": "Provider shall indemnify, defend and hold harmless Client to the extent of Provider's gross negligence, willful misconduct, or breach of this Agreement, subject to a liability cap equal to the total fees paid under this Agreement."
    }
  ],
  "negotiation_tips": [
    "Cite market standards for indemnity caps (typically 1-2x annual contract value).",
    "Propose mutual 30-day notice and cure periods prior to any termination."
  ],
  "sources": [
    {
      "id": 12,
      "document_id": 4,
      "chunk_index": 0,
      "content": "Master Consulting Agreement: Section 5 (Indemnification)...",
      "metadata": { "source": "master_consulting_agreement.txt", "chunk_id": 0 }
    }
  ]
}
```

---

### 6.2 `POST /api/v1/rag/query`
Submits a follow-up question grounded strictly in the context of previously uploaded documents.

**Request Body (`application/json`)**:
```json
{
  "session_id": "contract_session_live_01",
  "question": "What is our indemnification risk and what replacement clause should we propose?",
  "user_mode": "professional"
}
```

**Sample Response (`200 OK`)**:
```json
{
  "session_id": "contract_session_live_01",
  "question": "What is our indemnification risk and what replacement clause should we propose?",
  "answer": "Under Section 5, your indemnification risk is critical because liability is completely uncapped and lacks carve-outs for client negligence. You should propose capping liability at 12 months fees paid...",
  "user_mode": "professional",
  "risk_score": 78,
  "risk_level": "High",
  "risky_clauses": [
    {
      "clause_title": "Indemnification (Sec 5)",
      "current_clause": "Provider agrees to unconditionally indemnify, defend, and hold harmless...",
      "risk_level": "High",
      "risk_reason": "Uncapped exposure without fault limits.",
      "suggested_revision": "Provider's indemnity obligations shall be capped at total fees paid in the preceding 12 months..."
    }
  ],
  "negotiation_tips": [
    "Insist on mutual liability caps.",
    "Carve out gross negligence and client-supplied specifications."
  ],
  "sources": [
    {
      "chunk_id": 12,
      "chunk_index": 0,
      "content": "Section 5 (Indemnification): Provider agrees to unconditionally...",
      "score": 0.6241
    }
  ]
}
```

---

### 6.3 `POST /api/v1/agent/process`
Unified multimodal agent endpoint supporting raw text prompts, file attachments, and synchronous or asynchronous execution.

**Form Data Parameters**:
- `prompt`: Text query or instruction string.
- `session_id`: Session UUID string.
- `user_mode`: `"student"` or `"professional"`.
- `use_background`: `false` (default: synchronous RAG) or `true` (Celery background worker).
- `file` *(optional)*: Multipart file attachment.

---

### 6.4 `GET /api/v1/health`
System liveness and architecture health endpoint.

**Sample Response (`200 OK`)**:
```json
{
  "status": "healthy",
  "service": "Real-Time Multimodal AI Assistant",
  "version": "1.0.0",
  "database": "connected",
  "mock_ai_mode": false,
  "async_architecture": "FastAPI (ASGI) + RAG (Vector Search) + Celery (Redis) + SQLAlchemy Async"
}
```

---

## 7. Installation, Setup & Quickstart Guide

### 7.1 Prerequisites
- **Python**: Version `3.11` recommended.
- **Git**: Installed and available in your terminal.
- **Operating System**: Windows, macOS, or Linux.
- *(Optional)*: Docker Desktop (if using containerized deployment).

---

### 7.2 Clone & Environment Configuration

```bash
# 1. Clone repository
git clone https://github.com/your-username/real-time-multimodal-ai-assistant.git
cd "Real-Time Multimodal AI Assistant"

# 2. Create and activate a Python virtual environment
python -m venv venv

# On Windows (PowerShell):
.\venv\Scripts\Activate.ps1
# On Linux / macOS:
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt
```

---

### 7.3 Configure Environment Variables (`.env`)

Create a `.env` file in the root directory:

```env
# ==========================================
# Real-Time Multimodal AI Assistant Configuration
# ==========================================
PROJECT_NAME="Real-Time Multimodal AI Assistant"
VERSION="1.0.0"
DEBUG=True

# Database Configuration (Auto-healing SQLite fallback enabled)
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/multimodal_ai
USE_SQLITE_FALLBACK=True

# Groq LPU Ultra-Fast LLM API Configuration
GROK_API="your_groq_api_key_here"
GROQ_API_KEY="your_groq_api_key_here"
GROQ_MODEL="openai/gpt-oss-120b"
GROQ_WHISPER_MODEL="whisper-large-v3-turbo"

# Celery & Redis (Optional for local development)
REDIS_URL=redis://localhost:6379/0

# Mock Switch (False = Live Groq/OpenAI Inference; True = High-Fidelity Offline Simulation)
MOCK_AI_SERVICES=False
```

---

### 7.4 Running the Application (Local Development)

Start the Uvicorn ASGI server:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Open your browser to:
- **Interactive Web Dashboard**: `http://127.0.0.1:8000/`
- **Swagger Interactive API Docs**: `http://127.0.0.1:8000/docs`
- **ReDoc API Documentation**: `http://127.0.0.1:8000/redoc`

---

### 7.5 Running with Docker Compose (Full Stack)

To run the complete distributed stack (FastAPI + PostgreSQL + Redis + Celery Worker):

```bash
docker-compose up --build
```

---

## 8. Automated Verification & Test Suite

The test suite covers schema validation, tool interception security, RAG chunking, Cosine Similarity retrieval, mode switching, and contract risk analysis.

Run all tests via `pytest`:

```powershell
python -m pytest tests/ -v
```

**Test Execution Results (18 / 18 Passed, 100% Green)**:
```
tests/test_api.py::test_health_check_endpoint PASSED                     [  5%]
tests/test_api.py::test_agent_text_process_endpoint PASSED               [ 11%]
tests/test_api.py::test_agent_summary_query PASSED                       [ 16%]
tests/test_api.py::test_data_receipts_endpoint PASSED                    [ 22%]
tests/test_api.py::test_audit_logs_endpoint PASSED                       [ 27%]
tests/test_rag.py::test_rag_chunking PASSED                              [ 33%]
tests/test_rag.py::test_rag_ingest_and_retrieve PASSED                   [ 38%]
tests/test_rag.py::test_rag_upload_and_query_endpoints PASSED            [ 44%]
tests/test_rag.py::test_agent_student_and_professional_modes PASSED      [ 50%]
tests/test_rag.py::test_professional_risk_and_clause_negotiation PASSED  [ 55%]
tests/test_schemas.py::test_receipt_item_price_cleaning PASSED           [ 61%]
tests/test_schemas.py::test_receipt_item_invalid_negative_price PASSED   [ 66%]
tests/test_schemas.py::test_receipt_extraction_schema_valid PASSED       [ 72%]
tests/test_schemas.py::test_receipt_insert_tool_input_validation PASSED  [ 77%]
tests/test_schemas.py::test_mime_type_validation PASSED                  [ 83%]
tests/test_tools.py::test_tool_interceptor_valid_receipt_insert PASSED   [ 88%]
tests/test_tools.py::test_tool_interceptor_unauthorized_tool PASSED      [ 94%]
tests/test_tools.py::test_tool_interceptor_invalid_arguments_rejected PASSED [100%]

======================== 18 passed in 16.66s ========================
```

---

## 9. Project Directory & File Structure

```
Real-Time Multimodal AI Assistant/
├── app/
│   ├── api/
│   │   ├── router.py                  # Master API Router assembling all v1 routes
│   │   └── v1/
│   │       ├── agent.py               # Unified multimodal agent endpoint
│   │       ├── audio.py               # Audio streaming and Whisper transcription
│   │       ├── data.py                # Database entity inspection endpoints
│   │       ├── rag.py                 # RAG upload, chunking, and grounded Q&A endpoints
│   │       ├── tasks.py               # Celery background task polling
│   │       └── vision.py              # Visual document extraction endpoint
│   ├── core/
│   │   ├── config.py                  # Pydantic V2 Settings, Groq/OpenAI keys, DB URLs
│   │   └── database.py                # SQLAlchemy AsyncEngine with SQLite auto-fallback
│   ├── models/
│   │   └── entities.py                # SQLAlchemy Models: DocumentRecord, DocumentChunk, etc.
│   ├── schemas/
│   │   └── pydantic_models.py         # Pydantic V2 Schemas, Risk & Clause Redline models
│   ├── services/
│   │   ├── llm_service.py             # Groq 120B reasoning, risk scoring, clause redlines
│   │   ├── rag_service.py             # Text extraction, chunking, TF-IDF vector retrieval
│   │   ├── vision_service.py          # Visual document inspection & OCR
│   │   └── whisper_service.py         # Whisper large-v3-turbo audio transcription
│   ├── static/
│   │   ├── app.js                     # Reactive JS engine, 2-mode toggle, redlines, 1-click copy
│   │   ├── index.html                 # Clean dark-mode dashboard with Risk Assessment meter
│   │   └── style.css                  # Modern dark glassmorphic UI styling
│   ├── tasks/
│   │   ├── celery_app.py              # Celery worker configuration and Redis broker
│   │   └── background_tasks.py        # Asynchronous multi-page ingestion workflows
│   ├── tools/
│   │   ├── definitions.py             # Agentic tool schemas
│   │   └── interceptor.py             # Deterministic tool interception firewall
│   └── main.py                        # FastAPI application entrypoint & lifespan events
├── data/                              # Local SQLite storage directory
├── docker/                            # Dockerfiles for Web and Celery workers
├── tests/                             # 18 automated unit and integration tests
├── uploads/                           # Uploaded PDF, audio, image, and text files
├── .env                               # Active environment variables (Groq API Key)
├── .env.example                       # Reference environment template
├── docker-compose.yml                 # Multi-container orchestration specification
├── requirements.txt                   # Production Python package dependencies
└── README.md                          # Master project documentation
```

---

## 10. Viva & Technical Interview Defense Guide

### Q1: Why use TF-IDF and Cosine Similarity instead of an external vector database like Pinecone or Chroma?
> **Answer**: External vector databases introduce additional network hops, third-party availability dependencies, and subscription costs. For document-level sessions (typically 5 to 500 chunks per document), Scikit-Learn's compiled C implementation of TF-IDF and Cosine Similarity computes in-memory within single-digit milliseconds ($< 5\text{ ms}$). This eliminates network latency while avoiding hallucinations through deterministic mathematical ranking.

### Q2: How does the system prevent LLM hallucinations in both Student and Professional modes?
> **Answer**: We enforce Retrieval-Augmented Generation (RAG). The LLM is never queried in isolation. Instead, the top-5 most relevant document chunks are retrieved via Cosine Similarity and injected into the prompt inside a strict contextual boundary (`--- RETRIEVED CONTEXT ---`). The system prompt instructs the model to ground its response solely in this retrieved context.

### Q3: What is the purpose of the Deterministic Tool Interception Firewall?
> **Answer**: Probabilistic LLMs cannot be trusted to execute raw database queries or mutate records directly. If an LLM suggests executing an action, our backend intercepts the proposed arguments and forces them through compiled Pydantic V2 validation schemas. If parameters are missing, malformed, or out of bounds, the firewall rejects the action before it reaches SQLAlchemy.

### Q4: How does the Professional Risk Assessment engine calculate the Risk Score?
> **Answer**: The system evaluates contractual risk by scanning retrieved chunks for high-exposure terms (indemnification, unlimited liability, unilateral termination, penalty compounding, and IP assignment). The Groq 120B model synthesizes these factors into a calibrated **Risk Score Percentage (0–100%)** and classifies the overall risk level (`Low`, `Moderate`, `High`, `Critical`), accompanied by actionable clause redlines and negotiation strategies.

### Q5: Why choose Groq LPUs over standard Cloud GPUs (NVIDIA H100 / A100)?
> **Answer**: GPUs are architecturally optimized for parallel graphics rendering and large-batch deep learning training. During interactive, batch-size-1 inference, GPUs hit the "memory wall" where token generation is bottlenecked by HBM memory bandwidth (yielding 30–60 tokens/sec). Groq LPUs (Tensor Streaming Processors) utilize on-chip SRAM to execute sequential matrix operations deterministically at **300 to 500 tokens per second**, cutting user-facing response latency from several seconds to instantaneous sub-second streaming.

### Q6: How does the dual-database architecture guarantee zero downtime during database outages?
> **Answer**: The persistence layer implements an auto-healing fallback pattern in `app/core/database.py`. On application startup, it attempts to establish an asynchronous connection pool to PostgreSQL via `asyncpg`. If PostgreSQL is offline or unreachable (`WinError 1225`), the exception is caught, logged, and the engine automatically switches to a local SQLite database running asynchronously via `aiosqlite`. It also runs non-destructive schema migrations on startup, ensuring the API stays 100% operational without manual intervention.

### Q7: Why use Pydantic V2 instead of standard Python dataclasses or Pydantic V1?
> **Answer**: Pydantic V2 replaces Python-based validation loops with `pydantic-core`, an engine written entirely in Rust. This delivers 5x to 20x faster serialization and validation performance, critical when parsing dense multi-page chunk metadata and complex LLM tool payloads. Furthermore, Pydantic V2 provides strict type coercion rules that reject malformed or adversarial inputs before they can propagate into relational database transactions.

---

### License
This project is open-source and available under the [MIT License](LICENSE).
