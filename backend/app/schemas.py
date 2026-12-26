from typing import List, Optional, Any
from datetime import datetime
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    login_id: Optional[str] = None
    username: Optional[str] = None
    password: str


class UserProfileOut(BaseModel):
    id: str
    login_id: str
    name: str
    role: str
    batch: Optional[str] = None
    subject: Optional[str] = None
    class_level: str = "Class 10"
    bank_access: bool = False
    active: bool = True


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserProfileOut


class CreateAccountRequest(BaseModel):
    name: str
    role: str
    batch: Optional[str] = "Batch A"
    subject: Optional[str] = "Mathematics & Science"
    login_id: str
    password: str


class UpdateCredentialsRequest(BaseModel):
    login_id: str
    password: str


class UpdatePasswordRequest(BaseModel):
    new_password: str = Field(min_length=4)


class QuestionCreate(BaseModel):
    subject: str
    chapter: str
    topic: str
    type: str
    marks: int = Field(ge=1, le=20)
    difficulty: str
    prompt: str
    options: Optional[List[str]] = None
    answer_key: str
    marking_scheme: List[dict] = []
    status: Optional[str] = "PENDING"
    source: Optional[str] = "manual"
    is_core_topic: Optional[bool] = False


class QuestionUpdate(BaseModel):
    marks: Optional[int] = Field(default=None, ge=1, le=20)
    marking_scheme: Optional[List[dict]] = None
    prompt: Optional[str] = None
    options: Optional[List[str]] = None
    answer_key: Optional[str] = None
    difficulty: Optional[str] = None
    type: Optional[str] = None
    status: Optional[str] = None
    source: Optional[str] = None
    is_core_topic: Optional[bool] = None


class ApproveAllQuestionsRequest(BaseModel):
    question_ids: Optional[List[str]] = None
    source: Optional[str] = None


class QuestionTeacherOut(BaseModel):
    id: str
    subject: str = "Mathematics"
    chapter: str = "General"
    topic: str = "General"
    type: str = "SHORT"
    marks: int = 1
    difficulty: str = "Medium"
    status: str = "PENDING"
    source: str = "manual"
    is_core_topic: bool = False
    prompt: str = ""
    options: Optional[List[str]] = None
    answer_key: str = ""
    marking_scheme: List[Any] = []


# Student-facing schemas intentionally OMIT answer_key and marking_scheme
class StudentQuestionOut(BaseModel):
    id: str
    subject: str
    chapter: str
    topic: str
    type: str
    marks: int
    difficulty: str
    prompt: str
    options: Optional[List[str]] = None


class StudentPaperOut(BaseModel):
    id: str
    title: str
    subject: str
    batch: str
    duration_minutes: int
    total_marks: int
    questions: List[StudentQuestionOut]
    attempt_status: str = "NOT_STARTED"
    can_attempt: bool = True
    is_previous_pending: bool = False
    attempt_id: Optional[str] = None


class StudentAttemptOut(BaseModel):
    id: str
    paper_id: str
    paper_title: Optional[str] = None
    subject: Optional[str] = None
    total_marks: Optional[int] = None
    student_id: str
    status: str
    eval_status: Optional[str] = None
    released: bool
    started_at: datetime
    deadline_at: datetime
    submitted_at: Optional[datetime] = None
    duration_minutes: int = 30
    remaining_seconds: Optional[int] = None


class SubmitAnswerItemIn(BaseModel):
    question_id: str
    answer_text: Optional[str] = ""
    selected_option: Optional[str] = None
    written_answer: Optional[str] = None
    flagged: bool = False


class SubmitAttemptPayloadIn(BaseModel):
    answers: Optional[List[SubmitAnswerItemIn]] = None


class BlueprintRulesIn(BaseModel):
    title: str = "Weekly Board Practice Test"
    subject: str = "Mathematics"
    target_total_marks: int = 20
    req_1m_mcq: int = 4
    req_2m_short: int = 4
    req_4m_long: int = 2
    core_weight_min: int = 35
    core_weight_max: int = 45
    duration_minutes: int = 30
    target_batch: str = "Both"


class BlueprintValidationOut(BaseModel):
    valid: bool
    total_marks: int
    target_total_marks: int
    core_weight_percent: int
    section_counts: dict
    errors: List[str]
    warnings: List[str]


class PaperValidateRequest(BaseModel):
    subject: str
    question_ids: List[str]
    question_marks_overrides: Optional[dict[str, int]] = None
    rules: Optional[BlueprintRulesIn] = None


class PaperPublishRequest(BaseModel):
    title: str = "Weekly Board Practice Test"
    subject: str
    batch: str = "Both"
    duration_minutes: int = 30
    question_ids: List[str]
    question_marks_overrides: Optional[dict[str, int]] = None
    rules: Optional[BlueprintRulesIn] = None


class AutosaveRequest(BaseModel):
    question_id: str
    answer_text: str = ""
    flagged: bool = False
    answer_version: int


class GradeQuestionRequest(BaseModel):
    question_id: str
    awarded_marks: float
    teacher_feedback: Optional[str] = None


class TopicNoteCreate(BaseModel):
    subject: str
    topic: str
    title: str
    key_concept: str
    formula_or_rule: str
    common_mistake_to_avoid: str


class StepBreakdownItem(BaseModel):
    step_label: str
    max_step_marks: float
    awarded_step_marks: float
    earned: bool
    note: str


class QuestionEvaluationOut(BaseModel):
    question_id: str
    section: str
    topic: str
    type: str
    max_marks: float
    prompt: str
    student_answer: str
    selected_option: Optional[str] = None
    written_answer: Optional[str] = None
    auto_score: Optional[float] = None
    answer_key: str
    marking_scheme: List[str]
    ai_suggested_marks: Optional[float] = None
    ai_confidence: Optional[int] = None
    ai_confidence_label: Optional[str] = None
    ai_step_breakdown: Optional[List[StepBreakdownItem]] = None
    ai_feedback: Optional[str] = None
    improvement_suggestion: Optional[str] = None
    awarded_marks: Optional[float] = None
    teacher_feedback: Optional[str] = None


class EvaluatedQuestionResultOut(BaseModel):
    question_id: str
    question_text: str
    subject: str
    topic: str
    question_type: str
    student_answer: str
    correct_answer: str = ""
    model_solution: str = ""
    marking_scheme: List[str] = []
    awarded_marks: Optional[float] = None
    max_marks: float
    is_correct: bool = False
    step_feedback: str = ""
    improvement_suggestion: str = ""


class StudentAssessmentResultOut(BaseModel):
    attempt_id: str
    paper_id: str
    paper_title: str
    subject: str
    status: str
    eval_status: str
    released: bool
    submitted_at: Optional[datetime] = None
    total_awarded: float
    total_possible: float
    questions: List[EvaluatedQuestionResultOut]


class StudentSubmissionEvalOut(BaseModel):
    attempt_id: str
    student_id: str
    student_name: str
    student_login_id: str
    batch: str
    paper_id: str
    paper_title: str
    subject: str
    total_marks: float = 0.0
    submitted_at: Optional[datetime] = None
    topic: str = ""
    question_prompt: str = ""
    max_marks: float = 0.0
    typed_answer: str = ""
    expected_answer: str = ""
    marking_scheme: List[str] = []
    ai_breakdown: Optional[List[StepBreakdownItem]] = None
    ai_suggested_marks: Optional[float] = None
    ai_feedback: Optional[str] = None
    missing_steps: List[str] = []
    mistakes: List[str] = []
    teacher_awarded: Optional[float] = None
    status: str  # "PENDING_AI_EVAL" | "AI_EVALUATED" | "UPDATED_FINALIZED"
    eval_status: str = "PENDING"  # "PENDING" | "AI_EVALUATED" | "FINALIZED"
    total_awarded: float
    total_possible: float
    questions: List[QuestionEvaluationOut]


class AiEvaluateRequestIn(BaseModel):
    question_id: Optional[str] = None


class MarkUpdateItemIn(BaseModel):
    question_id: str
    awarded_marks: float
    teacher_feedback: str = ""


class MarkUpdateRequestIn(BaseModel):
    updates: List[MarkUpdateItemIn]
