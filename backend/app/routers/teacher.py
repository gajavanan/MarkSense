import time
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel
from typing import List, Optional
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import (
    User,
    Question,
    PaperVersion,
    PaperQuestion,
    Attempt,
    SavedAnswer,
    QuestionMark,
    TopicNote,
)
from app.schemas import (
    QuestionCreate,
    QuestionUpdate,
    ApproveAllQuestionsRequest,
    QuestionTeacherOut,
    PaperValidateRequest,
    PaperPublishRequest,
    BlueprintValidationOut,
    GradeQuestionRequest,
    TopicNoteCreate,
    StudentSubmissionEvalOut,
    QuestionEvaluationOut,
    AiEvaluateRequestIn,
    MarkUpdateRequestIn,
)
from app.security import require_teacher, get_optional_current_user
from app.ai_evaluator import build_improvement_suggestion, round_half
from app.services.gemini_service import evaluate_submission_with_gemini
from app.analytics import (
    validate_blueprint,
    compute_topic_estimate,
    generate_practice_recommendations,
    collect_unified_students,
    ensure_mcq_options,
    parse_options_list,
)

router = APIRouter(prefix="/teacher", tags=["Teacher"])


@router.get("/students")
def list_teacher_students(
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    return collect_unified_students(db)


def _serialize_question(q: Question) -> QuestionTeacherOut:
    raw_marks = getattr(q, "marks", None)
    try:
        safe_marks = max(1, min(20, int(raw_marks))) if raw_marks is not None else 1
    except (TypeError, ValueError):
        safe_marks = 1
    raw_source = str(getattr(q, "source", None) or "manual").strip().lower()
    safe_source = raw_source if raw_source in {"manual", "ai_syllabus"} else "manual"
    raw_status = str(getattr(q, "status", None) or "PENDING").strip().upper()
    safe_status = raw_status if raw_status in {"APPROVED", "PENDING"} else "PENDING"
    q_type = str(getattr(q, "type", None) or "SHORT").upper()
    q_ans = str(getattr(q, "answer_key", None) or "")
    safe_opts = ensure_mcq_options(q_type, getattr(q, "options", None), q_ans)
    raw_scheme = getattr(q, "marking_scheme", None)
    safe_scheme = raw_scheme if isinstance(raw_scheme, list) else []

    return QuestionTeacherOut(
        id=str(q.id),
        subject=str(getattr(q, "subject", None) or "Mathematics"),
        chapter=str(getattr(q, "chapter", None) or getattr(q, "topic", None) or "General"),
        topic=str(getattr(q, "topic", None) or "General"),
        type=q_type,
        marks=safe_marks,
        difficulty=str(getattr(q, "difficulty", None) or "Medium"),
        status=safe_status,
        source=safe_source,
        is_core_topic=bool(getattr(q, "is_core_topic", False)),
        prompt=str(getattr(q, "prompt", None) or ""),
        options=safe_opts,
        answer_key=q_ans,
        marking_scheme=safe_scheme,
    )


@router.get("/questions", response_model=list[QuestionTeacherOut])
def list_questions(teacher: User = Depends(require_teacher), db: Session = Depends(get_db)):
    qs = db.query(Question).order_by(Question.id).all()
    return [_serialize_question(q) for q in qs]


@router.post("/questions", response_model=QuestionTeacherOut)
def create_question(
    payload: QuestionCreate,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    qid = f"Q_{int(time.time() * 1000)}"
    norm_status = str(payload.status or "PENDING").upper()
    if norm_status not in {"PENDING", "APPROVED"}:
        norm_status = "PENDING"
    norm_source = str(payload.source or "manual").lower()
    if norm_source not in {"manual", "ai_syllabus"}:
        norm_source = "manual"
    norm_type = str(payload.type or "SHORT").upper()
    safe_opts = ensure_mcq_options(norm_type, payload.options, payload.answer_key)
    q = Question(
        id=qid,
        subject=payload.subject,
        chapter=payload.chapter,
        topic=payload.topic,
        type=norm_type,
        marks=payload.marks,
        difficulty=payload.difficulty,
        status=norm_status,
        source=norm_source,
        is_core_topic=bool(payload.is_core_topic),
        prompt=payload.prompt,
        options=safe_opts,
        answer_key=payload.answer_key,
        marking_scheme=payload.marking_scheme,
        author_id=teacher.id,
    )
    db.add(q)
    db.commit()
    db.refresh(q)
    return _serialize_question(q)


def _scale_marking_scheme(raw_scheme, new_marks: int) -> list[dict]:
    """Scale a question's marking scheme steps in 0.5-mark increments to sum to new_marks."""
    target = float(max(1, min(20, int(new_marks))))
    items = [s for s in (raw_scheme or []) if isinstance(s, dict) or isinstance(s, str)]
    if not items:
        if target == 1.0:
            return [{"step": "Correct answer / concept stated", "marks": 1.0}]
        if target <= 2.0:
            return [
                {"step": "Formula / concept setup", "marks": round_half(target / 2.0)},
                {"step": "Accurate calculation & final answer", "marks": round_half(target - round_half(target / 2.0))},
            ]
        first = round_half(max(0.5, round_half(target * 0.25)))
        last = round_half(max(0.5, round_half(target * 0.25)))
        mid = round_half(max(0.5, target - first - last))
        return [
            {"step": "Formula / theorem / concept statement", "marks": first},
            {"step": "Detailed derivation / step-by-step working", "marks": mid},
            {"step": "Final boxed answer with proper units", "marks": round_half(target - first - mid)},
        ]

    parsed = []
    for s in items:
        if isinstance(s, dict):
            label = str(s.get("step") or s.get("criterion") or "Evaluation step")
            m = float(s.get("marks") or 0)
        else:
            label = str(s)
            m = 0.0
        parsed.append({"step": label, "marks": max(0.0, m)})

    orig_sum = sum(p["marks"] for p in parsed)
    if orig_sum <= 0:
        per = round_half(target / len(parsed))
        scaled = [{"step": p["step"], "marks": per} for p in parsed]
    else:
        scaled = [
            {"step": p["step"], "marks": round_half((p["marks"] / orig_sum) * target)}
            for p in parsed
        ]

    # Rebalance rounding residual onto the step with the largest marks (or last step)
    residual = round_half(target - sum(p["marks"] for p in scaled))
    if residual != 0 and scaled:
        idx = max(range(len(scaled)), key=lambda i: scaled[i]["marks"])
        candidate = round_half(scaled[idx]["marks"] + residual)
        if candidate >= 0:
            scaled[idx]["marks"] = candidate
        else:
            scaled[-1]["marks"] = max(0.0, round_half(scaled[-1]["marks"] + residual))
    return scaled


@router.patch("/questions/{question_id}", response_model=QuestionTeacherOut)
def update_question(
    question_id: str,
    payload: QuestionUpdate,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    q = db.query(Question).filter(Question.id == question_id).first()
    if not q:
        raise HTTPException(status_code=404, detail="Question not found")

    marks_changed = payload.marks is not None and int(payload.marks) != int(q.marks)
    if payload.marks is not None:
        q.marks = int(payload.marks)
    if payload.marking_scheme is not None:
        q.marking_scheme = payload.marking_scheme
    elif marks_changed:
        q.marking_scheme = _scale_marking_scheme(q.marking_scheme, q.marks)

    if payload.prompt is not None:
        q.prompt = payload.prompt
    if payload.answer_key is not None:
        q.answer_key = payload.answer_key
    if payload.difficulty is not None:
        q.difficulty = payload.difficulty
    if payload.type is not None:
        q.type = str(payload.type).upper()
    if payload.options is not None:
        q.options = ensure_mcq_options(q.type, payload.options, q.answer_key)
    elif str(q.type or "").upper() == "MCQ":
        q.options = ensure_mcq_options("MCQ", q.options, q.answer_key)
    if payload.status is not None:
        q.status = str(payload.status).upper()
    if payload.source is not None:
        q.source = payload.source
    if payload.is_core_topic is not None:
        q.is_core_topic = bool(payload.is_core_topic)

    db.commit()
    db.refresh(q)
    return _serialize_question(q)


@router.post("/questions/approve-all")
def approve_all_questions(
    payload: Optional[ApproveAllQuestionsRequest] = None,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    query = db.query(Question).filter(Question.status == "PENDING")
    if payload:
        if payload.question_ids:
            query = query.filter(Question.id.in_(payload.question_ids))
        if payload.source and payload.source != "All":
            query = query.filter(Question.source == payload.source)
    rows = query.all()
    approved_ids = []
    for q in rows:
        q.status = "APPROVED"
        approved_ids.append(q.id)
    db.commit()
    return {"ok": True, "approved_count": len(approved_ids), "approved_ids": approved_ids}


@router.patch("/questions/{question_id}/approve")
def approve_question(
    question_id: str,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    q = db.query(Question).filter(Question.id == question_id).first()
    if not q:
        raise HTTPException(status_code=404, detail="Question not found")
    q.status = "APPROVED"
    db.commit()
    return {"ok": True, "id": q.id, "status": q.status, "source": getattr(q, "source", None) or "manual"}


@router.delete("/questions/{question_id}")
def delete_question(
    question_id: str,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    q = db.query(Question).filter(Question.id == question_id).first()
    if not q:
        raise HTTPException(status_code=404, detail="Question not found")
    in_paper = db.query(PaperQuestion).filter(PaperQuestion.question_id == question_id).first()
    in_marks = db.query(QuestionMark).filter(QuestionMark.question_id == question_id).first()
    in_ans = db.query(SavedAnswer).filter(SavedAnswer.question_id == question_id).first()
    if in_paper or in_marks or in_ans:
        raise HTTPException(
            status_code=409,
            detail="Cannot delete a question already referenced in a published paper or student attempt.",
        )
    db.delete(q)
    db.commit()
    return {"ok": True, "id": question_id}


@router.get("/papers")
def list_teacher_papers(
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    papers = (
        db.query(PaperVersion)
        .filter(PaperVersion.is_active == True)
        .order_by(PaperVersion.created_at.desc())
        .all()
    )
    all_students = db.query(User).filter(User.role == "student", User.active == True).all()

    out = []
    for p in papers:
        p_batch = p.batch or "Both Batches"
        target_students = (
            all_students
            if p_batch in {"Both", "Both Batches", "All"}
            else [s for s in all_students if s.batch == p_batch]
        )
        submitted_atts = (
            db.query(Attempt)
            .filter(
                Attempt.paper_id == p.id,
                Attempt.status.in_(["SUBMITTED", "GRADED"]),
            )
            .all()
        )
        submitted_ids = {a.student_id for a in submitted_atts}
        pending = [
            {
                "id": s.id,
                "login_id": s.login_id or s.id,
                "name": s.name or s.id,
                "batch": s.batch or "Batch A",
            }
            for s in target_students
            if s.id not in submitted_ids
        ]
        attended_count = len([s for s in target_students if s.id in submitted_ids])
        out.append(
            {
                "id": str(p.id),
                "title": p.title or str(p.id),
                "subject": p.subject or "Mathematics",
                "batch": p_batch,
                "duration_minutes": int(p.duration_minutes or 30),
                "total_marks": int(p.total_marks or 20),
                "created_at": p.created_at,
                "attended_count": attended_count,
                "pending_count": len(pending),
                "pending_students": pending,
            }
        )
    return out


@router.post("/papers/validate", response_model=BlueprintValidationOut)
def validate_paper(
    payload: PaperValidateRequest,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    if not payload.question_ids:
        return validate_blueprint([], payload.rules, payload.question_marks_overrides)
    unique_ids = list(dict.fromkeys(str(qid).strip() for qid in payload.question_ids if str(qid or "").strip()))
    qs = db.query(Question).filter(Question.id.in_(unique_ids)).all()
    found_ids = {str(q.id) for q in qs}
    missing_ids = [qid for qid in unique_ids if qid not in found_ids]
    if missing_ids:
        raise HTTPException(
            status_code=400,
            detail=f"Question IDs not found in database: {missing_ids}",
        )
    return validate_blueprint(qs, payload.rules, payload.question_marks_overrides)


@router.post("/papers/publish")
def publish_paper(
    payload: PaperPublishRequest,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    if not payload.question_ids:
        raise HTTPException(status_code=400, detail="Select at least one approved question before publishing.")
    unique_ids = list(dict.fromkeys(str(qid).strip() for qid in payload.question_ids if str(qid or "").strip()))
    qs = db.query(Question).filter(Question.id.in_(unique_ids)).all()
    found_ids = {str(q.id) for q in qs}
    missing_ids = [qid for qid in unique_ids if qid not in found_ids]
    if missing_ids:
        raise HTTPException(
            status_code=400,
            detail=f"Question IDs not found in database: {missing_ids}",
        )
    raw_overrides = payload.question_marks_overrides or {}
    overrides: dict[str, int] = {}
    for k, v in raw_overrides.items():
        if v is None:
            continue
        try:
            iv = int(v)
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail=f"Override marks for {k} must be an integer")
        if iv < 1 or iv > 20:
            raise HTTPException(status_code=400, detail=f"Override marks for {k} must be between 1 and 20")
        overrides[k] = iv

    rules = payload.rules
    if rules is None:
        c1 = sum(1 for q in qs if str(getattr(q, "type", "") or "").upper() == "MCQ")
        c2 = sum(1 for q in qs if str(getattr(q, "type", "") or "").upper() == "SHORT")
        c4 = sum(1 for q in qs if str(getattr(q, "type", "") or "").upper() == "LONG")
        dyn_total = sum(int(overrides.get(q.id, getattr(q, "marks", None) or 1)) for q in qs)
        scaled_dur = payload.duration_minutes or max(15, round(dyn_total * 1.5))
        rules = {
            "title": payload.title or "Weekly Board Practice Test",
            "subject": payload.subject or "Mathematics",
            "target_total_marks": dyn_total,
            "req_1m_mcq": c1,
            "req_2m_short": c2,
            "req_4m_long": c4,
            "core_weight_min": 35,
            "core_weight_max": 45,
            "duration_minutes": scaled_dur,
            "target_batch": payload.batch or "Both",
        }
    check = validate_blueprint(qs, rules, overrides)
    if not check["valid"]:
        raise HTTPException(status_code=400, detail={"errors": check["errors"]})

    is_dict = isinstance(rules, dict)
    title = (rules["title"] if is_dict else rules.title) or payload.title or "Weekly Board Practice Test"
    duration_minutes = int(
        (rules["duration_minutes"] if is_dict else rules.duration_minutes)
        or max(15, round(check["total_marks"] * 1.5))
    )
    target_batch = (rules["target_batch"] if is_dict else rules.target_batch) or "Both"
    batches = ["Batch A", "Batch B"] if target_batch in {"Both", "Both Batches", "All"} else [target_batch]

    created_ids = []
    for idx_b, b_name in enumerate(batches):
        pid = f"PV_{int(time.time() * 1000)}_{idx_b}"
        pv = PaperVersion(
            id=pid,
            title=title,
            subject=payload.subject or "Mathematics",
            batch=b_name,
            duration_minutes=duration_minutes,
            total_marks=int(check["total_marks"]),
            is_active=True,
            is_completed_batch_test=False,
            published_by=teacher.id,
        )
        db.add(pv)
        for idx, qid in enumerate(unique_ids, start=1):
            db.add(
                PaperQuestion(
                    paper_id=pid,
                    question_id=qid,
                    order_index=idx,
                    marks_override=overrides.get(qid),
                )
            )
        created_ids.append(pid)

    db.commit()
    return {
        "ok": True,
        "paper_id": created_ids[0],
        "paper_ids": created_ids,
        "total_marks": check["total_marks"],
        "duration_seconds": duration_minutes * 60,
    }


@router.get("/submissions")
def list_submissions(teacher: User = Depends(require_teacher), db: Session = Depends(get_db)):
    attempts = db.query(Attempt).order_by(Attempt.started_at.desc()).limit(30).all()
    out = []
    for a in attempts:
        stu = db.query(User).filter(User.id == a.student_id).first()
        marks = db.query(QuestionMark).filter(QuestionMark.attempt_id == a.id).all()
        out.append(
            {
                "id": a.id,
                "paper_id": a.paper_id,
                "student_id": a.student_id,
                "student_name": stu.name if stu else a.student_id,
                "status": a.status,
                "released": a.released,
                "marks": [
                    {
                        "question_id": m.question_id,
                        "max_marks": m.max_marks,
                        "awarded_marks": m.awarded_marks,
                        "status": m.status,
                    }
                    for m in marks
                ],
            }
        )
    return out


@router.patch("/submissions/{attempt_id}/grade")
def grade_submission_question(
    attempt_id: str,
    payload: GradeQuestionRequest,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    qm = (
        db.query(QuestionMark)
        .filter(
            QuestionMark.attempt_id == attempt_id,
            QuestionMark.question_id == payload.question_id,
        )
        .first()
    )
    if not qm:
        raise HTTPException(status_code=404, detail="Question mark record not found")
    if payload.awarded_marks < 0 or payload.awarded_marks > qm.max_marks:
        raise HTTPException(status_code=400, detail="Awarded marks out of range")
    qm.awarded_marks = payload.awarded_marks
    qm.status = "GRADED"
    qm.teacher_feedback = payload.teacher_feedback
    db.commit()
    return {"ok": True, "question_id": qm.question_id, "awarded_marks": qm.awarded_marks}


@router.post("/submissions/{attempt_id}/release")
def release_submission(
    attempt_id: str,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    att = db.query(Attempt).filter(Attempt.id == attempt_id).first()
    if not att:
        raise HTTPException(status_code=404, detail="Attempt not found")
    att.released = True
    att.status = "GRADED"
    db.commit()
    return {"ok": True, "attempt_id": att.id, "released": True}


@router.get("/practice-review/{student_id}")
def practice_review(
    student_id: str,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    stu = db.query(User).filter(User.id == student_id, User.role == "student").first()
    if not stu:
        raise HTTPException(status_code=404, detail="Student not found")

    released_atts = (
        db.query(Attempt)
        .filter(Attempt.student_id == student_id, Attempt.released == True)
        .all()
    )
    att_ids = [a.id for a in released_atts]
    marks = (
        db.query(QuestionMark)
        .filter(
            QuestionMark.attempt_id.in_(att_ids),
            QuestionMark.status.in_(["AUTO_GRADED", "GRADED"]),
        )
        .all()
        if att_ids
        else []
    )

    topic_agg = {}
    for m in marks:
        t = m.question.topic
        if t not in topic_agg:
            topic_agg[t] = {"earned": 0.0, "possible": 0.0, "count": 0}
        topic_agg[t]["earned"] += m.awarded_marks or 0.0
        topic_agg[t]["possible"] += m.max_marks
        topic_agg[t]["count"] += 1

    estimates = [
        {"topic": t, **compute_topic_estimate(v["earned"], v["possible"], v["count"])}
        for t, v in topic_agg.items()
    ]
    approved_qs = db.query(Question).filter(Question.status == "APPROVED").all()
    notes = db.query(TopicNote).all()
    recs = generate_practice_recommendations(estimates, approved_qs, notes)
    return {"student_id": student_id, "topic_estimates": estimates, "recommendations": recs}


@router.get("/notes")
def list_notes(teacher: User = Depends(require_teacher), db: Session = Depends(get_db)):
    notes = db.query(TopicNote).order_by(TopicNote.id).all()
    return [
        {
            "id": n.id,
            "subject": n.subject,
            "topic": n.topic,
            "title": n.title,
            "key_concept": n.key_concept,
            "formula_or_rule": n.formula_or_rule,
            "common_mistake_to_avoid": n.common_mistake_to_avoid,
        }
        for n in notes
    ]


@router.post("/notes")
def create_note(
    payload: TopicNoteCreate,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    nid = f"NOTE_{int(time.time() * 1000)}"
    note = TopicNote(
        id=nid,
        subject=payload.subject,
        topic=payload.topic,
        title=payload.title,
        key_concept=payload.key_concept,
        formula_or_rule=payload.formula_or_rule,
        common_mistake_to_avoid=payload.common_mistake_to_avoid,
        author_id=teacher.id,
    )
    db.add(note)
    db.commit()
    return {"ok": True, "id": nid}


class ExportPdfQuestionIn(BaseModel):
    prompt: str
    marks: int = 1
    type: Optional[str] = "SHORT"
    options: Optional[List[str]] = None


class ExportPdfRequest(BaseModel):
    title: str = "CBSE Class 10 Assessment"
    subject: str = "Mathematics"
    batch: str = "Batch A & B"
    duration_minutes: int = 30
    total_marks: Optional[int] = None
    questions: List[ExportPdfQuestionIn] = []


def _pdf_ascii(text: str) -> str:
    replacements = {
        "\u2014": "-",
        "\u2013": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "*",
        "\u00d7": "x",
        "\u2192": "->",
        "\u221a": "sqrt",
        "\u03a9": " ohm",
        "\u00b2": "^2",
        "\u00b3": "^3",
        "\u2082": "2",
        "\u2083": "3",
        "\u2084": "4",
    }
    out = str(text or "")
    for k, v in replacements.items():
        out = out.replace(k, v)
    return out.encode("latin-1", "replace").decode("latin-1")


@router.post("/papers/export-pdf")
def export_paper_pdf(
    payload: ExportPdfRequest,
    teacher: User = Depends(require_teacher),
):
    from fpdf import FPDF

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    total_marks = payload.total_marks or sum(q.marks for q in payload.questions)

    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 8, _pdf_ascii("CBSE Class 10 | Mathematics & Science Tuition Centre"), ln=True, align="C")
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 9, _pdf_ascii(payload.title), ln=True, align="C")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(
        0,
        7,
        _pdf_ascii(
            f"Subject: {payload.subject}  |  Batch: {payload.batch}  |  Marks: {total_marks}  |  Time: {payload.duration_minutes} mins"
        ),
        ln=True,
        align="C",
    )
    pdf.ln(4)
    pdf.cell(0, 7, "Student Name: ___________________________   Login ID: ___________________", ln=True)
    pdf.ln(4)

    for idx, q in enumerate(payload.questions, start=1):
        pdf.set_font("Helvetica", "B", 10)
        pdf.multi_cell(0, 6, _pdf_ascii(f"Q{idx}. {q.prompt} [{q.marks}m]"))
        if q.options:
            pdf.set_font("Helvetica", "", 9)
            pdf.multi_cell(0, 5, _pdf_ascii("   " + "   ".join(q.options)))
        pdf.ln(2)

    pdf_bytes = bytes(pdf.output())
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="assessment.pdf"'},
    )


def _derive_eval_status(att: Attempt) -> str:
    if att.eval_status in {"PENDING_AI_EVAL", "AI_EVALUATED", "UPDATED_FINALIZED"}:
        if att.released and att.status == "GRADED":
            return "UPDATED_FINALIZED"
        return att.eval_status
    if att.released and att.status == "GRADED":
        return "UPDATED_FINALIZED"
    return "PENDING_AI_EVAL"


def _section_label(q: Question) -> str:
    if q.type == "MCQ":
        return "Section A (MCQ)"
    if q.type == "LONG":
        return "Section C (Long)"
    return "Section B (Short)"


def _format_marking_scheme(raw_scheme) -> List[str]:
    if not raw_scheme:
        return []
    out: List[str] = []
    for item in raw_scheme:
        if isinstance(item, dict):
            step = item.get("step") or item.get("criterion") or ""
            m = item.get("marks")
            out.append(f"{step} ({m}m)" if m is not None else str(step))
        else:
            out.append(str(item))
    return out


def _derive_eval_stage(status_code: str) -> str:
    if status_code == "UPDATED_FINALIZED":
        return "FINALIZED"
    if status_code == "AI_EVALUATED":
        return "AI_EVALUATED"
    return "PENDING"


def _ensure_attempt_question_marks(db: Session, att: Attempt) -> None:
    """Ensure every question in a dynamic or pre-seeded attempt has a QuestionMark row."""
    existing_qids = {
        qm.question_id
        for qm in db.query(QuestionMark).filter(QuestionMark.attempt_id == att.id).all()
    }
    pqs = (
        db.query(PaperQuestion)
        .filter(PaperQuestion.paper_id == att.paper_id)
        .order_by(PaperQuestion.order_index)
        .all()
    )
    saved_map = {
        sa.question_id: sa
        for sa in db.query(SavedAnswer).filter(SavedAnswer.attempt_id == att.id).all()
    }
    added = False
    for pq in pqs:
        q = pq.question
        if not q or q.id in existing_qids:
            continue
        eff_marks = float(pq.marks_override if getattr(pq, "marks_override", None) is not None else q.marks)
        ans_text = (saved_map[q.id].answer_text if q.id in saved_map else "").strip()
        if q.type == "MCQ":
            is_correct = ans_text.lower() == (q.answer_key or "").strip().lower()
            db.add(
                QuestionMark(
                    attempt_id=att.id,
                    question_id=q.id,
                    max_marks=eff_marks,
                    awarded_marks=eff_marks if is_correct else 0.0,
                    status="AUTO_GRADED",
                )
            )
        else:
            db.add(
                QuestionMark(
                    attempt_id=att.id,
                    question_id=q.id,
                    max_marks=eff_marks,
                    awarded_marks=None,
                    status="PENDING_TEACHER",
                )
            )
        added = True
    if added:
        db.commit()


def _serialize_submission_eval(db: Session, att: Attempt) -> StudentSubmissionEvalOut:
    stu = db.query(User).filter(User.id == att.student_id).first()
    paper = db.query(PaperVersion).filter(PaperVersion.id == att.paper_id).first()
    qmarks = db.query(QuestionMark).filter(QuestionMark.attempt_id == att.id).all()
    saved_map = {
        sa.question_id: sa.answer_text
        for sa in db.query(SavedAnswer).filter(SavedAnswer.attempt_id == att.id).all()
    }

    q_out: List[QuestionEvaluationOut] = []
    total_awarded = 0.0
    total_possible = 0.0
    seen_qids = set()

    for qm in qmarks:
        q = qm.question
        if not q:
            continue
        seen_qids.add(q.id)
        max_m = float(qm.max_marks or q.marks)
        total_possible += max_m
        if qm.awarded_marks is not None:
            total_awarded += float(qm.awarded_marks)
        raw_ans = saved_map.get(q.id, "")
        is_mcq = q.type == "MCQ"

        q_dict = {
            "prompt": q.prompt,
            "type": q.type,
            "marks": max_m,
            "topic": q.topic,
            "answer_key": q.answer_key or "",
            "marking_scheme": q.marking_scheme or [],
        }
        missing_q_steps = [
            str(st.get("step_label") or "")
            for st in (qm.ai_step_breakdown or [])
            if isinstance(st, dict) and not st.get("earned")
        ]
        q_suggestion = ""
        if str(q.type).upper() != "MCQ":
            q_suggestion = (
                (getattr(qm, "improvement_suggestion", None) or "").strip()
                or build_improvement_suggestion(q_dict, qm.awarded_marks, max_m, missing_q_steps)
            )

        q_out.append(
            QuestionEvaluationOut(
                question_id=q.id,
                section=_section_label(q),
                topic=q.topic,
                type=q.type,
                max_marks=max_m,
                prompt=q.prompt,
                student_answer=raw_ans,
                selected_option=raw_ans if is_mcq else None,
                written_answer=None if is_mcq else raw_ans,
                auto_score=qm.awarded_marks if is_mcq else None,
                answer_key=q.answer_key or "",
                marking_scheme=_format_marking_scheme(q.marking_scheme),
                ai_suggested_marks=qm.ai_suggested_marks,
                ai_confidence=qm.ai_confidence,
                ai_confidence_label=qm.ai_confidence_label,
                ai_step_breakdown=qm.ai_step_breakdown,
                ai_feedback=qm.ai_feedback,
                improvement_suggestion=q_suggestion,
                awarded_marks=qm.awarded_marks,
                teacher_feedback=qm.teacher_feedback,
            )
        )

    # Fallback: include any PaperQuestion missing from QuestionMark (e.g. newly submitted / dynamic paper)
    pqs = (
        db.query(PaperQuestion)
        .filter(PaperQuestion.paper_id == att.paper_id)
        .order_by(PaperQuestion.order_index)
        .all()
    )
    for pq in pqs:
        q = pq.question
        if not q or q.id in seen_qids:
            continue
        max_m = float(pq.marks_override if getattr(pq, "marks_override", None) is not None else q.marks)
        total_possible += max_m
        raw_ans = saved_map.get(q.id, "")
        is_mcq = q.type == "MCQ"
        auto_score = None
        if is_mcq:
            auto_score = max_m if raw_ans.strip().lower() == (q.answer_key or "").strip().lower() else 0.0
            total_awarded += auto_score
        q_out.append(
            QuestionEvaluationOut(
                question_id=q.id,
                section=_section_label(q),
                topic=q.topic,
                type=q.type,
                max_marks=max_m,
                prompt=q.prompt,
                student_answer=raw_ans,
                selected_option=raw_ans if is_mcq else None,
                written_answer=None if is_mcq else raw_ans,
                auto_score=auto_score,
                answer_key=q.answer_key or "",
                marking_scheme=_format_marking_scheme(q.marking_scheme),
                awarded_marks=auto_score,
                teacher_feedback="",
            )
        )

    # Pick the primary written question (SHORT/LONG) for top-level card summary, or first question
    primary_q = next((q for q in q_out if q.type in {"SHORT", "LONG"}), q_out[0] if q_out else None)
    status_code = _derive_eval_status(att)
    missing_steps = [
        st.step_label
        for st in ((primary_q.ai_step_breakdown if primary_q else None) or [])
        if not (st["earned"] if isinstance(st, dict) else st.earned)
    ]

    return StudentSubmissionEvalOut(
        attempt_id=att.id,
        student_id=att.student_id,
        student_name=stu.name if stu else att.student_id,
        student_login_id=stu.login_id if stu else att.student_id,
        batch=(stu.batch if stu and stu.batch else "Batch A"),
        paper_id=att.paper_id,
        paper_title=paper.title if paper else att.paper_id,
        subject=paper.subject if paper else "Mathematics",
        total_marks=float(paper.total_marks if paper and paper.total_marks else total_possible),
        submitted_at=att.submitted_at or att.started_at,
        topic=primary_q.topic if primary_q else "",
        question_prompt=primary_q.prompt if primary_q else "",
        max_marks=primary_q.max_marks if primary_q else 0.0,
        typed_answer=primary_q.student_answer if primary_q else "",
        expected_answer=primary_q.answer_key if primary_q else "",
        marking_scheme=primary_q.marking_scheme if primary_q else [],
        ai_breakdown=primary_q.ai_step_breakdown if primary_q else None,
        ai_suggested_marks=primary_q.ai_suggested_marks if primary_q else None,
        ai_feedback=primary_q.ai_feedback if primary_q else None,
        missing_steps=missing_steps,
        mistakes=[st.note if not isinstance(st, dict) else st.get("note", "") for st in ((primary_q.ai_step_breakdown if primary_q else None) or []) if not (st["earned"] if isinstance(st, dict) else st.earned)],
        teacher_awarded=(primary_q.awarded_marks if primary_q else None),
        status=status_code,
        eval_status=_derive_eval_stage(status_code),
        total_awarded=round_half(total_awarded),
        total_possible=round_half(total_possible),
        questions=q_out,
    )


@router.get("/evaluations", response_model=List[StudentSubmissionEvalOut])
def list_evaluations(
    batch: Optional[str] = None,
    paper_id: Optional[str] = None,
    status: Optional[str] = None,
    student_id: Optional[str] = None,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    # Query ALL submitted/evaluated/finalized/graded attempts across ALL papers (no hardcoded paper filter)
    all_atts = (
        db.query(Attempt)
        .filter(Attempt.status.in_(["SUBMITTED", "AI_EVALUATED", "FINALIZED", "GRADED"]))
        .order_by(Attempt.submitted_at.desc(), Attempt.started_at.desc())
        .all()
    )

    # Also include any attempt with saved answers or marks not yet caught above
    seen_att_ids = {a.id for a in all_atts}
    ans_att_ids = {aid for (aid,) in db.query(SavedAnswer.attempt_id).distinct().all()}
    qm_att_ids = {aid for (aid,) in db.query(QuestionMark.attempt_id).distinct().all()}
    extra_ids = (ans_att_ids | qm_att_ids) - seen_att_ids
    if extra_ids:
        extras = (
            db.query(Attempt)
            .filter(Attempt.id.in_(extra_ids))
            .order_by(Attempt.submitted_at.desc(), Attempt.started_at.desc())
            .all()
        )
        all_atts.extend(extras)

    # Sort strictly newest submitted_at first (falling back to started_at)
    def _sort_key(a: Attempt):
        ts = a.submitted_at or a.started_at
        return ts.timestamp() if ts else 0.0

    all_atts.sort(key=_sort_key, reverse=True)

    results: List[StudentSubmissionEvalOut] = []
    for att in all_atts:
        if student_id and att.student_id != student_id:
            continue
        serialized = _serialize_submission_eval(db, att)
        if batch and batch != "All" and serialized.batch != batch:
            continue
        if paper_id and paper_id != "All" and serialized.paper_id != paper_id:
            continue
        if status and status != "All":
            allowed = {serialized.status, serialized.eval_status}
            if serialized.eval_status == "PENDING":
                allowed.add("SUBMITTED")
            if status not in allowed:
                continue
        results.append(serialized)
    return results


@router.get("/evaluations/{attempt_id}", response_model=StudentSubmissionEvalOut)
def get_evaluation_detail(
    attempt_id: str,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    att = db.query(Attempt).filter(Attempt.id == attempt_id).first()
    if not att:
        # Also allow lookup by student_id so clicking a roster student returns their real evaluation
        stu_atts = (
            db.query(Attempt)
            .filter(Attempt.student_id == attempt_id)
            .order_by(Attempt.submitted_at.desc(), Attempt.started_at.desc())
            .all()
        )
        submitted = [a for a in stu_atts if a.status in {"SUBMITTED", "AI_EVALUATED", "FINALIZED", "GRADED"}]
        att = submitted[0] if submitted else (stu_atts[0] if stu_atts else None)
    if not att:
        raise HTTPException(status_code=404, detail="Submission attempt not found")
    return _serialize_submission_eval(db, att)


@router.post("/evaluations/{attempt_id}/ai-evaluate", response_model=StudentSubmissionEvalOut)
def ai_evaluate_submission(
    attempt_id: str,
    payload: Optional[AiEvaluateRequestIn] = None,
    teacher: User = Depends(get_optional_current_user),
    db: Session = Depends(get_db),
):
    att = db.query(Attempt).filter(Attempt.id == attempt_id).first()
    if not att:
        raise HTTPException(status_code=404, detail="Submission attempt not found")

    _ensure_attempt_question_marks(db, att)
    target_qid = payload.question_id if payload else None
    qmarks = db.query(QuestionMark).filter(QuestionMark.attempt_id == att.id).all()
    saved_map = {
        sa.question_id: sa.answer_text
        for sa in db.query(SavedAnswer).filter(SavedAnswer.attempt_id == att.id).all()
    }

    for qm in qmarks:
        if target_qid and qm.question_id != target_qid:
            continue
        q = qm.question
        if not q:
            continue
        stu_ans = saved_map.get(q.id, "")
        eval_res = evaluate_submission_with_gemini(
            {
                "id": q.id,
                "prompt": q.prompt,
                "type": q.type,
                "marks": float(qm.max_marks or q.marks),
                "answer_key": q.answer_key,
                "marking_scheme": q.marking_scheme,
            },
            stu_ans,
        )
        # Human-in-the-Loop: NEVER overwrite official awarded_marks, status='GRADED', or released=True
        qm.ai_suggested_marks = eval_res["ai_suggested_marks"]
        qm.ai_confidence = eval_res["ai_confidence"]
        qm.ai_confidence_label = eval_res["ai_confidence_label"]
        qm.ai_step_breakdown = eval_res["ai_step_breakdown"]
        qm.ai_feedback = eval_res["ai_feedback"]
        qm.improvement_suggestion = eval_res.get("improvement_suggestion") or ""

    if att.eval_status != "UPDATED_FINALIZED":
        att.eval_status = "AI_EVALUATED"

    db.commit()
    db.refresh(att)
    return _serialize_submission_eval(db, att)


@router.patch("/evaluations/{attempt_id}/marks")
def update_evaluation_marks(
    attempt_id: str,
    payload: MarkUpdateRequestIn,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    att = db.query(Attempt).filter(Attempt.id == attempt_id).first()
    if not att:
        raise HTTPException(status_code=404, detail="Submission attempt not found")

    _ensure_attempt_question_marks(db, att)
    qm_map = {
        qm.question_id: qm
        for qm in db.query(QuestionMark).filter(QuestionMark.attempt_id == att.id).all()
    }

    for item in payload.updates:
        qm = qm_map.get(item.question_id)
        if not qm:
            raise HTTPException(status_code=404, detail=f"Question {item.question_id} not in attempt")
        max_m = float(qm.max_marks)
        val = float(item.awarded_marks)
        if val < 0 or val > max_m:
            raise HTTPException(
                status_code=400,
                detail=f"Awarded marks for {item.question_id} must be between 0 and {max_m}",
            )
        # Strict 0.5-mark increment validation
        if abs((val * 2.0) - round(val * 2.0)) > 1e-6:
            raise HTTPException(
                status_code=400,
                detail=f"Awarded marks for {item.question_id} must be in 0.5 increments (got {val})",
            )
        qm.awarded_marks = round_half(val)
        qm.teacher_feedback = item.teacher_feedback or ""
        qm.status = "GRADED"
        if qm.question and str(qm.question.type).upper() != "MCQ" and not (getattr(qm, "improvement_suggestion", None) or "").strip():
            missing_q_steps = [
                str(st.get("step_label") or "")
                for st in (qm.ai_step_breakdown or [])
                if isinstance(st, dict) and not st.get("earned")
            ]
            qm.improvement_suggestion = build_improvement_suggestion(
                {
                    "prompt": qm.question.prompt,
                    "type": qm.question.type,
                    "marks": max_m,
                    "topic": qm.question.topic,
                    "answer_key": qm.question.answer_key or "",
                    "marking_scheme": qm.question.marking_scheme or [],
                },
                qm.awarded_marks,
                max_m,
                missing_q_steps,
            )

    # Human-in-the-Loop finalization: only now does the attempt count toward student analytics
    att.eval_status = "UPDATED_FINALIZED"
    att.status = "GRADED"
    att.released = True
    db.commit()
    db.refresh(att)

    # Recalculate student's smoothed topic mastery across all released/finalized attempts
    released_atts = (
        db.query(Attempt)
        .filter(Attempt.student_id == att.student_id, Attempt.released == True)
        .all()
    )
    rel_ids = [a.id for a in released_atts]
    rel_marks = (
        db.query(QuestionMark)
        .filter(
            QuestionMark.attempt_id.in_(rel_ids),
            QuestionMark.status.in_(["AUTO_GRADED", "GRADED"]),
        )
        .all()
        if rel_ids
        else []
    )
    topic_agg = {}
    for m in rel_marks:
        t = m.question.topic
        if t not in topic_agg:
            topic_agg[t] = {"earned": 0.0, "possible": 0.0, "count": 0}
        topic_agg[t]["earned"] += float(m.awarded_marks or 0.0)
        topic_agg[t]["possible"] += float(m.max_marks)
        topic_agg[t]["count"] += 1

    recalculated_topics = [
        {"topic": t, **compute_topic_estimate(v["earned"], v["possible"], v["count"])}
        for t, v in topic_agg.items()
    ]

    return {
        "submission": _serialize_submission_eval(db, att),
        "topic_estimates": recalculated_topics,
    }
