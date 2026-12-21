# Core Layer (`app/core`)

## 1. Overview
The Core module encapsulates cross-cutting configuration, database engine initialization, connection pooling, and lifecycle management for the entire application.

---

## 2. Technologies Used & Why

### **1. `pydantic-settings` (BaseSettings)**
- **Why it is used**: Centralizes environment variables, `.env` file parsing, and system configurations with strict runtime validation.
- **Advantages**:
  - **Type Safety**: Automatically converts environment variables into strongly-typed Python attributes (e.g., ints, bools, paths).
  - **Fails Early**: If a required configuration parameter is missing or malformed, the application refuses to start with a clear error rather than crashing silently at runtime.
  - **Secret Masking**: Sensitive variables such as database passwords and API keys are protected from accidental exposure in logs.

### **2. SQLAlchemy 2.0 Async Engine & `asyncpg`**
- **Why it is used**: Provides non-blocking relational database access to PostgreSQL.
- **Advantages**:
  - **Non-blocking Event Loop**: Traditional sync database drivers (like `psycopg2`) block the single Python thread while waiting for disk reads/writes. `asyncpg` natively integrates with Python's `asyncio` event loop.
  - **Connection Pooling**: Reuses pre-authenticated database sockets via `pool_size=10` and `max_overflow=20`, preventing database connection exhaustion during high-concurrency traffic bursts.
  - **`pool_pre_ping=True`**: Tests connections for liveness before dispatching queries, automatically discarding stale or dropped connections.
  - **Transparent SQLite Async Fallback**: If PostgreSQL is unreachable during offline local development or unit testing, the engine seamlessly falls back to `aiosqlite` without breaking application execution.

---

## 3. Key Files
- `config.py`: The single source of truth for all application parameters, timeouts, and API keys.
- `database.py`: Manages the `AsyncEngine`, `async_sessionmaker`, database schema initialization (`init_db`), and the scoped `get_db()` dependency generator.
