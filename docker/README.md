# Docker & Containerization Architecture (`docker/`)

## 1. Overview
This module documents the containerization strategy and multi-service orchestration for the **Real-Time Multimodal AI Assistant**.

---

## 2. Technologies Used & Why

### **1. Docker & OS-Level Virtualization**
- **Why it is used**: Packages the entire application, system libraries (e.g. `ffmpeg`, `libpq`), and Python dependencies into isolated, reproducible container images.
- **How it works internally**:
  - Unlike traditional Virtual Machines (VMs) that emulate hardware and run heavy guest operating systems, Docker uses **OS-level virtualization**.
  - It shares the host kernel while utilizing Linux **namespaces** (to isolate process IDs, network interfaces, and file mounts) and **cgroups** (control groups, to enforce strict memory and CPU quotas).
- **Advantages**:
  - **Eliminates "Works on my machine" bugs**: Guarantees identical execution across developer laptops (macOS, Windows, Linux) and cloud deployment targets (AWS EC2, Render, Railway).
  - **Instant Startup**: Containers boot in milliseconds compared to minutes for VMs.

### **2. Docker Compose**
- **Why it is used**: Defines and coordinates the 4 distributed services comprising the architecture in a declarative `docker-compose.yml` file.
- **Advantages**:
  - **Single Command Startup**: Boot the entire microservice ecosystem with `docker-compose up --build`.
  - **Isolated Bridge Network**: Services communicate securely over an internal DNS bridge (`db`, `redis`, `web`, `celery_worker`) without exposing unnecessary database ports to the public internet.
  - **Persistent Volumes**: Database state (`postgres_data`), cache data (`redis_data`), and uploaded assets (`uploads_data`) persist across container restarts.

---

## 3. Services Architecture in `docker-compose.yml`
| Service | Image / Base | Internal Port | Description |
|---|---|---|---|
| `web` | `python:3.11-slim` | `8000` | FastAPI ASGI web server running on Uvicorn |
| `db` | `postgres:16-alpine` | `5432` | Relational database with ACID guarantees |
| `redis` | `redis:7-alpine` | `6379` | In-memory message broker & task queue backend |
| `celery_worker`| `python:3.11-slim` | N/A | Distributed background worker executing audio/vision jobs |
