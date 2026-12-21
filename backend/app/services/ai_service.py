import asyncio
import base64
import hashlib
import json
import uuid
from typing import Any, Dict, List, Optional, Tuple, Type

import httpx
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import AIGenerationJob

settings = get_settings()


class AICredentialsMissingError(Exception):
    """Raised when GEMINI_API_KEY / OPENAI_API_KEY is not configured in backend/.env."""


class AIServiceError(Exception):
    """Raised when the AI provider fails after retries or returns invalid output."""


class AIDuplicateJobError(Exception):
    """Raised when an identical active/recent generation job already exists."""


# ==============================================================================
# Structured Output Schemas (Validated against AI JSON responses)
# ==============================================================================


class ExtractedLearningOutcomeSchema(BaseModel):
    code: Optional[str] = None
    description: str
    bloom_level: Optional[str] = "Understand"


class ExtractedTopicSchema(BaseModel):
    title: str
    subtopics: List[str] = Field(default_factory=list)
    important_concepts: List[str] = Field(default_factory=list)
    learning_outcomes: List[ExtractedLearningOutcomeSchema] = Field(default_factory=list)


class ExtractedChapterSchema(BaseModel):
    chapter_number: int = 1
    title: str
    summary: str = ""
    important_concepts: List[str] = Field(default_factory=list)
    topics: List[ExtractedTopicSchema] = Field(default_factory=list)


class SyllabusAnalysisSchema(BaseModel):
    raw_ocr_text: Optional[str] = None
    chapters: List[ExtractedChapterSchema] = Field(default_factory=list)


class MarkingStepSchema(BaseModel):
    step: str
    marks: float


class GeneratedQuestionItemSchema(BaseModel):
    prompt: str
    options: List[str] = Field(default_factory=list)
    correct_answer: str
    detailed_explanation: str
    step_by_step_solution: List[str] = Field(default_factory=list)
    marking_scheme: List[MarkingStepSchema] = Field(default_factory=list)
    difficulty: str = "Medium"
    chapter: str
    topic: str
    question_type: str
    marks: int
    learning_outcome: str
    source_reference: str


class GeneratedQuestionsBatchSchema(BaseModel):
    questions: List[GeneratedQuestionItemSchema] = Field(default_factory=list)


class PaperSelectionSchema(BaseModel):
    selected_question_ids: List[str] = Field(default_factory=list)
    rationale: str = ""


class AnswerStepEvaluationSchema(BaseModel):
    step: str
    status: str  # "correct" | "incorrect" | "missing"
    max_marks: float
    suggested_marks: float
    comment: str


class AnswerEvaluationSchema(BaseModel):
    extracted_ocr_text: Optional[str] = None
    ai_suggested_marks: float
    correct_steps: List[str] = Field(default_factory=list)
    incorrect_steps: List[str] = Field(default_factory=list)
    missing_concepts: List[str] = Field(default_factory=list)
    step_breakdown: List[AnswerStepEvaluationSchema] = Field(default_factory=list)
    feedback: str
    deduction_reason: str


class PersonalizedLearningSchema(BaseModel):
    summary_recommendation: str
    repeated_mistakes: List[str] = Field(default_factory=list)
    daily_revision_plan: List[Dict[str, Any]] = Field(default_factory=list)
    topic_explanations: List[Dict[str, Any]] = Field(default_factory=list)


class TeacherInsightsSchema(BaseModel):
    executive_summary: str
    common_mistakes: List[str] = Field(default_factory=list)
    recommended_next_week_activities: List[str] = Field(default_factory=list)
    revision_topics: List[str] = Field(default_factory=list)


class DoubtChatSchema(BaseModel):
    reply: str
    step_by_step_points: List[str] = Field(default_factory=list)
    follow_up_practice_question: Optional[str] = None


# ==============================================================================
# Core Reusable AI Invocation Engine
# ==============================================================================


def compute_request_hash(job_type: str, payload: dict) -> str:
    canonical = json.dumps({"job_type": job_type, "payload": payload}, sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def ensure_ai_configured() -> Tuple[str, str, str]:
    provider = settings.AI_PROVIDER.strip().lower()
    if provider == "openai":
        key = settings.OPENAI_API_KEY.strip()
        if not key:
            raise AICredentialsMissingError(
                "OPENAI_API_KEY is not configured. Add OPENAI_API_KEY in backend/.env (or set AI_PROVIDER=gemini with GEMINI_API_KEY) and restart the backend."
            )
        return "openai", settings.OPENAI_MODEL, key

    key = settings.GEMINI_API_KEY.strip()
    if not key:
        raise AICredentialsMissingError(
            "GEMINI_API_KEY is not configured. Add GEMINI_API_KEY in backend/.env (or set AI_PROVIDER=openai with OPENAI_API_KEY) and restart the backend."
        )
    return "gemini", settings.GEMINI_MODEL, key


def _extract_json_text(raw_text: str) -> str:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return cleaned


async def _call_gemini(
    model: str,
    api_key: str,
    system_prompt: str,
    user_prompt: str,
    images: Optional[List[Tuple[str, bytes]]] = None,
    expect_json: bool = True,
) -> Tuple[str, Dict[str, Any]]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    parts: List[Dict[str, Any]] = [{"text": user_prompt[: settings.AI_MAX_INPUT_CHARS]}]
    for mime, img_bytes in images or []:
        parts.append(
            {
                "inline_data": {
                    "mime_type": mime,
                    "data": base64.b64encode(img_bytes).decode("ascii"),
                }
            }
        )

    body: Dict[str, Any] = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "temperature": 0.25,
        },
    }
    if expect_json:
        body["generationConfig"]["responseMimeType"] = "application/json"

    async with httpx.AsyncClient(timeout=settings.AI_REQUEST_TIMEOUT_SECONDS) as client:
        resp = await client.post(url, json=body)
        if resp.status_code >= 400:
            raise AIServiceError(f"Gemini API error ({resp.status_code}): {resp.text[:400]}")
        data = resp.json()

    candidates = data.get("candidates") or []
    if not candidates:
        raise AIServiceError("Gemini returned no candidates.")
    text_parts = candidates[0].get("content", {}).get("parts", [])
    text = "".join(p.get("text", "") for p in text_parts).strip()
    usage = data.get("usageMetadata") or {}
    return text, usage


async def _call_openai(
    model: str,
    api_key: str,
    system_prompt: str,
    user_prompt: str,
    images: Optional[List[Tuple[str, bytes]]] = None,
    expect_json: bool = True,
) -> Tuple[str, Dict[str, Any]]:
    url = "https://api.openai.com/v1/chat/completions"
    user_content: Any
    if images:
        content_blocks: List[Dict[str, Any]] = [
            {"type": "text", "text": user_prompt[: settings.AI_MAX_INPUT_CHARS]}
        ]
        for mime, img_bytes in images:
            b64 = base64.b64encode(img_bytes).decode("ascii")
            content_blocks.append(
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{mime};base64,{b64}"},
                }
            )
        user_content = content_blocks
    else:
        user_content = user_prompt[: settings.AI_MAX_INPUT_CHARS]

    body: Dict[str, Any] = {
        "model": model,
        "temperature": 0.25,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
    }
    if expect_json:
        body["response_format"] = {"type": "json_object"}

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    async with httpx.AsyncClient(timeout=settings.AI_REQUEST_TIMEOUT_SECONDS) as client:
        resp = await client.post(url, json=body, headers=headers)
        if resp.status_code >= 400:
            raise AIServiceError(f"OpenAI API error ({resp.status_code}): {resp.text[:400]}")
        data = resp.json()

    text = data["choices"][0]["message"]["content"].strip()
    usage = data.get("usage") or {}
    return text, usage


async def run_structured_ai_job(
    db: Session,
    *,
    user_id: str,
    job_type: str,
    system_prompt: str,
    user_prompt: str,
    response_schema: Type[BaseModel],
    request_payload: dict,
    syllabus_id: Optional[str] = None,
    images: Optional[List[Tuple[str, bytes]]] = None,
    deduplicate: bool = True,
    force_regenerate: bool = False,
) -> Tuple[BaseModel, AIGenerationJob]:
    """
    Executes an AI request with:
    - Credential verification (no silent fake fallback)
    - Duplicate request guard via request_hash
    - Automatic retry with exponential backoff
    - Strict Pydantic JSON validation
    - Full job audit persistence in ai_generation_jobs
    """
    req_hash = compute_request_hash(job_type, request_payload)

    if deduplicate and not force_regenerate:
        existing_running = (
            db.query(AIGenerationJob)
            .filter(
                AIGenerationJob.requested_by == user_id,
                AIGenerationJob.request_hash == req_hash,
                AIGenerationJob.status == "RUNNING",
            )
            .first()
        )
        if existing_running:
            raise AIDuplicateJobError(
                "An identical AI request is already running. Please wait for it to finish."
            )

    provider = settings.AI_PROVIDER.strip().lower()
    model = settings.OPENAI_MODEL if provider == "openai" else settings.GEMINI_MODEL

    job = AIGenerationJob(
        id=f"JOB_{uuid.uuid4().hex[:12].upper()}",
        requested_by=user_id,
        job_type=job_type,
        syllabus_id=syllabus_id,
        request_hash=req_hash,
        provider=provider,
        model=model,
        request_payload_json=request_payload,
        status="RUNNING",
        retry_count=0,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    try:
        provider, model, api_key = ensure_ai_configured()
    except AICredentialsMissingError as exc:
        job.status = "FAILED"
        job.error_message = str(exc)
        db.commit()
        raise

    last_error: Optional[Exception] = None
    for attempt in range(settings.AI_MAX_RETRIES):
        try:
            if provider == "openai":
                raw_text, usage = await _call_openai(
                    model, api_key, system_prompt, user_prompt, images=images, expect_json=True
                )
            else:
                raw_text, usage = await _call_gemini(
                    model, api_key, system_prompt, user_prompt, images=images, expect_json=True
                )

            json_str = _extract_json_text(raw_text)
            parsed = response_schema.model_validate_json(json_str)
            job.status = "COMPLETED"
            job.retry_count = attempt
            job.token_usage_json = usage
            db.commit()
            db.refresh(job)
            return parsed, job
        except Exception as exc:
            last_error = exc
            job.retry_count = attempt + 1
            db.commit()
            if attempt < settings.AI_MAX_RETRIES - 1:
                await asyncio.sleep(1.0 * (2**attempt))

    job.status = "FAILED"
    job.error_message = str(last_error)
    db.commit()
    raise AIServiceError(f"AI service failed after {settings.AI_MAX_RETRIES} attempts: {last_error}")
