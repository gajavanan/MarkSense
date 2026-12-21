from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.db.database import Base


def utcnow():
    return datetime.now(timezone.utc)


# ==============================================================================
# Core MarkSense Domain Tables (Admin, Question Bank, Notes, Assessments, Attempts)
# ==============================================================================


class User(Base):
    __tablename__ = "users"

    id = Column(String(64), primary_key=True)
    name = Column(String(128), nullable=False)
    email = Column(String(160), unique=True, nullable=True, index=True)
    password_hash = Column(String(256), nullable=True)
    role = Column(String(32), nullable=False, index=True)  # ADMIN | TEACHER | STUDENT
    board = Column(String(32), nullable=False, default="CBSE")
    class_level = Column(String(32), nullable=False, default="Class 10")
    subject = Column(String(64), nullable=False, default="Mathematics & Science")
    batch = Column(String(64), nullable=True, index=True)
    question_bank_access = Column(Boolean, nullable=False, default=False)
    is_new_student = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String(64), primary_key=True)
    timestamp = Column(String(64), nullable=False)
    actor = Column(String(128), nullable=False)
    action = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Question(Base):
    __tablename__ = "questions"

    id = Column(String(64), primary_key=True)
    board = Column(String(32), nullable=False, default="CBSE")
    class_level = Column(String(32), nullable=False, default="Class 10")
    subject = Column(String(64), nullable=False, index=True)
    chapter = Column(String(128), nullable=False, index=True)
    topic = Column(String(128), nullable=False, index=True)
    type = Column(String(32), nullable=False)  # MCQ | SHORT | LONG
    marks = Column(Integer, nullable=False)
    difficulty = Column(String(32), nullable=False)  # Easy | Medium | Hard
    prompt = Column(Text, nullable=False)
    options_json = Column(JSON, nullable=False, default=list)
    answer_key = Column(Text, nullable=False)
    marking_scheme_json = Column(JSON, nullable=False, default=list)
    detailed_explanation = Column(Text, nullable=True)
    step_by_step_solution_json = Column(JSON, nullable=True)
    learning_outcome = Column(Text, nullable=True)
    source_reference = Column(String(255), nullable=True)
    status = Column(String(32), nullable=False, default="APPROVED", index=True)  # APPROVED | PENDING | REJECTED
    created_by = Column(String(64), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class TopicNote(Base):
    __tablename__ = "topic_notes"

    id = Column(String(64), primary_key=True)
    subject = Column(String(64), nullable=False, index=True)
    chapter = Column(String(128), nullable=False)
    topic = Column(String(128), nullable=False, index=True)
    author_name = Column(String(128), nullable=False)
    author_id = Column(String(64), ForeignKey("users.id"), nullable=True)
    title = Column(String(255), nullable=False)
    key_concept = Column(Text, nullable=False)
    formula_or_rule = Column(Text, nullable=False)
    common_mistake_to_avoid = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class Assessment(Base):
    __tablename__ = "assessments"

    id = Column(String(64), primary_key=True)
    batch = Column(String(64), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    subject = Column(String(64), nullable=False, index=True)
    duration_seconds = Column(Integer, nullable=False, default=1800)
    total_marks = Column(Integer, nullable=False, default=20)
    date = Column(String(32), nullable=True)
    is_active = Column(Boolean, nullable=False, default=False)
    is_completed = Column(Boolean, nullable=False, default=False)
    status = Column(String(32), nullable=False, default="PUBLISHED")  # DRAFT | APPROVED | PUBLISHED
    blueprint_json = Column(JSON, nullable=True)
    questions_json = Column(JSON, nullable=False, default=list)
    approved_by = Column(String(64), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class StudentAttempt(Base):
    __tablename__ = "student_attempts"

    id = Column(String(64), primary_key=True)
    assessment_id = Column(String(64), ForeignKey("assessments.id"), nullable=False, index=True)
    student_id = Column(String(64), ForeignKey("users.id"), nullable=False, index=True)
    batch = Column(String(64), nullable=False)
    status = Column(String(32), nullable=False, default="IN_PROGRESS")  # IN_PROGRESS | SUBMITTED | GRADED
    released = Column(Boolean, nullable=False, default=False)
    total_score = Column(Float, nullable=True)
    max_marks = Column(Integer, nullable=False, default=20)
    started_at = Column(DateTime(timezone=True), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    submitted_at = Column(String(64), nullable=True)
    answer_version = Column(Integer, nullable=False, default=0)
    answers_json = Column(JSON, nullable=False, default=dict)
    flagged_json = Column(JSON, nullable=False, default=dict)
    items_json = Column(JSON, nullable=False, default=list)  # Written + objective breakdown
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class StudentTopicHistory(Base):
    __tablename__ = "student_topic_history"

    id = Column(String(64), primary_key=True)
    student_id = Column(String(64), ForeignKey("users.id"), nullable=False, index=True)
    subject = Column(String(64), nullable=False)
    chapter = Column(String(128), nullable=False)
    topic = Column(String(128), nullable=False, index=True)
    earned = Column(Float, nullable=False, default=0)
    possible = Column(Float, nullable=False, default=0)
    graded_questions = Column(Integer, nullable=False, default=0)
    attempts = Column(Integer, nullable=False, default=0)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


# ==============================================================================
# 10 New AI Tables
# ==============================================================================


class SyllabusUpload(Base):
    __tablename__ = "syllabus_uploads"

    id = Column(String(64), primary_key=True)
    uploaded_by = Column(String(64), ForeignKey("users.id"), nullable=False, index=True)
    board = Column(String(32), nullable=False, default="CBSE")
    class_level = Column(String(32), nullable=False, default="Class 10")
    subject = Column(String(64), nullable=False)
    academic_year = Column(String(32), nullable=False, default="2026-2027")
    language = Column(String(32), nullable=False, default="English")
    original_filename = Column(String(255), nullable=False)
    file_type = Column(String(32), nullable=False)  # pdf | docx | jpg | png | txt
    file_size_bytes = Column(Integer, nullable=False)
    storage_path = Column(String(512), nullable=True)
    raw_extracted_text = Column(Text, nullable=True)
    status = Column(String(32), nullable=False, default="UPLOADED", index=True)  # UPLOADED | ANALYZING | ANALYZED | APPROVED | FAILED
    error_message = Column(Text, nullable=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    chapters = relationship("SyllabusChapter", back_populates="syllabus", cascade="all, delete-orphan")


class SyllabusChapter(Base):
    __tablename__ = "syllabus_chapters"

    id = Column(String(64), primary_key=True)
    syllabus_id = Column(String(64), ForeignKey("syllabus_uploads.id", ondelete="CASCADE"), nullable=False, index=True)
    chapter_number = Column(Integer, nullable=False, default=1)
    title = Column(String(255), nullable=False)
    summary = Column(Text, nullable=True)
    important_concepts_json = Column(JSON, nullable=False, default=list)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    syllabus = relationship("SyllabusUpload", back_populates="chapters")
    topics = relationship("SyllabusTopic", back_populates="chapter", cascade="all, delete-orphan")


class SyllabusTopic(Base):
    __tablename__ = "syllabus_topics"

    id = Column(String(64), primary_key=True)
    chapter_id = Column(String(64), ForeignKey("syllabus_chapters.id", ondelete="CASCADE"), nullable=False, index=True)
    syllabus_id = Column(String(64), ForeignKey("syllabus_uploads.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    subtopics_json = Column(JSON, nullable=False, default=list)
    important_concepts_json = Column(JSON, nullable=False, default=list)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    chapter = relationship("SyllabusChapter", back_populates="topics")
    learning_outcomes = relationship("LearningOutcome", back_populates="topic", cascade="all, delete-orphan")


class LearningOutcome(Base):
    __tablename__ = "learning_outcomes"

    id = Column(String(64), primary_key=True)
    syllabus_id = Column(String(64), ForeignKey("syllabus_uploads.id", ondelete="CASCADE"), nullable=False, index=True)
    chapter_id = Column(String(64), ForeignKey("syllabus_chapters.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_id = Column(String(64), ForeignKey("syllabus_topics.id", ondelete="CASCADE"), nullable=True, index=True)
    code = Column(String(64), nullable=True)
    description = Column(Text, nullable=False)
    bloom_level = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    topic = relationship("SyllabusTopic", back_populates="learning_outcomes")


class AIGenerationJob(Base):
    __tablename__ = "ai_generation_jobs"

    id = Column(String(64), primary_key=True)
    requested_by = Column(String(64), ForeignKey("users.id"), nullable=False, index=True)
    job_type = Column(String(64), nullable=False, index=True)  # SYLLABUS_ANALYSIS | QUESTION_GENERATION | PAPER_GENERATION | ANSWER_EVALUATION | LEARNING_RECOMMENDATION | CHAT
    syllabus_id = Column(String(64), ForeignKey("syllabus_uploads.id", ondelete="SET NULL"), nullable=True)
    request_hash = Column(String(128), nullable=True, index=True)
    provider = Column(String(32), nullable=False)
    model = Column(String(128), nullable=False)
    request_payload_json = Column(JSON, nullable=False, default=dict)
    status = Column(String(32), nullable=False, default="PENDING", index=True)  # PENDING | RUNNING | COMPLETED | FAILED
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, nullable=False, default=0)
    token_usage_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AIGeneratedQuestion(Base):
    __tablename__ = "ai_generated_questions"

    id = Column(String(64), primary_key=True)
    job_id = Column(String(64), ForeignKey("ai_generation_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    syllabus_id = Column(String(64), ForeignKey("syllabus_uploads.id", ondelete="SET NULL"), nullable=True, index=True)
    created_by = Column(String(64), ForeignKey("users.id"), nullable=False, index=True)
    board = Column(String(32), nullable=False, default="CBSE")
    class_level = Column(String(32), nullable=False, default="Class 10")
    subject = Column(String(64), nullable=False, index=True)
    chapter = Column(String(128), nullable=False)
    topic = Column(String(128), nullable=False)
    question_type = Column(String(64), nullable=False)  # MCQ | 1-mark | 2-mark | 3-mark | 4-mark | 5-mark | Application | Competency
    marks = Column(Integer, nullable=False)
    difficulty = Column(String(32), nullable=False)
    learning_outcome = Column(Text, nullable=False)
    source_reference = Column(String(255), nullable=False)
    prompt = Column(Text, nullable=False)
    options_json = Column(JSON, nullable=False, default=list)
    correct_answer = Column(Text, nullable=False)
    detailed_explanation = Column(Text, nullable=False)
    step_by_step_solution_json = Column(JSON, nullable=False, default=list)
    marking_scheme_json = Column(JSON, nullable=False, default=list)
    status = Column(String(32), nullable=False, default="PENDING", index=True)  # PENDING | APPROVED | REJECTED
    approved_question_id = Column(String(64), ForeignKey("questions.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class QuestionReview(Base):
    __tablename__ = "question_reviews"

    id = Column(String(64), primary_key=True)
    ai_question_id = Column(String(64), ForeignKey("ai_generated_questions.id", ondelete="CASCADE"), nullable=False, index=True)
    reviewer_id = Column(String(64), ForeignKey("users.id"), nullable=False)
    action = Column(String(32), nullable=False)  # APPROVED | EDITED | REJECTED | REGENERATED
    comments = Column(Text, nullable=True)
    edited_fields_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class AIEvaluationSuggestion(Base):
    __tablename__ = "ai_evaluation_suggestions"

    id = Column(String(64), primary_key=True)
    attempt_id = Column(String(64), ForeignKey("student_attempts.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id = Column(String(64), nullable=False)
    evaluated_by_job_id = Column(String(64), ForeignKey("ai_generation_jobs.id", ondelete="SET NULL"), nullable=True)
    student_id = Column(String(64), ForeignKey("users.id"), nullable=False, index=True)
    teacher_id = Column(String(64), ForeignKey("users.id"), nullable=True)
    submission_mode = Column(String(32), nullable=False, default="TYPED")  # TYPED | HANDWRITTEN_IMAGE | SCANNED_PDF
    extracted_ocr_text = Column(Text, nullable=True)
    attachment_path = Column(String(512), nullable=True)
    max_marks = Column(Integer, nullable=False)
    ai_suggested_marks = Column(Float, nullable=False)
    teacher_awarded_marks = Column(Float, nullable=True)
    correct_steps_json = Column(JSON, nullable=False, default=list)
    incorrect_steps_json = Column(JSON, nullable=False, default=list)
    missing_concepts_json = Column(JSON, nullable=False, default=list)
    step_breakdown_json = Column(JSON, nullable=False, default=list)
    feedback = Column(Text, nullable=False)
    deduction_reason = Column(Text, nullable=False)
    status = Column(String(32), nullable=False, default="SUGGESTED", index=True)  # SUGGESTED | FINALIZED
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class StudentLearningRecommendation(Base):
    __tablename__ = "student_learning_recommendations"

    id = Column(String(64), primary_key=True)
    student_id = Column(String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id = Column(String(64), ForeignKey("ai_generation_jobs.id", ondelete="SET NULL"), nullable=True)
    weak_topics_json = Column(JSON, nullable=False, default=list)
    strong_topics_json = Column(JSON, nullable=False, default=list)
    repeated_mistakes_json = Column(JSON, nullable=False, default=list)
    improving_topics_json = Column(JSON, nullable=False, default=list)
    revision_topics_json = Column(JSON, nullable=False, default=list)
    summary_recommendation = Column(Text, nullable=False)
    daily_revision_plan_json = Column(JSON, nullable=False, default=list)
    topic_explanations_json = Column(JSON, nullable=False, default=list)
    recommended_question_ids_json = Column(JSON, nullable=False, default=list)
    has_evidence = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AIChatHistory(Base):
    __tablename__ = "ai_chat_history"

    id = Column(String(64), primary_key=True)
    student_id = Column(String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id = Column(String(64), nullable=False, index=True)
    role = Column(String(16), nullable=False)  # user | assistant
    subject = Column(String(64), nullable=True)
    topic = Column(String(128), nullable=True)
    message = Column(Text, nullable=False)
    metadata_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
