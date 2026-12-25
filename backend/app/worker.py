import time
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models import Attempt, PaperQuestion, Question, SavedAnswer, QuestionMark
from app.redis_queue import get_expired_deadlines, acquire_attempt_lock, remove_deadline


def finalize_attempt_in_db(db: Session, attempt: Attempt) -> Attempt:
    if attempt.status != "IN_PROGRESS":
        return attempt

    paper_questions = (
        db.query(PaperQuestion)
        .filter(PaperQuestion.paper_id == attempt.paper_id)
        .order_by(PaperQuestion.order_index)
        .all()
    )
    saved_map = {
        sa.question_id: sa
        for sa in db.query(SavedAnswer).filter(SavedAnswer.attempt_id == attempt.id).all()
    }
    existing_marks = {
        qm.question_id
        for qm in db.query(QuestionMark).filter(QuestionMark.attempt_id == attempt.id).all()
    }

    has_written = False
    for pq in paper_questions:
        if pq.question_id in existing_marks:
            continue
        q: Question = pq.question
        eff_marks = float(pq.marks_override if getattr(pq, "marks_override", None) is not None else q.marks)
        saved = saved_map.get(q.id)
        ans_text = (saved.answer_text if saved else "").strip()

        if q.type == "MCQ":
            is_correct = ans_text.lower() == (q.answer_key or "").strip().lower()
            awarded = eff_marks if is_correct else 0.0
            db.add(
                QuestionMark(
                    attempt_id=attempt.id,
                    question_id=q.id,
                    max_marks=eff_marks,
                    awarded_marks=awarded,
                    status="AUTO_GRADED",
                )
            )
        else:
            has_written = True
            db.add(
                QuestionMark(
                    attempt_id=attempt.id,
                    question_id=q.id,
                    max_marks=eff_marks,
                    awarded_marks=None,
                    status="PENDING_TEACHER",
                )
            )

    attempt.status = "SUBMITTED"
    attempt.submitted_at = datetime.now(timezone.utc)
    if not has_written:
        attempt.status = "GRADED"
        attempt.eval_status = "UPDATED_FINALIZED"
        attempt.released = True
    elif attempt.eval_status not in {"AI_EVALUATED", "UPDATED_FINALIZED"}:
        attempt.eval_status = "PENDING_AI_EVAL"

    db.commit()
    db.refresh(attempt)
    remove_deadline(attempt.id)
    return attempt


def run_worker_once():
    expired_ids = get_expired_deadlines()
    if not expired_ids:
        return 0
    processed = 0
    db = SessionLocal()
    try:
        for attempt_id in expired_ids:
            with acquire_attempt_lock(attempt_id) as acquired:
                if not acquired:
                    continue
                attempt = db.query(Attempt).filter(Attempt.id == attempt_id).first()
                if attempt and attempt.status == "IN_PROGRESS":
                    finalize_attempt_in_db(db, attempt)
                    processed += 1
                else:
                    remove_deadline(attempt_id)
    finally:
        db.close()
    return processed


if __name__ == "__main__":
    print("MarkSense deadline worker started...")
    while True:
        run_worker_once()
        time.sleep(2)
