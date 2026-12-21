import json
import os
import re
from typing import Any, Dict, List, Optional


def round_half(value: float) -> float:
    return round(float(value) * 2.0) / 2.0


def confidence_label(score: int) -> str:
    if score >= 85:
        return "High"
    if score >= 65:
        return "Medium"
    return "Low"


def _normalize_scheme_steps(marking_scheme: Any, max_marks: float) -> List[Dict[str, Any]]:
    raw = marking_scheme or []
    steps: List[Dict[str, Any]] = []

    if isinstance(raw, list):
        for idx, item in enumerate(raw, start=1):
            if isinstance(item, dict):
                label = str(item.get("step") or item.get("criterion") or f"Step {idx}").strip()
                m = float(item.get("marks") or 0.0)
                steps.append({"label": label, "marks": round_half(m)})
            elif isinstance(item, str) and item.strip():
                match = re.search(r"\((\d+(?:\.\d+)?)\s*m\)", item, re.I)
                m = float(match.group(1)) if match else 0.0
                steps.append({"label": item.strip(), "marks": round_half(m)})

    if not steps:
        if max_marks <= 1.0:
            steps = [{"label": "Correct option / final answer", "marks": round_half(max_marks)}]
        elif max_marks <= 2.0:
            steps = [
                {"label": "Formula / concept setup", "marks": 0.5},
                {"label": "Substitution & intermediate step", "marks": 1.0},
                {"label": "Final result & units", "marks": round_half(max(0.5, max_marks - 1.5))},
            ]
        else:
            unit = 0.5
            formula_m = 0.5
            final_m = 0.5
            mid_m = round_half(max(unit, max_marks - formula_m - final_m))
            steps = [
                {"label": "Formula / theorem statement", "marks": formula_m},
                {"label": "Substitution & derivation steps", "marks": round_half(mid_m / 2.0)},
                {"label": "Intermediate simplification", "marks": round_half(mid_m - round_half(mid_m / 2.0))},
                {"label": "Final answer & SI units", "marks": final_m},
            ]

    # Ensure step marks sum accurately to max_marks in 0.5 increments
    current_sum = sum(s["marks"] for s in steps)
    if current_sum <= 0 or abs(current_sum - max_marks) > 0.01:
        remaining = round_half(max_marks)
        per_step = max(0.5, round_half(remaining / len(steps)))
        for idx, s in enumerate(steps):
            if idx == len(steps) - 1:
                s["marks"] = max(0.0, round_half(remaining))
            else:
                alloc = min(per_step, max(0.0, round_half(remaining)))
                s["marks"] = alloc
                remaining = round_half(remaining - alloc)

    return steps


def _extract_keywords(text: str) -> List[str]:
    stop = {
        "the", "and", "for", "with", "that", "from", "into", "find", "show",
        "step", "final", "answer", "correct", "using", "option", "standard",
        "cbse", "class", "solution", "value", "values", "write", "given",
    }
    tokens = re.findall(r"[a-zA-Z0-9^=+\-/]+", (text or "").lower())
    return [t for t in tokens if len(t) >= 2 and t not in stop]


def _evaluate_deterministic(question: Dict[str, Any], student_answer: str) -> Dict[str, Any]:
    q_type = str(question.get("type") or "SHORT").upper()
    max_marks = round_half(float(question.get("marks") or 1.0))
    answer_key = str(question.get("answer_key") or "").strip()
    stu_ans = (student_answer or "").strip()
    steps = _normalize_scheme_steps(question.get("marking_scheme"), max_marks)

    if not stu_ans:
        breakdown = [
            {
                "step_label": s["label"],
                "max_step_marks": s["marks"],
                "awarded_step_marks": 0.0,
                "earned": False,
                "note": "No response provided for this step.",
            }
            for s in steps
        ]
        return {
            "ai_suggested_marks": 0.0,
            "ai_confidence": 96,
            "ai_confidence_label": "High",
            "ai_step_breakdown": breakdown,
            "ai_feedback": "Blank submission detected. Award 0 marks.",
        }

    # Objective MCQ exact / option-letter match
    if q_type == "MCQ":
        key_clean = answer_key.lower()
        stu_clean = stu_ans.lower()
        key_opt = re.search(r"\(?([a-d])\)?", key_clean)
        stu_opt = re.search(r"\(?([a-d])\)?", stu_clean)
        is_match = (stu_clean == key_clean) or (
            key_opt and stu_opt and key_opt.group(1) == stu_opt.group(1) and len(stu_clean) <= 16
        )
        awarded = max_marks if is_match else 0.0
        conf = 96 if is_match or len(stu_clean) <= 16 else 72
        return {
            "ai_suggested_marks": round_half(awarded),
            "ai_confidence": conf,
            "ai_confidence_label": confidence_label(conf),
            "ai_step_breakdown": [
                {
                    "step_label": steps[0]["label"],
                    "max_step_marks": max_marks,
                    "awarded_step_marks": round_half(awarded),
                    "earned": is_match,
                    "note": "Matches locked MCQ answer key." if is_match else f"Selected '{stu_ans}', expected '{answer_key}'.",
                }
            ],
            "ai_feedback": "Correct objective response." if is_match else "Incorrect MCQ option selected.",
        }

    # Subjective SHORT / LONG: 0.5-mark CBSE step rubric evaluation
    stu_low = stu_ans.lower()
    ans_keywords = set(_extract_keywords(answer_key))
    key_numbers = set(re.findall(r"-?\d+(?:\.\d+)?", answer_key))
    stu_numbers = set(re.findall(r"-?\d+(?:\.\d+)?", stu_ans))
    has_unit = bool(re.search(r"\b(cm|m|km|kg|g|ohm|v|a|j|w|s|hz|deg)\b|[Ω°]", stu_ans, re.I))
    key_has_unit = bool(re.search(r"\b(cm|m|km|kg|g|ohm|v|a|j|w|s|hz|deg)\b|[Ω°]", answer_key, re.I))
    has_equation = bool(re.search(r"=|->|=>|\+|\-|\*|/|x\^|²|√", stu_ans))

    breakdown: List[Dict[str, Any]] = []
    total_awarded = 0.0
    notes_missing: List[str] = []

    for idx, s in enumerate(steps):
        s_max = round_half(s["marks"])
        s_low = s["label"].lower()
        s_kw = set(_extract_keywords(s["label"]))
        kw_hits = len(s_kw & set(_extract_keywords(stu_ans)))
        kw_ratio = (kw_hits / max(1, len(s_kw))) if s_kw else 0.0

        is_final_step = idx == len(steps) - 1 or "final" in s_low or "unit" in s_low
        is_formula_step = idx == 0 or "formula" in s_low or "concept" in s_low or "state" in s_low or "theorem" in s_low

        awarded = 0.0
        note = ""

        if is_formula_step:
            if has_equation or kw_ratio >= 0.25 or len(stu_ans) >= 18:
                awarded = s_max
                note = "Formula / concept setup clearly identified."
            elif len(stu_ans) >= 8:
                awarded = round_half(min(s_max, max(0.5, s_max * 0.5)))
                note = "Partial setup shown; state the standard formula explicitly."
                notes_missing.append("explicit formula statement")
            else:
                awarded = 0.0
                note = "Missing formula / concept setup."
                notes_missing.append("formula setup")
        elif is_final_step:
            ans_kw_hit = len(ans_keywords & set(_extract_keywords(stu_ans))) > 0 if ans_keywords else False
            num_match = (len(key_numbers & stu_numbers) >= len(key_numbers)) if key_numbers else ans_kw_hit
            exact_key = answer_key.lower() in stu_low if answer_key else False
            if exact_key or (num_match and (not key_has_unit or has_unit)):
                awarded = s_max
                note = "Correct final answer and notation."
            elif num_match and key_has_unit and not has_unit:
                awarded = round_half(max(0.0, s_max - 0.5))
                note = "Correct numeric value, but missing final SI unit (-0.5m)."
                notes_missing.append("missing final SI unit")
            elif key_numbers and len(key_numbers & stu_numbers) > 0:
                awarded = round_half(min(s_max, 0.5)) if s_max >= 1.0 else 0.0
                note = "Partial match; check sign or final arithmetic error."
                notes_missing.append("sign / final calculation error")
            else:
                awarded = 0.0
                note = "Final result does not match expected key (sign / calculation error)."
                notes_missing.append("final answer mismatch")
        else:
            # Intermediate substitution / derivation step
            num_overlap = len(key_numbers & stu_numbers)
            if (has_equation and len(stu_ans) >= 24) or kw_ratio >= 0.35 or num_overlap >= 1:
                awarded = s_max
                note = "Substitution and intermediate working demonstrated."
            elif has_equation or len(stu_ans) >= 12:
                awarded = round_half(min(s_max, max(0.5, s_max * 0.5)))
                note = "Partial working shown; intermediate simplification incomplete."
                notes_missing.append("incomplete intermediate step")
            else:
                awarded = 0.0
                note = "Intermediate derivation steps missing."
                notes_missing.append("intermediate derivation")

        awarded = max(0.0, min(s_max, round_half(awarded)))
        total_awarded = round_half(total_awarded + awarded)
        breakdown.append(
            {
                "step_label": s["label"],
                "max_step_marks": s_max,
                "awarded_step_marks": awarded,
                "earned": awarded >= s_max and s_max > 0,
                "note": note,
            }
        )

    total_awarded = max(0.0, min(max_marks, round_half(total_awarded)))

    # Compute heuristic confidence
    if len(stu_ans) >= 30 and has_equation:
        conf = 89 if not notes_missing else 82
    elif len(stu_ans) >= 15:
        conf = 74
    else:
        conf = 58

    if notes_missing:
        feedback = (
            f"Suggested {total_awarded:g}/{max_marks:g} with CBSE step credit. "
            f"Check: {', '.join(dict.fromkeys(notes_missing))}."
        )
    else:
        feedback = f"All marking scheme steps satisfied ({total_awarded:g}/{max_marks:g})."

    return {
        "ai_suggested_marks": total_awarded,
        "ai_confidence": conf,
        "ai_confidence_label": confidence_label(conf),
        "ai_step_breakdown": breakdown,
        "ai_feedback": feedback,
    }


def _evaluate_with_openai(question: Dict[str, Any], student_answer: str, api_key: str) -> Optional[Dict[str, Any]]:
    try:
        import httpx

        max_marks = round_half(float(question.get("marks") or 1.0))
        system_prompt = (
            "You are a strict CBSE Class 10 examiner. Award marks strictly in 0.5-mark increments "
            "(0, 0.5, 1, 1.5, ..., max_marks). Never award above max_marks. "
            "Respond ONLY with valid JSON containing keys: "
            "ai_suggested_marks (number), ai_confidence (int 0-100), "
            "ai_step_breakdown (list of {step_label, max_step_marks, awarded_step_marks, earned, note}), "
            "ai_feedback (string)."
        )
        user_prompt = json.dumps(
            {
                "prompt": question.get("prompt"),
                "type": question.get("type"),
                "max_marks": max_marks,
                "answer_key": question.get("answer_key"),
                "marking_scheme": question.get("marking_scheme"),
                "student_answer": student_answer,
            }
        )
        res = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": "gpt-4o-mini",
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": 0.1,
            },
            timeout=15.0,
        )
        res.raise_for_status()
        parsed = json.loads(res.json()["choices"][0]["message"]["content"])
        suggested = max(0.0, min(max_marks, round_half(float(parsed.get("ai_suggested_marks", 0.0)))))
        conf = max(0, min(100, int(parsed.get("ai_confidence", 75))))
        return {
            "ai_suggested_marks": suggested,
            "ai_confidence": conf,
            "ai_confidence_label": confidence_label(conf),
            "ai_step_breakdown": parsed.get("ai_step_breakdown", []),
            "ai_feedback": str(parsed.get("ai_feedback", "")),
        }
    except Exception:
        return None


def evaluate_question_rubric(question: Dict[str, Any], student_answer: str) -> Dict[str, Any]:
    """
    Human-in-the-Loop CBSE step evaluator.
    Uses OpenAI gpt-4o-mini if OPENAI_API_KEY is configured, else runs deterministic local rubric evaluator.
    NEVER finalizes official marks or student analytics.
    """
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if api_key:
        ai_res = _evaluate_with_openai(question, student_answer, api_key)
        if ai_res is not None:
            return ai_res
    return _evaluate_deterministic(question, student_answer)
