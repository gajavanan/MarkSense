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


NON_ANSWER_PHRASES = {
    "na", "n/a", "none", "nil", "null", "idk", "dont know", "don't know",
    "no idea", "nothing", "pass", "skip", "blank", "asdf", "qwerty", "test",
}


def is_gibberish_answer(student_answer: str, question: Optional[Dict[str, Any]] = None) -> bool:
    """Detect empty, placeholder, or random gibberish written answers that deserve 0 marks."""
    text = (student_answer or "").strip()
    if not text:
        return True

    low = text.lower()
    if low in NON_ANSWER_PHRASES:
        return True

    # Must contain at least one letter or digit
    if not re.search(r"[a-zA-Z0-9]", text):
        return True

    # Mathematical expressions, equations, or numeric calculations are valid attempts
    if re.search(r"\d", text) or re.search(r"=|->|=>|\+|\*|\^|²|³|√|Ω", text):
        return False

    q_meta = question or {}
    domain_text = f"{q_meta.get('prompt', '')} {q_meta.get('answer_key', '')} {q_meta.get('topic', '')}"
    domain_words = set(_extract_keywords(domain_text))
    tokens = [t for t in re.findall(r"[a-zA-Z]+", low) if len(t) >= 2]
    if not tokens:
        return True

    # Direct domain term match (e.g. "bpt", "redox", "ohm", "cartilage") is valid
    if any(t in domain_words for t in tokens):
        return False

    known_sci_math = {
        "ohm", "law", "volt", "amp", "watt", "joule", "acid", "base", "salt", "ph",
        "redox", "heat", "mass", "force", "lens", "mirror", "root", "roots", "zero",
        "zeroes", "factor", "ratio", "area", "angle", "sin", "cos", "tan", "sec",
        "cot", "lcm", "hcf", "sum", "term", "ap", "bpt", "thales", "iron", "water",
        "copper", "hydrogen", "oxygen", "blood", "heart", "xylem", "phloem", "nephron",
        "series", "parallel", "current", "voltage", "circuit", "concave", "convex",
        "real", "virtual", "inverted", "erect", "equal", "similar", "triangle",
        "equation", "formula", "step", "answer", "because", "therefore", "since",
    }
    if any(t in known_sci_math for t in tokens):
        return False

    def _looks_like_real_word(w: str) -> bool:
        if len(w) < 2:
            return False
        if not re.search(r"[aeiouy]", w):
            return False
        # Repeated single character runs like "aaaa" or "zzz"
        if re.search(r"(.)\1{2,}", w):
            return False
        # Long consonant clusters like "hvkhbkj" / "vkhbk"
        if re.search(r"[bcdfghjklmnpqrstvwxz]{4,}", w):
            return False
        # Very low vowel ratio in longer tokens (keyboard mash)
        vowels = sum(1 for ch in w if ch in "aeiouy")
        if len(w) >= 6 and (vowels / len(w)) < 0.2:
            return False
        return True

    meaningful_words = [t for t in tokens if _looks_like_real_word(t)]
    if len(meaningful_words) < 2:
        return True

    # Reject if most tokens look like random strings
    if (len(meaningful_words) / max(1, len(tokens))) < 0.5:
        return True

    return False


def format_model_solution(question: Dict[str, Any]) -> str:
    """Build a readable CBSE step-by-step solution string from marking_scheme and answer_key."""
    max_marks = round_half(float(question.get("marks") or 1.0))
    steps = _normalize_scheme_steps(question.get("marking_scheme"), max_marks)
    answer_key = str(question.get("answer_key") or "").strip()
    lines = [f"Step {i}: {s['label']} ({s['marks']:g}m)" for i, s in enumerate(steps, start=1)]
    if answer_key:
        lines.append(f"Final Answer: {answer_key}")
    return "\n".join(lines)


def build_improvement_suggestion(
    question: Dict[str, Any],
    awarded_marks: Optional[float] = None,
    max_marks: Optional[float] = None,
    missing_steps: Optional[List[str]] = None,
) -> str:
    """Generate concrete CBSE Class 10 board-exam improvement guidance for SHORT/LONG written answers."""
    q_type = str(question.get("type") or "SHORT").upper()
    if q_type == "MCQ":
        return ""

    max_m = round_half(float(max_marks if max_marks is not None else (question.get("marks") or 2.0)))
    awarded = round_half(float(awarded_marks)) if awarded_marks is not None else 0.0
    prompt_txt = str(question.get("prompt") or "")
    prompt_low = prompt_txt.lower()
    topic = str(question.get("topic") or "").strip()
    answer_key = str(question.get("answer_key") or "").strip()

    if awarded >= max_m and max_m > 0:
        return (
            f"Strong CBSE board response ({awarded:g}/{max_m:g}). Keep presenting the formula/theorem first, "
            "showing clean intermediate steps, and boxing the final answer with proper SI units."
        )

    steps = _normalize_scheme_steps(question.get("marking_scheme"), max_m)
    step_list = "; ".join(f"{s['label']} ({s['marks']:g}m)" for s in steps[:3])
    missing_part = ""
    if missing_steps:
        clean_missing = [str(m).strip() for m in missing_steps if str(m).strip()]
        if clean_missing:
            missing_part = f"Missing/weak areas: {', '.join(dict.fromkeys(clean_missing))}. "

    # Targeted guidance for common CBSE Class 10 topics
    if "lcm" in prompt_low or "hcf" in prompt_low:
        return (
            f"{missing_part}Write the formula LCM(a, b) = (a × b) / HCF(a, b) or show prime factorisation first, "
            f"substitute the given numbers clearly, and box the final answer ({answer_key or 'result'}) for full {max_m:g} marks."
        )
    if "factor" in topic.lower() or "quadratic" in topic.lower() or "x^2" in prompt_low or "x²" in prompt_low:
        return (
            f"{missing_part}Start by writing the standard form (ax² + bx + c = 0), show the middle-term split and grouping steps, "
            f"solve each linear factor carefully (check signs!), and clearly box both roots ({answer_key}) for full {max_m:g} marks."
        )
    if "electricity" in topic.lower() or "ohm" in prompt_low or "resistance" in prompt_low:
        return (
            f"{missing_part}List the given values with SI units, write the formula (e.g., V = IR / R = V/I / H = VIt), "
            f"show the substitution step, and state the final value with its SI unit ({answer_key}) for full {max_m:g} marks."
        )
    if "chemical" in topic.lower() or "balance" in prompt_low or "reaction" in topic.lower():
        return (
            f"{missing_part}Write the unbalanced skeleton equation first, balance atoms on both sides systematically, "
            f"and include physical state symbols (s), (l), (g), (aq) as in ({answer_key}) for full {max_m:g} marks."
        )
    if "triangle" in topic.lower() or "bpt" in prompt_low or "similarity" in topic.lower():
        return (
            f"{missing_part}State the theorem clearly (e.g., Basic Proportionality Theorem: AD/DB = AE/EC), "
            f"substitute all given lengths with units, and box the final result ({answer_key}) for full {max_m:g} marks."
        )
    if "arithmetic progression" in topic.lower() or " ap" in prompt_low:
        return (
            f"{missing_part}State a, d, and n first, write the formula (a_n = a + (n−1)d or S_n = n/2[2a + (n−1)d]), "
            f"show each substitution step, and clearly state the final answer ({answer_key}) for full {max_m:g} marks."
        )

    ans_hint = f" culminating in '{answer_key}'" if answer_key else ""
    return (
        f"{missing_part}Structure your answer around the CBSE rubric: {step_list}. "
        f"State the relevant formula/concept first, show intermediate working clearly, and box the final answer{ans_hint} "
        f"to earn full {max_m:g} marks."
    )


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
            "ai_feedback": "No valid working or concept shown",
            "improvement_suggestion": build_improvement_suggestion(
                question, 0.0, max_marks, ["complete response missing"]
            ),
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
            "improvement_suggestion": "",
        }

    # Reject gibberish / meaningless non-academic written answers with strict 0 marks
    if is_gibberish_answer(stu_ans, question):
        breakdown = [
            {
                "step_label": s["label"],
                "max_step_marks": s["marks"],
                "awarded_step_marks": 0.0,
                "earned": False,
                "note": "No valid working or concept shown.",
            }
            for s in steps
        ]
        return {
            "ai_suggested_marks": 0.0,
            "ai_confidence": 95,
            "ai_confidence_label": "High",
            "ai_step_breakdown": breakdown,
            "ai_feedback": "No valid working or concept shown",
            "improvement_suggestion": build_improvement_suggestion(
                question, 0.0, max_marks, ["valid formula/concept", "stepwise working", "final answer"]
            ),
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
        "improvement_suggestion": build_improvement_suggestion(
            question, total_awarded, max_marks, notes_missing
        ),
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
            "ai_feedback (string), improvement_suggestion (string for SHORT/LONG explaining missing CBSE steps, formula, and final answer tips). "
            "If the answer is blank, random characters, or gibberish (e.g. 'hvkhbkj'), award 0 marks with ai_feedback='No valid working or concept shown'."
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
            "improvement_suggestion": str(parsed.get("improvement_suggestion") or "").strip()
            or build_improvement_suggestion(question, suggested, max_marks),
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
