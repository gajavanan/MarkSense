import time
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User, Question, PaperVersion, TopicNote, Attempt, AuditLog
from app.schemas import (
    CreateAccountRequest,
    UpdateCredentialsRequest,
    UpdatePasswordRequest,
    UserProfileOut,
)
from app.security import require_admin, hash_password

router = APIRouter(prefix="/admin", tags=["Admin"])


def _log_audit(db: Session, actor_id: str, action: str):
    db.add(AuditLog(id=f"LOG_{int(time.time() * 1000)}", actor_id=actor_id, action=action))


@router.get("/activity")
def get_admin_activity(
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    teachers = db.query(User).filter(User.role == "teacher").all()
    students = db.query(User).filter(User.role == "student").all()
    approved_q = db.query(Question).filter(Question.status == "APPROVED").count()
    pending_q = db.query(Question).filter(Question.status == "PENDING").count()
    notes_count = db.query(TopicNote).count()
    completed_tests = db.query(PaperVersion).filter(PaperVersion.is_completed_batch_test == True).count()

    teacher_summaries = []
    for t in teachers:
        q_app = db.query(Question).filter(Question.author_id == t.id, Question.status == "APPROVED").count()
        q_pen = db.query(Question).filter(Question.author_id == t.id, Question.status == "PENDING").count()
        papers = db.query(PaperVersion).filter(PaperVersion.published_by == t.id).count()
        notes = db.query(TopicNote).filter(TopicNote.author_id == t.id).count()
        teacher_summaries.append(
            {
                "id": t.id,
                "name": t.name,
                "login_id": t.login_id,
                "subject": t.subject,
                "last_active_at": t.last_active_at,
                "approved_questions": q_app,
                "pending_questions": q_pen,
                "papers_published": papers,
                "topic_notes_authored": notes,
            }
        )

    student_rows = []
    for s in students:
        att = db.query(Attempt).filter(Attempt.student_id == s.id).order_by(Attempt.started_at.desc()).first()
        w13_status = att.status if att else "Not Started"
        student_rows.append(
            {
                "id": s.id,
                "name": s.name,
                "login_id": s.login_id,
                "batch": s.batch,
                "last_active_at": s.last_active_at,
                "w13_status": w13_status,
            }
        )

    return {
        "kpis": {
            "active_teachers": len(teachers),
            "enrolled_students": len(students),
            "approved_questions": approved_q,
            "pending_questions": pending_q,
            "topic_notes": notes_count,
            "completed_batch_tests": completed_tests,
        },
        "teachers": teacher_summaries,
        "students": student_rows,
    }


@router.get("/accounts")
def list_accounts(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    users = db.query(User).filter(User.role != "admin").all()
    return [
        UserProfileOut(
            id=u.id,
            login_id=u.login_id,
            name=u.name,
            role=u.role,
            batch=u.batch,
            subject=u.subject,
            class_level=u.class_level,
            bank_access=u.bank_access,
            active=u.active,
        )
        for u in users
    ]


@router.post("/accounts", response_model=UserProfileOut)
def create_account(
    payload: CreateAccountRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    clean_id = payload.login_id.strip()
    if db.query(User).filter(func.lower(User.login_id) == clean_id.lower()).first():
        raise HTTPException(status_code=409, detail=f"Login ID '{clean_id}' already exists")

    norm_role = payload.role.lower()
    new_user = User(
        id=clean_id,
        login_id=clean_id,
        password_hash=hash_password(payload.password),
        name=payload.name.strip(),
        role=norm_role,
        batch="Both Batches" if norm_role == "teacher" else (payload.batch or "Batch A"),
        subject=payload.subject or "Mathematics & Science",
        class_level="Class 10",
        bank_access=(norm_role == "teacher"),
        active=True,
    )
    db.add(new_user)
    _log_audit(db, admin.id, f"Provisioned {norm_role.upper()} account '{new_user.name}' ({new_user.login_id}).")
    db.commit()
    db.refresh(new_user)
    return UserProfileOut(
        id=new_user.id,
        login_id=new_user.login_id,
        name=new_user.name,
        role=new_user.role,
        batch=new_user.batch,
        subject=new_user.subject,
        class_level=new_user.class_level,
        bank_access=new_user.bank_access,
        active=new_user.active,
    )


@router.patch("/accounts/{user_id}/credentials")
def update_account_credentials(
    user_id: str,
    payload: UpdateCredentialsRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    clean_id = payload.login_id.strip()
    conflict = db.query(User).filter(User.id != user_id, func.lower(User.login_id) == clean_id.lower()).first()
    if conflict:
        raise HTTPException(status_code=409, detail="Login ID already in use")
    user.login_id = clean_id
    user.password_hash = hash_password(payload.password)
    _log_audit(db, admin.id, f"Updated credentials for {user.name} ({user.login_id}).")
    db.commit()
    return {"ok": True, "login_id": user.login_id}


@router.patch("/accounts/{user_id}/status")
def toggle_account_status(
    user_id: str,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.active = not user.active
    _log_audit(db, admin.id, f"{'Activated' if user.active else 'Suspended'} {user.name} ({user.login_id}).")
    db.commit()
    return {"ok": True, "active": user.active}


@router.patch("/accounts/{user_id}/bank-access")
def toggle_bank_access(
    user_id: str,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.bank_access = not user.bank_access
    _log_audit(db, admin.id, f"{'Granted' if user.bank_access else 'Revoked'} Question Bank access for {user.name}.")
    db.commit()
    return {"ok": True, "bank_access": user.bank_access}


@router.patch("/password")
def update_admin_password(
    payload: UpdatePasswordRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    admin.password_hash = hash_password(payload.new_password)
    _log_audit(db, admin.id, "Updated Master Admin password.")
    db.commit()
    return {"ok": True}


@router.get("/audit-logs")
def get_audit_logs(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(50).all()
    return [{"id": l.id, "action": l.action, "created_at": l.created_at} for l in logs]
