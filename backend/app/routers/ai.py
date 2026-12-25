from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, File, Form, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Question, User
from app.security import get_optional_current_user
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
    question_types: Optional[List[str]] = None
    question_type: Optional[str] = None
    type: Optional[str] = None
    marks: Optional[int] = None
    source: str = "ai_syllabus"
    is_core_topic: bool = False
    save_to_bank: bool = False


class SmartPaperGenerateIn(BaseModel):
    subject: str = "Mathematics"
    total_marks: int = 20
    req_1m: Optional[int] = None
    req_2m: Optional[int] = None
    req_4m: Optional[int] = None
    mcq_count: Optional[int] = None
    short_count: Optional[int] = None
    long_count: Optional[int] = None
    long_marks: int = 4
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
@router.post("/syllabus-plan")
@router.post("/syllabus-upload")
async def extract_syllabus(
    file: Optional[UploadFile] = File(default=None),
    syllabus_text: str = Form(default=""),
    board: str = Form(default="CBSE"),
    class_name: str = Form(default="Class 10"),
    subject: str = Form(default="Mathematics"),
    academic_year: str = Form(default="2026-27"),
    language: str = Form(default="English"),
    teacher: User = Depends(get_optional_current_user),
):
    file_bytes = await file.read() if file is not None else None
    filename = (file.filename if file is not None else None) or f"CBSE_Class10_{subject}.txt"
    mime_type = (file.content_type if file is not None else None) or ("text/plain" if not file_bytes else "application/pdf")
    return extract_syllabus_with_gemini(
        file_bytes=file_bytes,
        filename=filename,
        mime_type=mime_type,
        board=board,
        class_name=class_name,
        subject=subject,
        academic_year=academic_year,
        language=language,
        syllabus_text=syllabus_text,
    )


@router.post("/questions/generate")
def generate_questions(
    payload: GenerateQuestionsIn,
    teacher: User = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
):
    resolved_types = payload.question_types
    if not resolved_types:
        single = payload.question_type or payload.type
        resolved_types = [single] if single else ["SHORT"]
    items = generate_questions_with_gemini(
        subject=payload.subject,
        chapter=payload.chapter,
        topic=payload.topic,
        count=payload.count,
        difficulty=payload.difficulty,
        question_types=resolved_types,
        marks=payload.marks,
    )
    norm_source = payload.source if payload.source in {"manual", "ai_syllabus"} else "ai_syllabus"
    for q in items:
        q["source"] = norm_source
        q["is_core_topic"] = bool(payload.is_core_topic)
        q["status"] = "PENDING"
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
                        source=norm_source,
                        is_core_topic=bool(payload.is_core_topic),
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
    teacher: User = Depends(get_optional_current_user),
):
    t = max(4, int(payload.total_marks))
    eff_long_marks = max(1, min(20, int(payload.long_marks or 4)))
    def_long = int((t * 0.4) // eff_long_marks)
    rem = t - def_long * eff_long_marks
    def_short = min(int((t * 0.4) // 2), rem // 2)
    def_mcq = rem - def_short * 2

    req_1m = payload.mcq_count if payload.mcq_count is not None else (payload.req_1m if payload.req_1m is not None else def_mcq)
    req_2m = payload.short_count if payload.short_count is not None else (payload.req_2m if payload.req_2m is not None else def_short)
    req_4m = payload.long_count if payload.long_count is not None else (payload.req_4m if payload.req_4m is not None else def_long)
    computed_total = req_1m * 1 + req_2m * 2 + req_4m * eff_long_marks

    return generate_smart_paper_with_gemini(
        subject=payload.subject,
        total_marks=computed_total if computed_total > 0 else t,
        req_1m=req_1m,
        req_2m=req_2m,
        req_4m=req_4m,
        long_marks=eff_long_marks,
        core_weight_percent=payload.core_weight_percent,
        focus_chapters=payload.focus_chapters,
    )


@router.post("/insights")
def teacher_insights(
    payload: TeacherInsightsIn,
    teacher: User = Depends(get_optional_current_user),
):
    return generate_teacher_insights_with_gemini(
        subject=payload.subject,
        batch_analytics_summary=payload.batch_analytics_summary,
    )
