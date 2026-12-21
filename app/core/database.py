import logging
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
    AsyncSession,
    AsyncEngine
)
from sqlalchemy import text
from app.core.config import settings
from app.models.entities import Base

logger = logging.getLogger(__name__)

engine: AsyncEngine
async_session_factory: async_sessionmaker[AsyncSession]


def create_engine_instance() -> AsyncEngine:
    """
    Creates the SQLAlchemy AsyncEngine.
    If PostgreSQL connection fails or SQLite fallback is forced, switches cleanly.
    """
    url = settings.get_effective_database_url()

    # SQLite does not support pool_size and max_overflow arguments
    if "sqlite" in url:
        return create_async_engine(
            url,
            echo=False,
            future=True,
            connect_args={"check_same_thread": False}
        )

    # PostgreSQL + asyncpg configuration with robust connection pooling
    return create_async_engine(
        url,
        echo=False,
        future=True,
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
        pool_pre_ping=settings.DB_POOL_PRE_PING,
    )


engine = create_engine_instance()
async_session_factory = async_sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
    class_=AsyncSession
)


async def init_db() -> None:
    """
    Initializes database schema by executing create_all on metadata.
    Attempts connection to primary DB (e.g. Postgres); if unreachable,
    falls back safely to SQLite async so the application never crashes.
    """
    global engine, async_session_factory
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            def migrate_sqlite(sync_conn):
                try:
                    res = sync_conn.execute(text("PRAGMA table_info(user_history);")).fetchall()
                    cols = [r[1] for r in res]
                    if cols and "user_mode" not in cols:
                        sync_conn.execute(text("ALTER TABLE user_history ADD COLUMN user_mode VARCHAR(32) DEFAULT 'student';"))
                    if cols and "retrieved_sources" not in cols:
                        sync_conn.execute(text("ALTER TABLE user_history ADD COLUMN retrieved_sources TEXT;"))
                except Exception as e:
                    logger.debug(f"SQLite migration notice: {e}")
            if "sqlite" in str(engine.url):
                await conn.run_sync(migrate_sqlite)
        logger.info(f"Database initialized successfully with URL: {engine.url.render_as_string(hide_password=True)}")
    except Exception as exc:
        if settings.USE_SQLITE_FALLBACK and "sqlite" not in str(engine.url):
            logger.warning(
                f"Primary database ({engine.url.render_as_string(hide_password=True)}) unreachable: {exc}. "
                f"Falling back to local SQLite async: {settings.SQLITE_DATABASE_URL}"
            )
            engine = create_async_engine(
                settings.SQLITE_DATABASE_URL,
                echo=False,
                future=True,
                connect_args={"check_same_thread": False}
            )
            async_session_factory = async_sessionmaker(
                bind=engine,
                autocommit=False,
                autoflush=False,
                expire_on_commit=False,
                class_=AsyncSession
            )
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
                def migrate_sqlite_fallback(sync_conn):
                    try:
                        res = sync_conn.execute(text("PRAGMA table_info(user_history);")).fetchall()
                        cols = [r[1] for r in res]
                        if cols and "user_mode" not in cols:
                            sync_conn.execute(text("ALTER TABLE user_history ADD COLUMN user_mode VARCHAR(32) DEFAULT 'student';"))
                        if cols and "retrieved_sources" not in cols:
                            sync_conn.execute(text("ALTER TABLE user_history ADD COLUMN retrieved_sources TEXT;"))
                    except Exception as e:
                        logger.debug(f"SQLite migration notice: {e}")
                await conn.run_sync(migrate_sqlite_fallback)
            logger.info("SQLite fallback database initialized successfully.")
        else:
            logger.error(f"Failed to initialize database: {exc}")
            raise


_db_initialized = False


async def ensure_db_initialized() -> None:
    """Ensures database tables and active engine are initialized."""
    global _db_initialized
    if not _db_initialized:
        await init_db()
        _db_initialized = True


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency yielding a thread-safe, scoped async database session.
    Automatically commits on success or rolls back on exception, preventing connection leaks.
    """
    await ensure_db_initialized()
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
