import time
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.analytics import ensure_mcq_options
from app.models import PaperQuestion, PaperVersion, Question, User
from app.security import get_optional_current_user, require_teacher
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


class SmartPaperPublishQuestionIn(BaseModel):
    id: Optional[str] = None
    subject: Optional[str] = None
    chapter: Optional[str] = None
    topic: Optional[str] = None
    type: str = "SHORT"
    marks: int = 2
    difficulty: str = "Medium"
    prompt: str
    options: Optional[List[str]] = None
    answer_key: Optional[str] = None
    answerKey: Optional[str] = None
    marking_scheme: Optional[List[Any]] = None
    markingScheme: Optional[List[Any]] = None


class SmartPaperPublishIn(BaseModel):
    title: str
    subject: str = "Mathematics"
    batch: str = "Batch B"
    duration_minutes: int = 30
    total_marks: Optional[int] = None
    status: str = "PUBLISHED"
    question_ids: Optional[List[str]] = None
    questions: List[SmartPaperPublishQuestionIn] = []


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
        q["options"] = ensure_mcq_options(q.get("type"), q.get("options"), q.get("answer_key"))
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


def _normalize_target_batches(raw_batch: str) -> List[str]:
    low = str(raw_batch or "Both").strip().lower()
    if low in {"all", "both", "both batches", "all batches"}:
        return ["Batch A", "Batch B"]
    short = low.replace("batch ", "").strip()
    if short == "a":
        return ["Batch A"]
    if short == "b":
        return ["Batch B"]
    return [raw_batch.strip() or "Batch A"]


@router.post("/smart-paper/publish")
def publish_smart_paper(
    payload: SmartPaperPublishIn,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    if not payload.questions and not payload.question_ids:
        raise HTTPException(status_code=400, detail="Smart paper has no questions to publish.")

    ts = int(time.time() * 1000)
    persisted_qs: List[tuple[Question, int]] = []

    if payload.questions:
        for idx, item in enumerate(payload.questions, start=1):
            q_marks = max(1, min(20, int(item.marks or 1)))
            q_type = str(item.type or "SHORT").strip().upper()
            if q_type not in {"MCQ", "SHORT", "LONG"}:
                q_type = "LONG" if q_marks >= 4 else ("MCQ" if q_marks == 1 else "SHORT")
            raw_id = str(item.id or "").strip()
            existing = db.query(Question).filter(Question.id == raw_id).first() if raw_id else None
            if existing:
                persisted_qs.append((existing, q_marks))
                continue

            new_id = raw_id if (raw_id and not raw_id.startswith("SP-")) else f"SPQ_{ts}_{idx}"
            if db.query(Question).filter(Question.id == new_id).first():
                new_id = f"SPQ_{ts}_{idx}_{q_marks}"

            ans_key = (item.answer_key or item.answerKey or "Refer to marking scheme.").strip()
            raw_scheme = item.marking_scheme or item.markingScheme or []
            norm_scheme = []
            for s in raw_scheme:
                if isinstance(s, dict):
                    norm_scheme.append(
                        {"step": str(s.get("step") or s.get("criterion") or "Step"), "marks": float(s.get("marks") or 0)}
                    )
                elif s:
                    norm_scheme.append({"step": str(s), "marks": 0.0})
            if not norm_scheme:
                norm_scheme = [{"step": "Complete accurate CBSE answer", "marks": float(q_marks)}]

            q_opts = ensure_mcq_options(q_type, item.options, ans_key)
            q_row = Question(
                id=new_id,
                subject=item.subject or payload.subject or "Mathematics",
                chapter=item.chapter or item.topic or "General",
                topic=item.topic or item.chapter or "General",
                type=q_type,
                marks=q_marks,
                difficulty=item.difficulty or "Medium",
                status="APPROVED",
                source="ai_syllabus",
                is_core_topic=False,
                prompt=str(item.prompt or "").strip(),
                options=q_opts,
                answer_key=ans_key,
                marking_scheme=norm_scheme,
                author_id=teacher.id,
            )
            db.add(q_row)
            persisted_qs.append((q_row, q_marks))
    else:
        qids = list(dict.fromkeys(str(q).strip() for q in (payload.question_ids or []) if str(q).strip()))
        rows = db.query(Question).filter(Question.id.in_(qids)).all()
        found = {str(r.id): r for r in rows}
        missing = [qid for qid in qids if qid not in found]
        if missing:
            raise HTTPException(status_code=400, detail=f"Question IDs not found in database: {missing}")
        persisted_qs = [(found[qid], int(found[qid].marks or 1)) for qid in qids]

    total_marks = int(payload.total_marks or sum(m for _, m in persisted_qs))
    eff_duration = max(15, int(payload.duration_minutes or round(total_marks * 1.5)))
    batches = _normalize_target_batches(payload.batch)

    created_ids: List[str] = []
    for idx_b, b_name in enumerate(batches):
        pid = f"PV_{ts}_{idx_b}"
        pv = PaperVersion(
            id=pid,
            title=payload.title.strip() or f"CBSE Class 10 {payload.subject} — Smart Assessment",
            subject=payload.subject or "Mathematics",
            batch=b_name,
            duration_minutes=eff_duration,
            total_marks=total_marks,
            status="PUBLISHED",
            is_active=True,
            is_completed_batch_test=False,
            published_by=teacher.id,
        )
        db.add(pv)
        for order_idx, (q_row, q_marks) in enumerate(persisted_qs, start=1):
            db.add(
                PaperQuestion(
                    paper_id=pid,
                    question_id=q_row.id,
                    order_index=order_idx,
                    marks_override=q_marks,
                )
            )
        created_ids.append(pid)

    db.commit()
    serialized_questions = [
        {
            "id": str(q_row.id),
            "subject": q_row.subject,
            "chapter": q_row.chapter,
            "topic": q_row.topic,
            "type": q_row.type,
            "marks": q_marks,
            "difficulty": q_row.difficulty,
            "prompt": q_row.prompt,
            "options": ensure_mcq_options(q_row.type, q_row.options, q_row.answer_key) or [],
        }
        for q_row, q_marks in persisted_qs
    ]

    return {
        "ok": True,
        "status": "PUBLISHED",
        "paper_id": created_ids[0],
        "paper_ids": created_ids,
        "title": payload.title.strip(),
        "subject": payload.subject,
        "batch": batches[0] if len(batches) == 1 else "Both Batches",
        "batches": batches,
        "total_marks": total_marks,
        "duration_minutes": eff_duration,
        "duration_seconds": eff_duration * 60,
        "questions": serialized_questions,
    }


@router.post("/insights")
def teacher_insights(
    payload: TeacherInsightsIn,
    teacher: User = Depends(get_optional_current_user),
):
    return generate_teacher_insights_with_gemini(
        subject=payload.subject,
        batch_analytics_summary=payload.batch_analytics_summary,
    )
