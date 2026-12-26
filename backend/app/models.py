from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    String,
    Integer,
    Float,
    Boolean,
    DateTime,
    Text,
    ForeignKey,
    JSON,
)
from sqlalchemy.orm import relationship
from app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, index=True)
    login_id = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    name = Column(String, nullable=False)
    role = Column(String, nullable=False)  # 'admin' | 'teacher' | 'student'
    batch = Column(String, nullable=True)  # 'Batch A' | 'Batch B' | 'Both Batches' | 'All'
    subject = Column(String, nullable=True)
    class_level = Column(String, default="Class 10")
    bank_access = Column(Boolean, default=False)
    active = Column(Boolean, default=True)
    last_active_at = Column(DateTime(timezone=True), default=utcnow)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class Question(Base):
    __tablename__ = "questions"

    id = Column(String, primary_key=True, index=True)
    subject = Column(String, nullable=False, index=True)
    chapter = Column(String, nullable=False)
    topic = Column(String, nullable=False, index=True)
    type = Column(String, nullable=False)  # 'MCQ' | 'SHORT' | 'LONG'
    marks = Column(Integer, nullable=False)
    difficulty = Column(String, nullable=False)  # 'Easy' | 'Medium' | 'Hard'
    status = Column(String, default="PENDING", index=True)  # 'APPROVED' | 'PENDING'
    source = Column(String, default="manual", index=True)  # 'manual' | 'ai_syllabus'
    is_core_topic = Column(Boolean, default=False)
    prompt = Column(Text, nullable=False)
    options = Column(JSON, nullable=True)
    answer_key = Column(Text, nullable=False)
    marking_scheme = Column(JSON, nullable=False, default=list)
    author_id = Column(String, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class Blueprint(Base):
    __tablename__ = "blueprints"

    id = Column(String, primary_key=True, index=True)
    title = Column(String, nullable=False)
    subject = Column(String, nullable=False)
    total_marks = Column(Integer, default=20)
    mcq_count = Column(Integer, default=4)
    short_count = Column(Integer, default=4)
    long_count = Column(Integer, default=2)
    core_weight_percent = Column(Integer, default=40)


class PaperVersion(Base):
    __tablename__ = "paper_versions"

    id = Column(String, primary_key=True, index=True)
    title = Column(String, nullable=False)
    subject = Column(String, nullable=False)
    batch = Column(String, nullable=False, index=True)
    duration_minutes = Column(Integer, default=30)
    total_marks = Column(Integer, default=20)
    status = Column(String, default="PUBLISHED")
    is_active = Column(Boolean, default=True)
    is_completed_batch_test = Column(Boolean, default=False)
    published_by = Column(String, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    paper_questions = relationship("PaperQuestion", back_populates="paper", cascade="all, delete-orphan")


class PaperQuestion(Base):
    __tablename__ = "paper_questions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    paper_id = Column(String, ForeignKey("paper_versions.id"), nullable=False, index=True)
    question_id = Column(String, ForeignKey("questions.id"), nullable=False)
    order_index = Column(Integer, nullable=False)
    marks_override = Column(Integer, nullable=True)

    paper = relationship("PaperVersion", back_populates="paper_questions")
    question = relationship("Question")


class Attempt(Base):
    __tablename__ = "attempts"

    id = Column(String, primary_key=True, index=True)
    paper_id = Column(String, ForeignKey("paper_versions.id"), nullable=False, index=True)
    student_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    status = Column(String, default="IN_PROGRESS")  # 'IN_PROGRESS' | 'SUBMITTED' | 'GRADED'
    eval_status = Column(String, default="PENDING_AI_EVAL")  # 'PENDING_AI_EVAL' | 'AI_EVALUATED' | 'UPDATED_FINALIZED'
    released = Column(Boolean, default=False)
    started_at = Column(DateTime(timezone=True), default=utcnow)
    deadline_at = Column(DateTime(timezone=True), nullable=False)
    submitted_at = Column(DateTime(timezone=True), nullable=True)

    saved_answers = relationship("SavedAnswer", back_populates="attempt", cascade="all, delete-orphan")
    question_marks = relationship("QuestionMark", back_populates="attempt", cascade="all, delete-orphan")


class SavedAnswer(Base):
    __tablename__ = "saved_answers"

    id = Column(Integer, primary_key=True, autoincrement=True)
    attempt_id = Column(String, ForeignKey("attempts.id"), nullable=False, index=True)
    question_id = Column(String, ForeignKey("questions.id"), nullable=False)
    answer_text = Column(Text, default="")
    flagged = Column(Boolean, default=False)
    answer_version = Column(Integer, default=1)
    updated_at = Column(DateTime(timezone=True), default=utcnow)

    attempt = relationship("Attempt", back_populates="saved_answers")


class QuestionMark(Base):
    __tablename__ = "question_marks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    attempt_id = Column(String, ForeignKey("attempts.id"), nullable=False, index=True)
    question_id = Column(String, ForeignKey("questions.id"), nullable=False)
    max_marks = Column(Float, nullable=False)
    awarded_marks = Column(Float, nullable=True)
    status = Column(String, default="PENDING_TEACHER")  # 'AUTO_GRADED' | 'PENDING_TEACHER' | 'GRADED'
    teacher_feedback = Column(Text, nullable=True)
    ai_suggested_marks = Column(Float, nullable=True)
    ai_confidence = Column(Integer, nullable=True)
    ai_confidence_label = Column(String, nullable=True)
    ai_step_breakdown = Column(JSON, nullable=True)
    ai_feedback = Column(Text, nullable=True)
    improvement_suggestion = Column(Text, nullable=True)

    attempt = relationship("Attempt", back_populates="question_marks")
    question = relationship("Question")


class TopicNote(Base):
    __tablename__ = "topic_notes"

    id = Column(String, primary_key=True, index=True)
    subject = Column(String, nullable=False)
    topic = Column(String, nullable=False, index=True)
    title = Column(String, nullable=False)
    key_concept = Column(Text, nullable=False)
    formula_or_rule = Column(Text, nullable=False)
    common_mistake_to_avoid = Column(Text, nullable=False)
    author_id = Column(String, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String, primary_key=True, index=True)
    actor_id = Column(String, nullable=True)
    action = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)
