from contextlib import asynccontextmanager
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text

load_dotenv(dotenv_path=Path(__file__).resolve().parent.parent / ".env", override=True)

from app.config import settings
from app.database import Base, engine, SessionLocal
from app.seed import seed_database, ensure_subject_papers, ensure_roster_and_evaluations, ensure_seeded_credentials
from app.routers import auth, admin, teacher, student, ai


def _ensure_evaluation_columns():
    """Safely add new evaluation columns to existing databases without dropping data."""
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    alters = []

    if "attempts" in tables:
        att_cols = {c["name"] for c in inspector.get_columns("attempts")}
        if "eval_status" not in att_cols:
            alters.append("ALTER TABLE attempts ADD COLUMN eval_status VARCHAR DEFAULT 'PENDING_AI_EVAL'")

    if "question_marks" in tables:
        qm_cols = {c["name"] for c in inspector.get_columns("question_marks")}
        if "ai_suggested_marks" not in qm_cols:
            alters.append("ALTER TABLE question_marks ADD COLUMN ai_suggested_marks FLOAT")
        if "ai_confidence" not in qm_cols:
            alters.append("ALTER TABLE question_marks ADD COLUMN ai_confidence INTEGER")
        if "ai_confidence_label" not in qm_cols:
            alters.append("ALTER TABLE question_marks ADD COLUMN ai_confidence_label VARCHAR")
        if "ai_step_breakdown" not in qm_cols:
            alters.append("ALTER TABLE question_marks ADD COLUMN ai_step_breakdown JSON")
        if "ai_feedback" not in qm_cols:
            alters.append("ALTER TABLE question_marks ADD COLUMN ai_feedback TEXT")
        if "improvement_suggestion" not in qm_cols:
            alters.append("ALTER TABLE question_marks ADD COLUMN improvement_suggestion TEXT")

    if "paper_questions" in tables:
        pq_cols = {c["name"] for c in inspector.get_columns("paper_questions")}
        if "marks_override" not in pq_cols:
            alters.append("ALTER TABLE paper_questions ADD COLUMN marks_override INTEGER")

    if "paper_versions" in tables:
        pv_cols = {c["name"] for c in inspector.get_columns("paper_versions")}
        if "status" not in pv_cols:
            alters.append("ALTER TABLE paper_versions ADD COLUMN status VARCHAR DEFAULT 'PUBLISHED'")

    if "questions" in tables:
        q_cols = {c["name"] for c in inspector.get_columns("questions")}
        if "marks" not in q_cols:
            alters.append("ALTER TABLE questions ADD COLUMN marks INTEGER DEFAULT 1")
        if "source" not in q_cols:
            alters.append("ALTER TABLE questions ADD COLUMN source VARCHAR DEFAULT 'manual'")
        if "is_core_topic" not in q_cols:
            alters.append("ALTER TABLE questions ADD COLUMN is_core_topic BOOLEAN DEFAULT 0")

    if alters:
        for stmt in alters:
            try:
                with engine.begin() as conn:
                    conn.execute(text(stmt))
            except Exception as exc:
                print(f"[Migration skipped] {stmt}: {exc}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    _ensure_evaluation_columns()
    db = SessionLocal()
    try:
        seed_database(db)
        ensure_subject_papers(db)
        ensure_roster_and_evaluations(db)
        ensure_seeded_credentials(db)
    finally:
        db.close()
    yield


app = FastAPI(title="MarkSense API", version="1.0.0", lifespan=lifespan)

origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "*",
]
for o in settings.CORS_ORIGINS.split(","):
    clean_o = o.strip()
    if clean_o and clean_o not in origins:
        origins.append(clean_o)

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api/v1")
app.include_router(admin.router, prefix="/api/v1")
app.include_router(teacher.router, prefix="/api/v1")
app.include_router(student.router, prefix="/api/v1")
app.include_router(ai.router, prefix="/api/v1")


@app.get("/")
def root():
    return {"status": "ok", "service": "MarkSense API", "docs": "/docs"}


@app.get("/api/v1/health")
def health():
    return {"status": "ok", "service": "marksense-backend"}
