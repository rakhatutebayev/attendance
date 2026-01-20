"""
FastAPI main application
"""
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import structlog
from sqlalchemy import text

from app.core.config import settings, ensure_storage_paths
from app.core.database import engine, Base
from app.api.v1 import api_router

# Configure structured logging
structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer()
    ]
)
logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""
    # Startup
    logger.info("Starting HR Attendance System", version=settings.APP_VERSION)
    
    # Ensure storage paths exist
    try:
        paths = ensure_storage_paths()
        logger.info("Storage paths initialized", paths=paths)
    except Exception as e:
        logger.error("Failed to initialize storage paths", error=str(e))
        raise
    
    # Create database tables for local SQLite dev runs.
    # In production (PostgreSQL), use Alembic migrations.
    if settings.DEBUG or settings.DATABASE_URL.startswith("sqlite"):
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables created (dev/sqlite)")

        # Lightweight SQLite "migration" for dev:
        # - add employees.position_id if missing (ALTER TABLE supports add column)
        # - migrate employees schema from full_name -> first_name/last_name
        try:
            with engine.connect() as conn:
                # Ensure employees schema: first_name / last_name (and drop full_name)
                cols = conn.execute(text("PRAGMA table_info(employees)")).fetchall()
                col_names = {c[1] for c in cols}  # (cid, name, type, notnull, dflt, pk)

                if "full_name" in col_names and ("first_name" not in col_names or "last_name" not in col_names):
                    logger.info("SQLite dev migration starting", change="employees full_name -> first_name/last_name")
                    conn.execute(text("PRAGMA foreign_keys=OFF"))
                    conn.execute(text("BEGIN"))

                    # Determine optional columns that may or may not exist
                    has_position_id = "position_id" in col_names

                    conn.execute(
                        text(
                            """
                            CREATE TABLE employees__new (
                              id INTEGER NOT NULL PRIMARY KEY,
                              employee_code VARCHAR(50) NOT NULL,
                              first_name VARCHAR(150) NOT NULL,
                              last_name VARCHAR(150) NOT NULL,
                              department VARCHAR(100),
                              status VARCHAR(20) NOT NULL,
                              joining_date DATE,
                              photo_path VARCHAR(500),
                              shift_policy_id INTEGER,
                              position_id INTEGER,
                              lunch_break_hours REAL NOT NULL DEFAULT 1.0,
                              created_at DATETIME,
                              updated_at DATETIME,
                              created_by INTEGER,
                              updated_by INTEGER,
                              UNIQUE(employee_code)
                            )
                            """
                        )
                    )

                    if has_position_id:
                        conn.execute(
                            text(
                                """
                                INSERT INTO employees__new (
                                  id, employee_code, first_name, last_name, department,
                                  status, joining_date, photo_path, shift_policy_id, position_id,
                                  lunch_break_hours,
                                  created_at, updated_at, created_by, updated_by
                                )
                                SELECT
                                  id,
                                  employee_code,
                                  COALESCE(full_name, '') AS first_name,
                                  '' AS last_name,
                                  department,
                                  status,
                                  joining_date,
                                  photo_path,
                                  shift_policy_id,
                                  position_id,
                                  1.0,
                                  created_at,
                                  updated_at,
                                  created_by,
                                  updated_by
                                FROM employees
                                """
                            )
                        )
                    else:
                        conn.execute(
                            text(
                                """
                                INSERT INTO employees__new (
                                  id, employee_code, first_name, last_name, department,
                                  status, joining_date, photo_path, shift_policy_id,
                                  lunch_break_hours,
                                  created_at, updated_at, created_by, updated_by
                                )
                                SELECT
                                  id,
                                  employee_code,
                                  COALESCE(full_name, '') AS first_name,
                                  '' AS last_name,
                                  department,
                                  status,
                                  joining_date,
                                  photo_path,
                                  shift_policy_id,
                                  1.0,
                                  created_at,
                                  updated_at,
                                  created_by,
                                  updated_by
                                FROM employees
                                """
                            )
                        )

                    conn.execute(text("DROP TABLE employees"))
                    conn.execute(text("ALTER TABLE employees__new RENAME TO employees"))
                    conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_employees_employee_code ON employees(employee_code)"))
                    conn.execute(text("COMMIT"))
                    conn.execute(text("PRAGMA foreign_keys=ON"))
                    logger.info("SQLite dev migration applied", change="employees full_name -> first_name/last_name")

                # Refresh columns after possible rebuild
                cols = conn.execute(text("PRAGMA table_info(employees)")).fetchall()
                col_names = {c[1] for c in cols}

                # If job_title/work_location exist from older schema, rebuild table without them
                if "job_title" in col_names or "work_location" in col_names:
                    logger.info("SQLite dev migration starting", change="drop employees job_title/work_location")
                    conn.execute(text("PRAGMA foreign_keys=OFF"))
                    conn.execute(text("BEGIN"))

                    conn.execute(
                        text(
                            """
                            CREATE TABLE employees__new (
                              id INTEGER NOT NULL PRIMARY KEY,
                              employee_code VARCHAR(50) NOT NULL,
                              first_name VARCHAR(150) NOT NULL,
                              last_name VARCHAR(150) NOT NULL,
                              department VARCHAR(100),
                              status VARCHAR(20) NOT NULL,
                              joining_date DATE,
                              photo_path VARCHAR(500),
                              shift_policy_id INTEGER,
                              position_id INTEGER,
                              lunch_break_hours REAL NOT NULL DEFAULT 1.0,
                              created_at DATETIME,
                              updated_at DATETIME,
                              created_by INTEGER,
                              updated_by INTEGER,
                              UNIQUE(employee_code)
                            )
                            """
                        )
                    )

                    conn.execute(
                        text(
                            """
                            INSERT INTO employees__new (
                              id, employee_code, first_name, last_name, department,
                              status, joining_date, photo_path, shift_policy_id, position_id,
                              lunch_break_hours,
                              created_at, updated_at, created_by, updated_by
                            )
                            SELECT
                              id,
                              employee_code,
                              COALESCE(first_name, '') AS first_name,
                              COALESCE(last_name, '') AS last_name,
                              department,
                              status,
                              joining_date,
                              photo_path,
                              shift_policy_id,
                              position_id,
                              COALESCE(lunch_break_hours, 1.0),
                              created_at,
                              updated_at,
                              created_by,
                              updated_by
                            FROM employees
                            """
                        )
                    )

                    conn.execute(text("DROP TABLE employees"))
                    conn.execute(text("ALTER TABLE employees__new RENAME TO employees"))
                    conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_employees_employee_code ON employees(employee_code)"))
                    conn.execute(text("COMMIT"))
                    conn.execute(text("PRAGMA foreign_keys=ON"))
                    logger.info("SQLite dev migration applied", change="drop employees job_title/work_location")

                    # Refresh columns after rebuild
                    cols = conn.execute(text("PRAGMA table_info(employees)")).fetchall()
                    col_names = {c[1] for c in cols}

                # Add position_id if missing (may be needed for older DBs)
                if "position_id" not in col_names:
                    conn.execute(text("ALTER TABLE employees ADD COLUMN position_id INTEGER"))
                    logger.info("SQLite dev migration applied", change="add employees.position_id")

                # Add lunch_break_hours if missing
                cols = conn.execute(text("PRAGMA table_info(employees)")).fetchall()
                col_names = {c[1] for c in cols}
                if "lunch_break_hours" not in col_names:
                    conn.execute(text("ALTER TABLE employees ADD COLUMN lunch_break_hours REAL NOT NULL DEFAULT 1.0"))
                    logger.info("SQLite dev migration applied", change="add employees.lunch_break_hours")

                # Documents schema migration (datetime -> date-only).
                # This is a breaking change; in dev we drop documents and attachments.
                try:
                    cols = conn.execute(text("PRAGMA table_info(documents)")).fetchall()
                    if cols:
                        doc_cols = {c[1] for c in cols}
                        if "start_datetime" in doc_cols or "end_datetime" in doc_cols or "unit" in doc_cols or "duration_hours" in doc_cols:
                            logger.info("SQLite dev migration starting", change="recreate documents (date-only)")
                            conn.execute(text("PRAGMA foreign_keys=OFF"))
                            conn.execute(text("BEGIN"))
                            conn.execute(text("DROP TABLE IF EXISTS document_attachments"))
                            conn.execute(text("DROP TABLE IF EXISTS documents"))
                            conn.execute(text("COMMIT"))
                            conn.execute(text("PRAGMA foreign_keys=ON"))
                            Base.metadata.create_all(bind=engine)
                            logger.info("SQLite dev migration applied", change="recreate documents (date-only)")
                except Exception as e:
                    logger.warning("SQLite documents migration skipped/failed", error=str(e))
        except Exception as e:
            logger.warning("SQLite dev migration skipped/failed", error=str(e))
    
    yield
    
    # Shutdown
    logger.info("Shutting down HR Attendance System")


# Create FastAPI app
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="HR Attendance & Timesheet System for UAE",
    lifespan=lifespan,
    docs_url="/api/docs" if settings.DEBUG else None,
    redoc_url="/api/redoc" if settings.DEBUG else None,
)

# CORS middleware
is_dev = settings.DEBUG or settings.DATABASE_URL.startswith("sqlite")
dev_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5174",
    "http://localhost:5175",
    "http://127.0.0.1:5175",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=dev_origins if is_dev else ["http://localhost:3000"],
    # We use Authorization header (JWT), not cookies.
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API router
app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "running"
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler"""
    logger.error("Unhandled exception", error=str(exc), path=request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"}
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,
        log_level="info"
    )
