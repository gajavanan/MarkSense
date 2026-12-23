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
from app.schemas import (
    StudentQuestionOut,
    StudentPaperOut,
    StudentAttemptOut,
    AutosaveRequest,
)
from app.security import require_student
from app.redis_queue import schedule_deadline
from app.worker import finalize_attempt_in_db
from app.analytics import compute_topic_estimate, generate_practice_recommendations

router = APIRouter(prefix="/student", tags=["Student"])


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _serialize_student_papers(db: Session, batch: str):
    active_papers = (
        db.query(PaperVersion)
        .filter(
            PaperVersion.is_active == True,
            PaperVersion.batch.in_([batch, "Both"]),
        )
        .order_by(PaperVersion.created_at.desc())
        .all()
    )
    assigned_out = []
    for p in active_papers:
        pqs = (
            db.query(PaperQuestion)
            .filter(PaperQuestion.paper_id == p.id)
            .order_by(PaperQuestion.order_index)
            .all()
        )
        assigned_out.append(
            StudentPaperOut(
                id=p.id,
                title=p.title,
                subject=p.subject,
                batch=p.batch,
                duration_minutes=p.duration_minutes,
                total_marks=p.total_marks,
                questions=[
                    StudentQuestionOut(
                        id=pq.question.id,
                        subject=pq.question.subject,
                        chapter=pq.question.chapter,
                        topic=pq.question.topic,
                        type=pq.question.type,
                        marks=pq.question.marks,
                        difficulty=pq.question.difficulty,
                        prompt=pq.question.prompt,
                        options=pq.question.options,
                    )
                    for pq in pqs
                ],
            )
        )
    return assigned_out


@router.get("/assessments")
def student_assessments(
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    return _serialize_student_papers(db, student.batch)


@router.get("/dashboard")
def student_dashboard(
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    assigned_out = _serialize_student_papers(db, student.batch)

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


@router.post("/tests/{paper_id}/start", response_model=StudentAttemptOut)
def start_test(
    paper_id: str,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    paper = db.query(PaperVersion).filter(PaperVersion.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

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
        return StudentAttemptOut(
            id=existing.id,
            paper_id=existing.paper_id,
            student_id=existing.student_id,
            status=existing.status,
            released=existing.released,
            started_at=existing.started_at,
            deadline_at=existing.deadline_at,
            submitted_at=existing.submitted_at,
        )

    now = datetime.now(timezone.utc)
    duration_seconds = paper.duration_minutes * 60
    deadline = now + timedelta(seconds=duration_seconds)
    att = Attempt(
        id=f"ATT_{int(time.time() * 1000)}",
        paper_id=paper_id,
        student_id=student.id,
        status="IN_PROGRESS",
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
    )


@router.put("/attempts/{attempt_id}/autosave")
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


@router.post("/attempts/{attempt_id}/submit", response_model=StudentAttemptOut)
def submit_attempt(
    attempt_id: str,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    att = db.query(Attempt).filter(Attempt.id == attempt_id).first()
    if not att:
        raise HTTPException(status_code=404, detail="Attempt not found")
    if att.student_id != student.id:
        raise HTTPException(status_code=403, detail="Cannot submit another student's attempt")

    finalized = finalize_attempt_in_db(db, att)
    return StudentAttemptOut(
        id=finalized.id,
        paper_id=finalized.paper_id,
        student_id=finalized.student_id,
        status=finalized.status,
        released=finalized.released,
        started_at=finalized.started_at,
        deadline_at=finalized.deadline_at,
        submitted_at=finalized.submitted_at,
    )
