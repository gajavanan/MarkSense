import time
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException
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
from typing import Optional
from app.schemas import (
    StudentQuestionOut,
    StudentPaperOut,
    StudentAttemptOut,
    AutosaveRequest,
    SubmitAttemptPayloadIn,
    EvaluatedQuestionResultOut,
    StudentAssessmentResultOut,
)
from app.ai_evaluator import (
    build_improvement_suggestion,
    format_model_solution,
    round_half,
)
from app.security import require_student
from app.redis_queue import schedule_deadline
from app.worker import finalize_attempt_in_db
from app.analytics import compute_topic_estimate, generate_practice_recommendations, ensure_mcq_options

router = APIRouter(prefix="/student", tags=["Student"])


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _effective_duration_minutes(total_marks: int, stored_duration: int | None) -> int:
    min_scaled = max(30, round((total_marks or 20) * 1.5))
    stored = int(stored_duration or 0)
    if (total_marks or 0) >= 40 and stored <= 30:
        return min_scaled
    return max(stored, min_scaled)


def _normalize_batch_token(val: Optional[str]) -> str:
    return str(val or "").strip().lower().replace("batch ", "").strip()


def _batch_matches(paper_batch: Optional[str], student_batch: Optional[str]) -> bool:
    pb_raw = str(paper_batch or "").strip().lower()
    if pb_raw in {"all", "both", "both batches", "all batches"}:
        return True
    pb_tok = _normalize_batch_token(paper_batch)
    sb_tok = _normalize_batch_token(student_batch)
    if not pb_tok or pb_tok in {"all", "both", "both batches"}:
        return True
    return pb_tok == sb_tok


def _serialize_student_papers(db: Session, batch: str, student_id: str | None = None):
    all_active = (
        db.query(PaperVersion)
        .filter(PaperVersion.is_active == True)
        .order_by(PaperVersion.created_at.desc())
        .all()
    )
    active_papers = [
        p
        for p in all_active
        if str(getattr(p, "status", None) or "PUBLISHED").strip().upper() == "PUBLISHED"
        and _batch_matches(p.batch, batch)
    ]
    assigned_out = []
    for idx, p in enumerate(active_papers):
        pqs = (
            db.query(PaperQuestion)
            .filter(PaperQuestion.paper_id == p.id)
            .order_by(PaperQuestion.order_index)
            .all()
        )
        eff_dur = _effective_duration_minutes(p.total_marks, p.duration_minutes)

        attempt_status = "NOT_STARTED"
        attempt_id = None
        if student_id:
            att = (
                db.query(Attempt)
                .filter(Attempt.paper_id == p.id, Attempt.student_id == student_id)
                .order_by(Attempt.started_at.desc())
                .first()
            )
            if att:
                attempt_id = att.id
                if att.released or att.status in {"GRADED", "FINALIZED"} or att.eval_status == "UPDATED_FINALIZED":
                    attempt_status = "FINALIZED"
                elif att.status in {"SUBMITTED", "AI_EVALUATED"}:
                    attempt_status = "SUBMITTED"
                else:
                    attempt_status = "IN_PROGRESS"

        can_attempt = attempt_status in {"NOT_STARTED", "IN_PROGRESS"}
        is_previous_pending = (idx > 0) and can_attempt

        assigned_out.append(
            StudentPaperOut(
                id=p.id,
                title=p.title,
                subject=p.subject,
                batch=p.batch,
                duration_minutes=eff_dur,
                total_marks=p.total_marks,
                attempt_status=attempt_status,
                can_attempt=can_attempt,
                is_previous_pending=is_previous_pending,
                attempt_id=attempt_id,
                questions=[
                    StudentQuestionOut(
                        id=pq.question.id,
                        subject=pq.question.subject,
                        chapter=pq.question.chapter,
                        topic=pq.question.topic,
                        type=pq.question.type,
                        marks=int(pq.marks_override if getattr(pq, "marks_override", None) is not None else pq.question.marks),
                        difficulty=pq.question.difficulty,
                        prompt=pq.question.prompt,
                        options=ensure_mcq_options(pq.question.type, pq.question.options, pq.question.answer_key),
                    )
                    for pq in pqs
                    if pq.question is not None
                ],
            )
        )
    return assigned_out


@router.get("/assessments")
def student_assessments(
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    return _serialize_student_papers(db, student.batch, student.id)


@router.get("/assessments/{paper_id}", response_model=StudentPaperOut)
def student_assessment_detail(
    paper_id: str,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    matches = _serialize_student_papers(db, student.batch, student.id)
    found = next((p for p in matches if p.id == paper_id), None)
    if found:
        return found
    paper = db.query(PaperVersion).filter(PaperVersion.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Assessment not found")
    pqs = (
        db.query(PaperQuestion)
        .filter(PaperQuestion.paper_id == paper.id)
        .order_by(PaperQuestion.order_index)
        .all()
    )
    eff_dur = _effective_duration_minutes(paper.total_marks, paper.duration_minutes)
    return StudentPaperOut(
        id=paper.id,
        title=paper.title,
        subject=paper.subject,
        batch=paper.batch,
        duration_minutes=eff_dur,
        total_marks=paper.total_marks,
        attempt_status="NOT_STARTED",
        can_attempt=True,
        is_previous_pending=False,
        attempt_id=None,
        questions=[
            StudentQuestionOut(
                id=pq.question.id,
                subject=pq.question.subject,
                chapter=pq.question.chapter,
                topic=pq.question.topic,
                type=pq.question.type,
                marks=int(pq.marks_override if getattr(pq, "marks_override", None) is not None else pq.question.marks),
                difficulty=pq.question.difficulty,
                prompt=pq.question.prompt,
                options=ensure_mcq_options(pq.question.type, pq.question.options, pq.question.answer_key),
            )
            for pq in pqs
            if pq.question is not None
        ],
    )


@router.get("/dashboard")
def student_dashboard(
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    assigned_out = _serialize_student_papers(db, student.batch, student.id)

    # Released attempts only for topic mastery
    released_atts = (
        db.query(Attempt)
        .filter(Attempt.student_id == student.id, Attempt.released == True)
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

    topic_estimates = [
        {"topic": t, **compute_topic_estimate(v["earned"], v["possible"], v["count"])}
        for t, v in topic_agg.items()
    ]

    approved_qs = db.query(Question).filter(Question.status == "APPROVED").all()
    notes = db.query(TopicNote).all()
    recommendations = generate_practice_recommendations(topic_estimates, approved_qs, notes)

    return {
        "student": {
            "id": student.id,
            "login_id": student.login_id,
            "name": student.name,
            "batch": student.batch,
        },
        "assigned_papers": assigned_out,
        "topic_estimates": topic_estimates,
        "recommendations": recommendations,
    }


def _start_or_resume_attempt(paper_id: str, student: User, db: Session) -> StudentAttemptOut:
    paper = db.query(PaperVersion).filter(PaperVersion.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    now = datetime.now(timezone.utc)
    eff_duration_min = _effective_duration_minutes(paper.total_marks, paper.duration_minutes)
    duration_seconds = eff_duration_min * 60

    submitted_existing = (
        db.query(Attempt)
        .filter(
            Attempt.paper_id == paper_id,
            Attempt.student_id == student.id,
            Attempt.status.in_(["SUBMITTED", "GRADED"]),
        )
        .first()
    )
    if submitted_existing:
        raise HTTPException(
            status_code=409,
            detail="You have already submitted this assessment.",
        )

    existing = (
        db.query(Attempt)
        .filter(
            Attempt.paper_id == paper_id,
            Attempt.student_id == student.id,
            Attempt.status == "IN_PROGRESS",
        )
        .first()
    )
    if existing:
        saved_count = db.query(SavedAnswer).filter(SavedAnswer.attempt_id == existing.id).count()
        deadline_utc = _to_utc(existing.deadline_at)
        # If stale/expired with zero saved answers, reset for full countdown time
        if now >= deadline_utc and saved_count == 0:
            existing.started_at = now
            existing.deadline_at = now + timedelta(seconds=duration_seconds)
            db.commit()
            db.refresh(existing)
            schedule_deadline(existing.id, existing.deadline_at.timestamp())
            deadline_utc = _to_utc(existing.deadline_at)

        rem_sec = max(0, int((deadline_utc - now).total_seconds()))
        return StudentAttemptOut(
            id=existing.id,
            paper_id=existing.paper_id,
            student_id=existing.student_id,
            status=existing.status,
            released=existing.released,
            started_at=existing.started_at,
            deadline_at=existing.deadline_at,
            submitted_at=existing.submitted_at,
            duration_minutes=eff_duration_min,
            remaining_seconds=rem_sec,
        )

    deadline = now + timedelta(seconds=duration_seconds)
    att = Attempt(
        id=f"ATT_{int(time.time() * 1000)}",
        paper_id=paper_id,
        student_id=student.id,
        status="IN_PROGRESS",
        eval_status="PENDING_AI_EVAL",
        released=False,
        started_at=now,
        deadline_at=deadline,
    )
    db.add(att)
    db.commit()
    db.refresh(att)

    schedule_deadline(att.id, deadline.timestamp())
    return StudentAttemptOut(
        id=att.id,
        paper_id=att.paper_id,
        student_id=att.student_id,
        status=att.status,
        released=att.released,
        started_at=att.started_at,
        deadline_at=att.deadline_at,
        submitted_at=att.submitted_at,
        duration_minutes=eff_duration_min,
        remaining_seconds=duration_seconds,
    )


@router.post("/tests/{paper_id}/start", response_model=StudentAttemptOut)
def start_test(
    paper_id: str,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    return _start_or_resume_attempt(paper_id, student, db)


@router.post("/assessments/{paper_id}/start", response_model=StudentAttemptOut)
def start_assessment(
    paper_id: str,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    return _start_or_resume_attempt(paper_id, student, db)


@router.put("/attempts/{attempt_id}/autosave")
@router.post("/attempts/{attempt_id}/answers")
@router.post("/attempts/{attempt_id}/save")
def autosave_answer(
    attempt_id: str,
    payload: AutosaveRequest,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    att = db.query(Attempt).filter(Attempt.id == attempt_id).first()
    if not att:
        raise HTTPException(status_code=404, detail="Attempt not found")
    if att.student_id != student.id:
        raise HTTPException(status_code=403, detail="Cannot access another student's attempt")

    now = datetime.now(timezone.utc)
    if att.status == "IN_PROGRESS" and now >= _to_utc(att.deadline_at):
        finalize_attempt_in_db(db, att)
        raise HTTPException(status_code=409, detail="Test deadline expired; attempt auto-submitted")

    if att.status != "IN_PROGRESS":
        raise HTTPException(status_code=409, detail="Attempt already finalized")

    existing = (
        db.query(SavedAnswer)
        .filter(
            SavedAnswer.attempt_id == attempt_id,
            SavedAnswer.question_id == payload.question_id,
        )
        .first()
    )
    if existing:
        if payload.answer_version <= existing.answer_version:
            raise HTTPException(
                status_code=409,
                detail=f"Stale answer_version {payload.answer_version} <= {existing.answer_version}",
            )
        existing.answer_text = payload.answer_text
        existing.flagged = payload.flagged
        existing.answer_version = payload.answer_version
        existing.updated_at = now
    else:
        db.add(
            SavedAnswer(
                attempt_id=attempt_id,
                question_id=payload.question_id,
                answer_text=payload.answer_text,
                flagged=payload.flagged,
                answer_version=payload.answer_version,
                updated_at=now,
            )
        )

    db.commit()
    return {"ok": True, "answer_version": payload.answer_version}


def _persist_submitted_answers(db: Session, att: Attempt, payload: Optional[SubmitAttemptPayloadIn]):
    if not payload or not payload.answers:
        return
    now = datetime.now(timezone.utc)
    existing_map = {
        sa.question_id: sa
        for sa in db.query(SavedAnswer).filter(SavedAnswer.attempt_id == att.id).all()
    }
    for item in payload.answers:
        qid = (item.question_id or "").strip()
        if not qid:
            continue
        ans_text = (
            item.selected_option
            if item.selected_option is not None and item.selected_option != ""
            else item.written_answer
            if item.written_answer is not None and item.written_answer != ""
            else (item.answer_text or "")
        )
        ex = existing_map.get(qid)
        if ex:
            ex.answer_text = ans_text
            ex.flagged = bool(item.flagged)
            ex.answer_version = (ex.answer_version or 0) + 1
            ex.updated_at = now
        else:
            db.add(
                SavedAnswer(
                    attempt_id=att.id,
                    question_id=qid,
                    answer_text=ans_text,
                    flagged=bool(item.flagged),
                    answer_version=1,
                    updated_at=now,
                )
            )
    db.commit()


def _build_attempt_response(att: Attempt, paper: Optional[PaperVersion], remaining_seconds: int) -> StudentAttemptOut:
    eff_dur = _effective_duration_minutes(paper.total_marks if paper else 20, paper.duration_minutes if paper else 30)
    return StudentAttemptOut(
        id=att.id,
        paper_id=att.paper_id,
        paper_title=paper.title if paper else att.paper_id,
        subject=paper.subject if paper else None,
        total_marks=paper.total_marks if paper else None,
        student_id=att.student_id,
        status=att.status,
        eval_status=att.eval_status,
        released=att.released,
        started_at=att.started_at,
        deadline_at=att.deadline_at,
        submitted_at=att.submitted_at,
        duration_minutes=eff_dur,
        remaining_seconds=remaining_seconds,
    )


@router.post("/attempts/{attempt_id}/submit", response_model=StudentAttemptOut)
def submit_attempt(
    attempt_id: str,
    payload: Optional[SubmitAttemptPayloadIn] = None,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    att = db.query(Attempt).filter(Attempt.id == attempt_id).first()
    if not att:
        raise HTTPException(status_code=404, detail="Attempt not found")
    if att.student_id != student.id:
        raise HTTPException(status_code=403, detail="Cannot submit another student's attempt")

    if att.status == "IN_PROGRESS":
        _persist_submitted_answers(db, att, payload)

    finalized = finalize_attempt_in_db(db, att)
    if finalized.submitted_at is None:
        finalized.submitted_at = datetime.now(timezone.utc)
    if finalized.status == "SUBMITTED" and finalized.eval_status != "UPDATED_FINALIZED":
        finalized.eval_status = "PENDING_AI_EVAL"
    db.commit()
    db.refresh(finalized)

    paper = db.query(PaperVersion).filter(PaperVersion.id == finalized.paper_id).first()
    return _build_attempt_response(finalized, paper, 0)


@router.post("/assessments/{paper_id}/submit", response_model=StudentAttemptOut)
def submit_assessment(
    paper_id: str,
    payload: Optional[SubmitAttemptPayloadIn] = None,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    paper = db.query(PaperVersion).filter(PaperVersion.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    att = (
        db.query(Attempt)
        .filter(Attempt.paper_id == paper_id, Attempt.student_id == student.id)
        .order_by(Attempt.started_at.desc())
        .first()
    )
    now = datetime.now(timezone.utc)
    if not att:
        eff_dur = _effective_duration_minutes(paper.total_marks, paper.duration_minutes)
        att = Attempt(
            id=f"ATT_{int(time.time() * 1000)}",
            paper_id=paper_id,
            student_id=student.id,
            status="IN_PROGRESS",
            eval_status="PENDING_AI_EVAL",
            released=False,
            started_at=now,
            deadline_at=now + timedelta(minutes=eff_dur),
        )
        db.add(att)
        db.commit()
        db.refresh(att)

    if att.status == "IN_PROGRESS":
        _persist_submitted_answers(db, att, payload)

    finalized = finalize_attempt_in_db(db, att)
    if finalized.submitted_at is None:
        finalized.submitted_at = now
    if finalized.status == "SUBMITTED" and finalized.eval_status != "UPDATED_FINALIZED":
        finalized.eval_status = "PENDING_AI_EVAL"
    db.commit()
    db.refresh(finalized)

    return _build_attempt_response(finalized, paper, 0)


def _format_marking_scheme_lines(raw_scheme) -> list[str]:
    if not raw_scheme:
        return []
    out = []
    for item in raw_scheme:
        if isinstance(item, dict):
            step = item.get("step") or item.get("criterion") or ""
            m = item.get("marks")
            out.append(f"{step} ({m}m)" if m is not None else str(step))
        else:
            out.append(str(item))
    return out


def _serialize_student_result(db: Session, att: Attempt) -> StudentAssessmentResultOut:
    paper = db.query(PaperVersion).filter(PaperVersion.id == att.paper_id).first()
    qmarks = db.query(QuestionMark).filter(QuestionMark.attempt_id == att.id).all()
    saved_map = {
        sa.question_id: sa.answer_text
        for sa in db.query(SavedAnswer).filter(SavedAnswer.attempt_id == att.id).all()
    }
    pqs = (
        db.query(PaperQuestion)
        .filter(PaperQuestion.paper_id == att.paper_id)
        .order_by(PaperQuestion.order_index)
        .all()
    )
    pq_override_map = {pq.question_id: pq.marks_override for pq in pqs}
    qm_by_qid = {qm.question_id: qm for qm in qmarks}

    # Only reveal answer keys & model solutions once attempt is submitted / released (never IN_PROGRESS)
    can_reveal_key = att.status != "IN_PROGRESS"

    ordered_questions = []
    seen = set()
    for pq in pqs:
        if pq.question:
            ordered_questions.append(pq.question)
            seen.add(pq.question.id)
    for qm in qmarks:
        if qm.question and qm.question.id not in seen:
            ordered_questions.append(qm.question)
            seen.add(qm.question.id)

    # Sort MCQs first, then SHORT, then LONG for clear board-pattern display
    type_rank = {"MCQ": 0, "SHORT": 1, "LONG": 2}
    ordered_questions.sort(key=lambda qq: type_rank.get(str(qq.type).upper(), 3))

    q_results: list[EvaluatedQuestionResultOut] = []
    total_awarded = 0.0
    total_possible = 0.0

    for q in ordered_questions:
        qm = qm_by_qid.get(q.id)
        override_m = pq_override_map.get(q.id)
        max_m = float(qm.max_marks if qm and qm.max_marks else (override_m if override_m is not None else q.marks))
        total_possible += max_m
        awarded = float(qm.awarded_marks) if qm and qm.awarded_marks is not None else None
        if awarded is not None:
            total_awarded += awarded

        stu_ans = saved_map.get(q.id, "")
        q_dict = {
            "prompt": q.prompt,
            "type": q.type,
            "marks": max_m,
            "topic": q.topic,
            "answer_key": q.answer_key or "",
            "marking_scheme": q.marking_scheme or [],
        }
        scheme_lines = _format_marking_scheme_lines(q.marking_scheme) if can_reveal_key else []
        model_sol = format_model_solution(q_dict) if can_reveal_key else ""
        correct_ans = (q.answer_key or "") if can_reveal_key else ""
        is_correct = awarded is not None and awarded >= max_m and max_m > 0

        missing_steps = []
        if qm and isinstance(qm.ai_step_breakdown, list):
            for st in qm.ai_step_breakdown:
                if isinstance(st, dict) and not st.get("earned"):
                    missing_steps.append(str(st.get("step_label") or ""))

        step_fb = ""
        if qm:
            step_fb = (qm.teacher_feedback or "").strip() or (qm.ai_feedback or "").strip()
        if not step_fb and can_reveal_key:
            if awarded is None:
                step_fb = "Submitted — awaiting teacher evaluation."
            elif is_correct:
                step_fb = "Full marks awarded."
            elif awarded == 0:
                step_fb = "No valid working or concept shown" if q.type != "MCQ" else f"Incorrect option selected. Expected {correct_ans}."
            else:
                step_fb = "Partial step credit awarded; review the missing CBSE steps below."

        suggestion = ""
        if can_reveal_key and str(q.type).upper() != "MCQ":
            suggestion = (
                (qm.improvement_suggestion or "").strip()
                if qm and getattr(qm, "improvement_suggestion", None)
                else ""
            ) or build_improvement_suggestion(q_dict, awarded, max_m, missing_steps)

        q_results.append(
            EvaluatedQuestionResultOut(
                question_id=q.id,
                question_text=q.prompt,
                subject=q.subject,
                topic=q.topic,
                question_type=q.type,
                student_answer=stu_ans,
                correct_answer=correct_ans,
                model_solution=model_sol,
                marking_scheme=scheme_lines,
                awarded_marks=round_half(awarded) if awarded is not None else None,
                max_marks=round_half(max_m),
                is_correct=is_correct,
                step_feedback=step_fb,
                improvement_suggestion=suggestion,
            )
        )

    if att.released or att.status in {"GRADED", "FINALIZED"} or att.eval_status == "UPDATED_FINALIZED":
        eval_stage = "FINALIZED"
    elif att.eval_status == "AI_EVALUATED":
        eval_stage = "AI_EVALUATED"
    else:
        eval_stage = "PENDING"

    return StudentAssessmentResultOut(
        attempt_id=att.id,
        paper_id=att.paper_id,
        paper_title=paper.title if paper else att.paper_id,
        subject=paper.subject if paper else "Mathematics",
        status=att.status,
        eval_status=eval_stage,
        released=bool(att.released),
        submitted_at=att.submitted_at or att.started_at,
        total_awarded=round_half(total_awarded),
        total_possible=round_half(total_possible),
        questions=q_results,
    )


@router.get("/assessments/{paper_id}/result", response_model=StudentAssessmentResultOut)
def get_assessment_result(
    paper_id: str,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    att = (
        db.query(Attempt)
        .filter(Attempt.paper_id == paper_id, Attempt.student_id == student.id)
        .order_by(Attempt.submitted_at.desc(), Attempt.started_at.desc())
        .first()
    )
    if not att:
        raise HTTPException(status_code=404, detail="No attempt found for this assessment")
    return _serialize_student_result(db, att)


@router.get("/attempts/{attempt_id}", response_model=StudentAssessmentResultOut)
def get_attempt_result(
    attempt_id: str,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    att = db.query(Attempt).filter(Attempt.id == attempt_id).first()
    if not att:
        raise HTTPException(status_code=404, detail="Attempt not found")
    if att.student_id != student.id:
        raise HTTPException(status_code=403, detail="Cannot access another student's attempt")
    return _serialize_student_result(db, att)
