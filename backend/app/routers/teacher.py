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
from app.ai_evaluator import round_half
from app.services.gemini_service import evaluate_submission_with_gemini
from app.analytics import (
    validate_blueprint,
    compute_topic_estimate,
    generate_practice_recommendations,
)

router = APIRouter(prefix="/teacher", tags=["Teacher"])


@router.get("/questions", response_model=list[QuestionTeacherOut])
def list_questions(teacher: User = Depends(require_teacher), db: Session = Depends(get_db)):
    qs = db.query(Question).order_by(Question.id).all()
    return [
        QuestionTeacherOut(
            id=q.id,
            subject=q.subject,
            chapter=q.chapter,
            topic=q.topic,
            type=q.type,
            marks=q.marks,
            difficulty=q.difficulty,
            status=q.status,
            prompt=q.prompt,
            options=q.options,
            answer_key=q.answer_key,
            marking_scheme=q.marking_scheme or [],
        )
        for q in qs
    ]


@router.post("/questions", response_model=QuestionTeacherOut)
def create_question(
    payload: QuestionCreate,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    qid = f"Q_{int(time.time() * 1000)}"
    q = Question(
        id=qid,
        subject=payload.subject,
        chapter=payload.chapter,
        topic=payload.topic,
        type=payload.type,
        marks=payload.marks,
        difficulty=payload.difficulty,
        status="PENDING",
        prompt=payload.prompt,
        options=payload.options,
        answer_key=payload.answer_key,
        marking_scheme=payload.marking_scheme,
        author_id=teacher.id,
    )
    db.add(q)
    db.commit()
    db.refresh(q)
    return QuestionTeacherOut(
        id=q.id,
        subject=q.subject,
        chapter=q.chapter,
        topic=q.topic,
        type=q.type,
        marks=q.marks,
        difficulty=q.difficulty,
        status=q.status,
        prompt=q.prompt,
        options=q.options,
        answer_key=q.answer_key,
        marking_scheme=q.marking_scheme or [],
    )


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
    return {"ok": True, "id": q.id, "status": q.status}


@router.post("/papers/validate", response_model=BlueprintValidationOut)
def validate_paper(
    payload: PaperValidateRequest,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    qs = db.query(Question).filter(Question.id.in_(payload.question_ids)).all()
    if len(qs) != len(payload.question_ids):
        raise HTTPException(status_code=400, detail="One or more question IDs not found")
    return validate_blueprint(qs, payload.rules)


@router.post("/papers/publish")
def publish_paper(
    payload: PaperPublishRequest,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    qs = db.query(Question).filter(Question.id.in_(payload.question_ids)).all()
    if len(qs) != len(payload.question_ids):
        raise HTTPException(status_code=400, detail="One or more question IDs not found")
    rules = payload.rules
    if rules is None:
        c1 = sum(1 for q in qs if q.type == "MCQ" and q.marks == 1)
        c2 = sum(1 for q in qs if q.type == "SHORT" and q.marks == 2)
        c4 = sum(1 for q in qs if q.type == "LONG" and q.marks == 4)
        dyn_total = sum(q.marks for q in qs)
        scaled_dur = payload.duration_minutes or max(15, round(dyn_total * 1.5))
        rules = {
            "title": payload.title,
            "subject": payload.subject,
            "target_total_marks": dyn_total,
            "req_1m_mcq": c1,
            "req_2m_short": c2,
            "req_4m_long": c4,
            "core_weight_min": 35,
            "core_weight_max": 45,
            "duration_minutes": scaled_dur,
            "target_batch": payload.batch,
        }
    check = validate_blueprint(qs, rules)
    if not check["valid"]:
        raise HTTPException(status_code=400, detail={"errors": check["errors"]})

    is_dict = isinstance(rules, dict)
    title = rules["title"] if is_dict else rules.title
    duration_minutes = (
        rules["duration_minutes"]
        if is_dict
        else (rules.duration_minutes or max(15, round(check["total_marks"] * 1.5)))
    )
    target_batch = rules["target_batch"] if is_dict else rules.target_batch
    batches = ["Batch A", "Batch B"] if target_batch == "Both" else [target_batch]

    created_ids = []
    for idx_b, b_name in enumerate(batches):
        pid = f"PV_{int(time.time() * 1000)}_{idx_b}"
        pv = PaperVersion(
            id=pid,
            title=title,
            subject=payload.subject,
            batch=b_name,
            duration_minutes=duration_minutes,
            total_marks=check["total_marks"],
            is_active=True,
            is_completed_batch_test=False,
            published_by=teacher.id,
        )
        db.add(pv)
        for idx, qid in enumerate(payload.question_ids, start=1):
            db.add(PaperQuestion(paper_id=pid, question_id=qid, order_index=idx))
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

    for qm in qmarks:
        q = qm.question
        if not q:
            continue
        total_possible += float(qm.max_marks or q.marks)
        if qm.awarded_marks is not None:
            total_awarded += float(qm.awarded_marks)

        q_out.append(
            QuestionEvaluationOut(
                question_id=q.id,
                section=_section_label(q),
                topic=q.topic,
                type=q.type,
                max_marks=float(qm.max_marks or q.marks),
                prompt=q.prompt,
                student_answer=saved_map.get(q.id, ""),
                answer_key=q.answer_key or "",
                marking_scheme=_format_marking_scheme(q.marking_scheme),
                ai_suggested_marks=qm.ai_suggested_marks,
                ai_confidence=qm.ai_confidence,
                ai_confidence_label=qm.ai_confidence_label,
                ai_step_breakdown=qm.ai_step_breakdown,
                ai_feedback=qm.ai_feedback,
                awarded_marks=qm.awarded_marks,
                teacher_feedback=qm.teacher_feedback,
            )
        )

    return StudentSubmissionEvalOut(
        attempt_id=att.id,
        student_id=att.student_id,
        student_name=stu.name if stu else att.student_id,
        student_login_id=stu.login_id if stu else att.student_id,
        batch=(stu.batch if stu and stu.batch else "Batch A"),
        paper_id=att.paper_id,
        paper_title=paper.title if paper else att.paper_id,
        subject=paper.subject if paper else "Mathematics",
        status=_derive_eval_status(att),
        total_awarded=round_half(total_awarded),
        total_possible=round_half(total_possible),
        questions=q_out,
    )


@router.get("/evaluations", response_model=List[StudentSubmissionEvalOut])
def list_evaluations(
    batch: Optional[str] = None,
    paper_id: Optional[str] = None,
    status: Optional[str] = None,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    atts = (
        db.query(Attempt)
        .filter(Attempt.status.in_(["SUBMITTED", "GRADED"]))
        .order_by(Attempt.started_at.desc())
        .all()
    )
    results: List[StudentSubmissionEvalOut] = []
    for att in atts:
        serialized = _serialize_submission_eval(db, att)
        if batch and batch != "All" and serialized.batch != batch:
            continue
        if paper_id and paper_id != "All" and serialized.paper_id != paper_id:
            continue
        if status and status != "All" and serialized.status != status:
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
