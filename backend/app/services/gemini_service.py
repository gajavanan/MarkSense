import json
import os
import time
from typing import Any, Dict, List, Optional

from app.ai_evaluator import (
    build_improvement_suggestion,
    confidence_label,
    evaluate_question_rubric,
    is_gibberish_answer,
    round_half,
)

PLACEHOLDER_KEY = "your_gemini_api_key_here"


def get_gemini_model() -> str:
    return (os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite").strip()


def get_gemini_api_key() -> str:
    return (os.getenv("GEMINI_API_KEY") or "").strip()


def is_gemini_configured() -> bool:
    key = get_gemini_api_key()
    return bool(key and key != PLACEHOLDER_KEY)


def get_genai_client():
    if not is_gemini_configured():
        return None
    from google import genai

    return genai.Client(api_key=get_gemini_api_key())


def _generate_json(contents: Any) -> Optional[Any]:
    client = get_genai_client()
    if client is None:
        return None
    from google.genai import types

    res = client.models.generate_content(
        model=get_gemini_model(),
        contents=contents,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.2,
        ),
    )
    text = (res.text or "").strip()
    if not text:
        return None
    return json.loads(text)


def _normalize_marks_and_type(raw_type: str, explicit_marks: Optional[int] = None) -> tuple[str, int]:
    t = str(raw_type or "SHORT").upper()
    if "MCQ" in t:
        norm_t, default_m = "MCQ", 1
    elif "10-MARK" in t:
        norm_t, default_m = "LONG", 10
    elif "5-MARK" in t:
        norm_t, default_m = "LONG", 5
    elif "LONG" in t or "4-MARK" in t:
        norm_t, default_m = "LONG", 4
    elif "3-MARK" in t:
        norm_t, default_m = "SHORT", 3
    elif "1-MARK" in t:
        norm_t, default_m = "SHORT", 1
    else:
        norm_t, default_m = "SHORT", 2

    if explicit_marks is not None:
        m = max(1, min(20, int(explicit_marks)))
        if m >= 4 and norm_t != "MCQ":
            norm_t = "LONG"
        return norm_t, m
    return norm_t, default_m


def _ensure_marking_scheme_sum(scheme: Any, marks: float) -> List[Dict[str, Any]]:
    steps: List[Dict[str, Any]] = []
    if isinstance(scheme, list):
        for idx, item in enumerate(scheme, start=1):
            if isinstance(item, dict):
                label = str(item.get("step") or item.get("criterion") or f"Step {idx}").strip()
                m = round_half(float(item.get("marks") or 0.0))
                steps.append({"step": label, "marks": m})
            elif isinstance(item, str) and item.strip():
                steps.append({"step": item.strip(), "marks": 0.0})

    if not steps:
        if marks <= 1:
            steps = [{"step": "Correct option selected", "marks": 1.0}]
        elif marks <= 2:
            steps = [
                {"step": "Formula / concept setup", "marks": 0.5},
                {"step": "Substitution & calculation", "marks": 1.0},
                {"step": "Final answer & SI units", "marks": 0.5},
            ]
        else:
            steps = [
                {"step": "Formula / theorem statement", "marks": 1.0},
                {"step": "Substitution & intermediate derivation", "marks": 2.0},
                {"step": "Final answer & units", "marks": 1.0},
            ]

    total = round_half(sum(s["marks"] for s in steps))
    if abs(total - marks) > 0.01:
        rem = round_half(marks)
        per = max(0.5, round_half(rem / len(steps)))
        for idx, s in enumerate(steps):
            if idx == len(steps) - 1:
                s["marks"] = max(0.0, round_half(rem))
            else:
                alloc = min(per, max(0.0, round_half(rem)))
                s["marks"] = alloc
                rem = round_half(rem - alloc)
    return steps


def _extract_pdf_text(file_bytes: bytes) -> str:
    try:
        import io
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(file_bytes))
        pages = [(page.extract_text() or "").strip() for page in reader.pages[:25]]
        return "\n\n".join(p for p in pages if p)[:15000]
    except Exception:
        return ""


def _parse_text_syllabus_fallback(syllabus_text: str, subject: str) -> List[Dict[str, Any]]:
    lines = [ln.strip(" \t•-*–—") for ln in (syllabus_text or "").splitlines() if ln.strip()]
    if not lines:
        return []
    chapters: List[Dict[str, Any]] = []
    cur: Optional[Dict[str, Any]] = None
    for idx, line in enumerate(lines, start=1):
        if ":" in line:
            head, tail = line.split(":", 1)
            topics = [t.strip(" ,;") for t in tail.replace(";", ",").split(",") if t.strip(" ,;")]
            if topics:
                chapters.append(
                    {
                        "id": f"CH_TXT_{len(chapters) + 1}",
                        "name": head.strip(),
                        "weightage_percent": 15,
                        "is_core": idx == 1,
                        "topics": topics,
                        "subtopics": [],
                    }
                )
                cur = None
                continue
        if len(line) < 60 and (line[0].isdigit() or line.lower().startswith("chapter") or line.lower().startswith("unit")):
            cur = {
                "id": f"CH_TXT_{len(chapters) + 1}",
                "name": line,
                "weightage_percent": 15,
                "is_core": len(chapters) == 0,
                "topics": [],
                "subtopics": [],
            }
            chapters.append(cur)
        elif cur is not None:
            cur["topics"].append(line)
        else:
            if not chapters:
                cur = {
                    "id": "CH_TXT_1",
                    "name": f"{subject} Extracted Syllabus",
                    "weightage_percent": 20,
                    "is_core": True,
                    "topics": [],
                    "subtopics": [],
                }
                chapters.append(cur)
            chapters[0]["topics"].append(line)
    return [c for c in chapters if c["topics"]]


def extract_syllabus_with_gemini(
    file_bytes: Optional[bytes],
    filename: str,
    mime_type: str,
    board: str,
    class_name: str,
    subject: str,
    academic_year: str,
    language: str = "English",
    syllabus_text: str = "",
) -> Dict[str, Any]:
    clean_text = (syllabus_text or "").strip()
    prompt = (
        f"Extract the structured {board} {class_name} {subject} syllabus for academic year {academic_year} "
        f"in {language} from the uploaded document ({filename}). Return ONLY valid JSON with keys: "
        '{"board": str, "class_name": str, "subject": str, "academic_year": str, "language": str, '
        '"chapters": [{"id": str, "name": str, "weightage_percent": int, "is_core": bool, '
        '"topics": [str], "subtopics": [str]}]}.'
    )

    if is_gemini_configured():
        try:
            from google.genai import types

            parts: List[Any] = [prompt]
            if clean_text:
                parts.append(f"Pasted Syllabus Text:\n{clean_text[:15000]}")
            if file_bytes:
                if mime_type == "application/pdf" or filename.lower().endswith(".pdf"):
                    pdf_text = _extract_pdf_text(file_bytes)
                    if pdf_text:
                        parts.append(f"Extracted PDF Text:\n{pdf_text}")
                    else:
                        parts.append(types.Part.from_bytes(data=file_bytes, mime_type="application/pdf"))
                elif mime_type in {"image/png", "image/jpeg", "image/jpg"}:
                    img_mime = "image/jpeg" if mime_type == "image/jpg" else mime_type
                    parts.append(types.Part.from_bytes(data=file_bytes, mime_type=img_mime))
                else:
                    text_excerpt = file_bytes.decode("utf-8", errors="ignore")[:12000]
                    parts.append(f"Document Text:\n{text_excerpt}")
            parsed = _generate_json(parts)
            if isinstance(parsed, dict) and parsed.get("chapters"):
                parsed["provider"] = "gemini"
                parsed.setdefault("language", language)
                return parsed
        except Exception as exc:
            print(f"[Gemini Syllabus Fallback] {type(exc).__name__}: {exc}")

    if clean_text:
        text_chapters = _parse_text_syllabus_fallback(clean_text, subject)
        if text_chapters:
            return {
                "board": board,
                "class_name": class_name,
                "subject": subject,
                "academic_year": academic_year,
                "provider": "fallback_text",
                "chapters": text_chapters,
            }

    # Fallback CBSE Class 10 deterministic syllabus
    math_chapters = [
        {"id": "CH_M1", "name": "1. Real Numbers", "weightage_percent": 10, "is_core": False, "topics": ["Fundamental Theorem of Arithmetic", "Irrational Numbers Proof"], "subtopics": ["HCF & LCM", "Prime Factorisation"]},
        {"id": "CH_M2", "name": "2. Polynomials", "weightage_percent": 10, "is_core": True, "topics": ["Zeroes of a Polynomial", "Relationship Between Zeroes and Coefficients"], "subtopics": ["Quadratic Polynomials"]},
        {"id": "CH_M3", "name": "3. Pair of Linear Equations", "weightage_percent": 15, "is_core": True, "topics": ["Substitution Method", "Elimination Method", "Word Problems"], "subtopics": ["Consistency Conditions"]},
        {"id": "CH_M4", "name": "4. Quadratic Equations", "weightage_percent": 18, "is_core": True, "topics": ["Factorisation (Splitting Middle Term)", "Quadratic Formula", "Nature of Roots"], "subtopics": ["Discriminant D = b^2 - 4ac"]},
        {"id": "CH_M5", "name": "5. Arithmetic Progressions", "weightage_percent": 14, "is_core": True, "topics": ["nth Term of an AP", "Sum of First n Terms"], "subtopics": ["Common Difference"]},
        {"id": "CH_M6", "name": "6. Triangles", "weightage_percent": 18, "is_core": False, "topics": ["Basic Proportionality Theorem (Thales)", "Similarity & Geometry"], "subtopics": ["AAA, SAS, SSS Criteria"]},
        {"id": "CH_M7", "name": "7. Coordinate Geometry", "weightage_percent": 15, "is_core": False, "topics": ["Distance Formula", "Section Formula"], "subtopics": ["Midpoint Formula"]},
    ]
    sci_chapters = [
        {"id": "CH_S1", "name": "1. Chemical Reactions and Equations", "weightage_percent": 16, "is_core": True, "topics": ["Balancing Chemical Equations", "Chemical Reactions & Equations", "Redox Reactions"], "subtopics": ["Combination & Decomposition"]},
        {"id": "CH_S2", "name": "2. Acids, Bases and Salts", "weightage_percent": 16, "is_core": True, "topics": ["Acids, Bases and Salts", "pH Scale & Importance", "Baking Soda & Plaster of Paris"], "subtopics": ["Neutralisation"]},
        {"id": "CH_S3", "name": "3. Metals and Non-metals", "weightage_percent": 14, "is_core": False, "topics": ["Reactivity Series", "Ionic Bond Formation", "Corrosion"], "subtopics": ["Roasting & Calcination"]},
        {"id": "CH_S4", "name": "4. Carbon and Its Compounds", "weightage_percent": 16, "is_core": False, "topics": ["Covalent Bonding", "Homologous Series", "Ethanol & Ethanoic Acid"], "subtopics": ["IUPAC Nomenclature"]},
        {"id": "CH_S5", "name": "5. Life Processes", "weightage_percent": 20, "is_core": True, "topics": ["Autotrophic & Heterotrophic Nutrition", "Human Respiratory System", "Excretion in Humans"], "subtopics": ["Nephron & Double Circulation"]},
        {"id": "CH_S6", "name": "6. Electricity", "weightage_percent": 18, "is_core": True, "topics": ["Ohm's Law & Resistance", "Series & Parallel Resistors", "Heating Effect & Electric Power"], "subtopics": ["Joule's Law H = I^2Rt"]},
    ]
    return {
        "board": board,
        "class_name": class_name,
        "subject": subject,
        "academic_year": academic_year,
        "provider": "fallback",
        "chapters": sci_chapters if subject == "Science" else math_chapters,
    }


def generate_questions_with_gemini(
    subject: str,
    chapter: str,
    topic: str,
    count: int = 3,
    difficulty: str = "Medium",
    question_types: Optional[List[str]] = None,
    marks: Optional[int] = None,
) -> List[Dict[str, Any]]:
    types_list = question_types or ["SHORT"]
    explicit_marks = max(1, min(20, int(marks))) if marks is not None else None
    marks_guidance = (
        f"Each generated question MUST carry EXACTLY {explicit_marks} marks, with depth, sub-parts, "
        f"and step-by-step marking_scheme matching a {explicit_marks}-mark CBSE board question."
        if explicit_marks is not None
        else "Match question depth and marking_scheme steps precisely to each question's marks (1, 2, 3, 4, 5, or 10 marks)."
    )
    prompt = (
        f"Generate {count} CBSE Class 10 {subject} questions for Chapter '{chapter}', Topic '{topic}', "
        f"Difficulty '{difficulty}', Question Types {types_list}. "
        f"RULES: MCQ must have 4 options ['(A) ...', '(B) ...', '(C) ...', '(D) ...']. {marks_guidance} "
        "Return ONLY a JSON array of objects with keys: "
        "subject, chapter, topic, type ('MCQ'|'SHORT'|'LONG'), marks (int 1-20), difficulty, "
        "prompt, options (list of 4 strings or null), answer_key, explanation, "
        "marking_scheme (list of {'step': str, 'marks': float} summing exactly to marks in 0.5 or 1.0 steps)."
    )

    if is_gemini_configured():
        try:
            parsed = _generate_json(prompt)
            if isinstance(parsed, list) and len(parsed) > 0:
                cleaned = []
                for idx, item in enumerate(parsed[:count]):
                    req_m = explicit_marks if explicit_marks is not None else (int(item["marks"]) if item.get("marks") else None)
                    norm_type, norm_marks = _normalize_marks_and_type(item.get("type") or types_list[idx % len(types_list)], req_m)
                    opts = item.get("options") if norm_type == "MCQ" else None
                    if norm_type == "MCQ" and (not isinstance(opts, list) or len(opts) != 4):
                        opts = ["(A) Option A", "(B) Option B", "(C) Option C", "(D) Option D"]
                    cleaned.append(
                        {
                            "id": f"AIQ-{int(time.time() * 1000) % 100000}-{idx + 1}",
                            "subject": subject,
                            "chapter": item.get("chapter") or chapter,
                            "topic": item.get("topic") or topic,
                            "type": norm_type,
                            "marks": norm_marks,
                            "difficulty": item.get("difficulty") or difficulty,
                            "prompt": str(item.get("prompt") or ""),
                            "options": opts,
                            "answer_key": str(item.get("answer_key") or ""),
                            "explanation": str(item.get("explanation") or ""),
                            "marking_scheme": _ensure_marking_scheme_sum(item.get("marking_scheme"), norm_marks),
                            "status": "PENDING",
                            "source": "ai_syllabus",
                            "provider": "gemini",
                        }
                    )
                return cleaned
        except Exception:
            pass

    # Deterministic CBSE Class 10 fallback
    out = []
    for idx in range(count):
        req_t = types_list[idx % len(types_list)]
        norm_type, norm_marks = _normalize_marks_and_type(req_t, explicit_marks)
        uid = f"AIQ-{int(time.time() * 1000) % 100000}-{idx + 1}"
        if norm_type == "MCQ":
            prompt_txt = (
                f"Which statement is correct regarding {topic} in CBSE Class 10 {subject}?"
                if subject == "Science"
                else f"For {topic} ({chapter}), if x^2 - 5x + 6 = 0, what are the roots?"
            )
            opts = ["(A) 2 and 3", "(B) -2 and -3", "(C) 1 and 6", "(D) -1 and 6"] if subject == "Mathematics" else ["(A) Correct scientific principle", "(B) Inverse relation", "(C) Zero state", "(D) None of these"]
            ans = opts[0]
        elif norm_type == "LONG":
            prompt_txt = (
                f"({norm_marks}-mark extended CBSE question) Derive and apply the key principles of {topic} ({chapter}) with a complete labelled numerical/case example and conclusion."
            )
            opts = None
            ans = f"Step-by-step derivation and final solved result with SI units for {topic} ({norm_marks}m)."
        else:
            prompt_txt = (
                f"Solve a standard CBSE {norm_marks}-mark problem on {topic} ({chapter}) showing formula and substitution."
            )
            opts = None
            ans = f"Formula applied and solved cleanly for {topic}."

        out.append(
            {
                "id": uid,
                "subject": subject,
                "chapter": chapter,
                "topic": topic,
                "type": norm_type,
                "marks": norm_marks,
                "difficulty": difficulty,
                "prompt": prompt_txt,
                "options": opts,
                "answer_key": ans,
                "explanation": f"Aligned to CBSE Class 10 {subject} blueprint ({norm_marks}m).",
                "marking_scheme": _ensure_marking_scheme_sum(None, norm_marks),
                "status": "PENDING",
                "source": "ai_syllabus",
                "provider": "fallback",
            }
        )
    return out


def generate_smart_paper_with_gemini(
    subject: str,
    total_marks: int = 20,
    req_1m: int = 4,
    req_2m: int = 4,
    req_4m: int = 2,
    core_weight_percent: int = 40,
    focus_chapters: Optional[List[str]] = None,
    long_marks: int = 4,
) -> Dict[str, Any]:
    eff_long_marks = max(1, min(20, int(long_marks or 4)))
    chapters = focus_chapters or (
        ["Quadratic Equations", "Arithmetic Progressions", "Triangles", "Coordinate Geometry"]
        if subject == "Mathematics"
        else ["Chemical Reactions & Equations", "Acids, Bases and Salts", "Life Processes", "Electricity"]
    )

    prompt = (
        f"Generate a CBSE Class 10 {subject} question paper worth {total_marks} marks "
        f"with EXACTLY {req_1m} 1-mark MCQs (4 options each), {req_2m} 2-mark SHORT questions, "
        f"and {req_4m} {eff_long_marks}-mark LONG questions. Target ~{core_weight_percent}% marks from core chapters: {chapters}. "
        'Return ONLY JSON: {"title": str, "subject": str, "total_marks": int, "questions": '
        '[{"id": str, "type": "MCQ"|"SHORT"|"LONG", "section": str, "marks": int, "chapter": str, '
        '"topic": str, "difficulty": "Easy"|"Medium"|"Hard", "prompt": str, "options": [str]|null, '
        '"answer_key": str, "explanation": str, "marking_scheme": [{"step": str, "marks": float}]}]}.'
    )

    if is_gemini_configured():
        try:
            parsed = _generate_json(prompt)
            if isinstance(parsed, dict) and isinstance(parsed.get("questions"), list) and len(parsed["questions"]) > 0:
                norm_qs = []
                for idx, q in enumerate(parsed["questions"], start=1):
                    nt_raw = str(q.get("type") or "SHORT").upper()
                    default_m = 1 if "MCQ" in nt_raw else (eff_long_marks if "LONG" in nt_raw else 2)
                    req_m = int(q["marks"]) if q.get("marks") else default_m
                    nt, nm = _normalize_marks_and_type(nt_raw, req_m)
                    sec = "Section A (MCQ)" if nt == "MCQ" else ("Section C (Long Answer)" if nt == "LONG" else "Section B (Short Answer)")
                    norm_qs.append(
                        {
                            "id": q.get("id") or f"SP-{nt}-{idx}",
                            "type": nt,
                            "section": sec,
                            "marks": nm,
                            "chapter": q.get("chapter") or chapters[idx % len(chapters)],
                            "topic": q.get("topic") or chapters[idx % len(chapters)],
                            "difficulty": q.get("difficulty") or "Medium",
                            "prompt": str(q.get("prompt") or ""),
                            "options": q.get("options") if nt == "MCQ" else None,
                            "answerKey": str(q.get("answer_key") or ""),
                            "explanation": str(q.get("explanation") or ""),
                            "markingScheme": _ensure_marking_scheme_sum(q.get("marking_scheme"), nm),
                        }
                    )
                return {
                    "title": parsed.get("title") or f"CBSE Class 10 {subject} — Smart Assessment",
                    "subject": subject,
                    "total_marks": sum(q["marks"] for q in norm_qs),
                    "provider": "gemini",
                    "questions": norm_qs,
                }
        except Exception:
            pass

    # Deterministic blueprint-compliant fallback
    questions = []
    for i in range(req_1m):
        ch = chapters[i % len(chapters)]
        q_item = generate_questions_with_gemini(subject, ch, ch, 1, "Easy" if i % 2 == 0 else "Medium", ["MCQ"], 1)[0]
        questions.append(
            {
                "id": f"SP-MCQ-{i + 1}",
                "type": "MCQ",
                "section": "Section A (MCQ)",
                "marks": 1,
                "chapter": ch,
                "topic": ch,
                "difficulty": q_item["difficulty"],
                "prompt": q_item["prompt"],
                "options": q_item["options"],
                "answerKey": q_item["answer_key"],
                "explanation": q_item["explanation"],
                "markingScheme": q_item["marking_scheme"],
            }
        )
    for i in range(req_2m):
        ch = chapters[(i + 1) % len(chapters)]
        q_item = generate_questions_with_gemini(subject, ch, ch, 1, "Medium", ["SHORT"], 2)[0]
        questions.append(
            {
                "id": f"SP-SA-{i + 1}",
                "type": "SHORT",
                "section": "Section B (Short Answer)",
                "marks": 2,
                "chapter": ch,
                "topic": ch,
                "difficulty": "Medium",
                "prompt": q_item["prompt"],
                "options": None,
                "answerKey": q_item["answer_key"],
                "explanation": q_item["explanation"],
                "markingScheme": q_item["marking_scheme"],
            }
        )
    for i in range(req_4m):
        ch = chapters[(i + 2) % len(chapters)]
        q_item = generate_questions_with_gemini(subject, ch, ch, 1, "Hard", ["LONG"], eff_long_marks)[0]
        questions.append(
            {
                "id": f"SP-LA-{i + 1}",
                "type": "LONG",
                "section": "Section C (Long Answer)",
                "marks": eff_long_marks,
                "chapter": ch,
                "topic": ch,
                "difficulty": "Hard",
                "prompt": q_item["prompt"],
                "options": None,
                "answerKey": q_item["answer_key"],
                "explanation": q_item["explanation"],
                "markingScheme": q_item["marking_scheme"],
            }
        )

    return {
        "title": f"CBSE Class 10 {subject} — Smart Assessment",
        "subject": subject,
        "total_marks": sum(q["marks"] for q in questions),
        "provider": "fallback",
        "questions": questions,
    }


def evaluate_submission_with_gemini(question: Dict[str, Any], student_answer: str) -> Dict[str, Any]:
    """
    Evaluates a student answer against answer_key & marking_scheme using Gemini when configured,
    enforcing 0.5-mark CBSE step increments and Human-in-the-Loop draft suggestions only.
    Falls back to deterministic rubric evaluation when offline or unconfigured.
    """
    max_marks = round_half(float(question.get("marks") or 1.0))
    q_type = str(question.get("type") or "SHORT").upper()

    # Enforce strict 0 marks for empty or gibberish written answers before hitting Gemini
    if q_type != "MCQ" and is_gibberish_answer(student_answer, question):
        return evaluate_question_rubric(question, student_answer)

    if is_gemini_configured():
        try:
            prompt = (
                "You are a strict CBSE Class 10 examiner. Evaluate the student's answer step-by-step "
                "against the answer_key and marking_scheme. Award partial credit strictly in 0.5-mark increments "
                f"(0.0, 0.5, 1.0, ..., {max_marks}). "
                "If the answer is empty, random letters, or non-mathematical/non-scientific gibberish (e.g. 'hvkhbkj'), "
                "STRICTLY assign 0.0 marks with ai_feedback='No valid working or concept shown' — never give 0.5 step credit. "
                "Never finalize marks; return draft evaluation JSON ONLY with keys: "
                '{"ai_suggested_marks": float, "ai_confidence": int (0-100), '
                '"ai_step_breakdown": [{"step_label": str, "max_step_marks": float, "awarded_step_marks": float, "earned": bool, "note": str}], '
                '"ai_feedback": str, '
                '"improvement_suggestion": str (concise CBSE board-exam advice on missing formulas, steps, units, and final presentation for SHORT/LONG questions)}. '
                f"Input: {json.dumps({'prompt': question.get('prompt'), 'type': question.get('type'), 'max_marks': max_marks, 'answer_key': question.get('answer_key'), 'marking_scheme': question.get('marking_scheme'), 'student_answer': student_answer})}"
            )
            parsed = _generate_json(prompt)
            if isinstance(parsed, dict) and "ai_suggested_marks" in parsed:
                suggested = max(0.0, min(max_marks, round_half(float(parsed["ai_suggested_marks"]))))
                conf = max(0, min(100, int(parsed.get("ai_confidence", 80))))
                breakdown = parsed.get("ai_step_breakdown") or []
                missing_steps = []
                for step in breakdown:
                    step["max_step_marks"] = round_half(float(step.get("max_step_marks", 0.5)))
                    step["awarded_step_marks"] = max(
                        0.0,
                        min(step["max_step_marks"], round_half(float(step.get("awarded_step_marks", 0.0)))),
                    )
                    step["earned"] = bool(step.get("earned", step["awarded_step_marks"] >= step["max_step_marks"]))
                    if not step["earned"]:
                        missing_steps.append(str(step.get("step_label") or ""))
                suggestion = str(parsed.get("improvement_suggestion") or "").strip()
                if q_type != "MCQ" and not suggestion:
                    suggestion = build_improvement_suggestion(question, suggested, max_marks, missing_steps)
                return {
                    "ai_suggested_marks": suggested,
                    "ai_confidence": conf,
                    "ai_confidence_label": confidence_label(conf),
                    "ai_step_breakdown": breakdown,
                    "ai_feedback": str(parsed.get("ai_feedback") or ""),
                    "improvement_suggestion": suggestion,
                }
        except Exception:
            pass

    return evaluate_question_rubric(question, student_answer)


def generate_teacher_insights_with_gemini(
    subject: str,
    batch_analytics_summary: Dict[str, Any],
) -> Dict[str, Any]:
    prompt = (
        f"Analyze these CBSE Class 10 {subject} smoothed topic mastery scores ((earned+2)/(possible+4)) "
        f"across Batch A and Batch B: {json.dumps(batch_analytics_summary)}. "
        'Return ONLY JSON with keys: {"headline_insight": str, "remediation_plans": [str], '
        '"common_misconceptions": [str], "next_class_drills": [str]}.'
    )

    if is_gemini_configured():
        try:
            parsed = _generate_json(prompt)
            if isinstance(parsed, dict) and parsed.get("headline_insight"):
                parsed["provider"] = "gemini"
                return parsed
        except Exception:
            pass

    return {
        "provider": "fallback",
        "headline_insight": "18 students across Batch A & B are struggling with Factorisation (40% smoothed mastery). Schedule a 20-minute splitting-the-middle-term drill.",
        "remediation_plans": [
            "Re-teach sign rules when solving factored linear terms (x - a)(x - b) = 0.",
            "Conduct a 5-question guided numerical clinic on Electricity Ohm's Law units.",
        ],
        "common_misconceptions": [
            "Sign inversion on final roots (writing x = -3 instead of x = 3).",
            "Omitting physical state symbols (s), (g), (aq) and SI units (ohm, J).",
        ],
        "next_class_drills": [
            "10-minute warm-up: 4 quadratic factorisation equations with negative middle terms.",
            "Peer-check rubric drill on 2-mark Chemical Reactions balancing.",
        ],
    }
