from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, File, Form, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Question, User
from app.security import require_teacher
from app.services.gemini_service import (
    extract_syllabus_with_gemini,
    generate_questions_with_gemini,
    generate_smart_paper_with_gemini,
    generate_teacher_insights_with_gemini,
    get_gemini_model,
    is_gemini_configured,
)

router = APIRouter(prefix="/ai", tags=["AI"])


class GenerateQuestionsIn(BaseModel):
    subject: str = "Mathematics"
    chapter: str = "4. Quadratic Equations"
    topic: str = "Factorisation (Splitting Middle Term)"
    count: int = 3
    difficulty: str = "Medium"
    question_types: List[str] = ["SHORT"]
    save_to_bank: bool = False


class SmartPaperGenerateIn(BaseModel):
    subject: str = "Mathematics"
    total_marks: int = 20
    req_1m: int = 4
    req_2m: int = 4
    req_4m: int = 2
    core_weight_percent: int = 40
    focus_chapters: Optional[List[str]] = None


class TeacherInsightsIn(BaseModel):
    subject: str = "All"
    batch_analytics_summary: Dict[str, Any] = {}


@router.get("/status")
def ai_status():
    return {
        "connected": is_gemini_configured(),
        "provider": "Google Gemini",
        "model": get_gemini_model(),
    }


@router.post("/syllabus/extract")
async def extract_syllabus(
    file: Optional[UploadFile] = File(default=None),
    board: str = Form(default="CBSE"),
    class_name: str = Form(default="Class 10"),
    subject: str = Form(default="Mathematics"),
    academic_year: str = Form(default="2026-27"),
    teacher: User = Depends(require_teacher),
):
    file_bytes = await file.read() if file else None
    filename = file.filename if file and file.filename else f"CBSE_Class10_{subject}.pdf"
    mime_type = file.content_type if file and file.content_type else "application/pdf"
    return extract_syllabus_with_gemini(
        file_bytes=file_bytes,
        filename=filename,
        mime_type=mime_type,
        board=board,
        class_name=class_name,
        subject=subject,
        academic_year=academic_year,
    )


@router.post("/questions/generate")
def generate_questions(
    payload: GenerateQuestionsIn,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    items = generate_questions_with_gemini(
        subject=payload.subject,
        chapter=payload.chapter,
        topic=payload.topic,
        count=payload.count,
        difficulty=payload.difficulty,
        question_types=payload.question_types,
    )
    if payload.save_to_bank:
        for q in items:
            if not db.query(Question).filter(Question.id == q["id"]).first():
                db.add(
                    Question(
                        id=q["id"],
                        subject=q["subject"],
                        chapter=q["chapter"],
                        topic=q["topic"],
                        type=q["type"],
                        marks=q["marks"],
                        difficulty=q["difficulty"],
                        status="PENDING",
                        prompt=q["prompt"],
                        options=q["options"],
                        answer_key=q["answer_key"],
                        marking_scheme=q["marking_scheme"],
                        author_id=teacher.id,
                    )
                )
        db.commit()
    return {"questions": items, "saved_to_bank": payload.save_to_bank}


@router.post("/papers/smart-generate")
def smart_generate_paper(
    payload: SmartPaperGenerateIn,
    teacher: User = Depends(require_teacher),
):
    return generate_smart_paper_with_gemini(
        subject=payload.subject,
        total_marks=payload.total_marks,
        req_1m=payload.req_1m,
        req_2m=payload.req_2m,
        req_4m=payload.req_4m,
        core_weight_percent=payload.core_weight_percent,
        focus_chapters=payload.focus_chapters,
    )


@router.post("/insights")
def teacher_insights(
    payload: TeacherInsightsIn,
    teacher: User = Depends(require_teacher),
):
    return generate_teacher_insights_with_gemini(
        subject=payload.subject,
        batch_analytics_summary=payload.batch_analytics_summary,
    )
