import json
from typing import List, Dict, Any, Optional
from sqlalchemy import func


def parse_options_list(raw_options: Any) -> List[str]:
    """Safely parse question options stored as a list, JSON string, or newline-delimited string."""
    if raw_options is None:
        return []
    if isinstance(raw_options, list):
        return [str(o).strip() for o in raw_options if o is not None and str(o).strip()]
    if isinstance(raw_options, str):
        txt = raw_options.strip()
        if not txt:
            return []
        try:
            parsed = json.loads(txt)
            if isinstance(parsed, list):
                return [str(o).strip() for o in parsed if o is not None and str(o).strip()]
        except Exception:
            pass
        return [line.strip() for line in txt.splitlines() if line.strip()]
    return []


def _has_option_prefix(opt: str) -> bool:
    s = opt.strip()
    return (
        len(s) >= 2
        and (
            (s.startswith("(") and len(s) >= 3 and s[1].upper() in "ABCD" and s[2] == ")")
            or (s[0].upper() in "ABCD" and s[1] in ").:")
        )
    )


def ensure_mcq_options(
    question_type: Optional[str],
    options: Any,
    correct_answer: Optional[str] = "",
) -> Optional[List[str]]:
    """Ensure every MCQ has 4 distinct non-empty options including correct_answer."""
    parsed = parse_options_list(options)
    if str(question_type or "").strip().upper() != "MCQ":
        return parsed if parsed else None

    deduped: List[str] = []
    seen_low = set()
    for o in parsed:
        low = o.lower()
        if low not in seen_low:
            seen_low.add(low)
            deduped.append(o)

    if len(deduped) >= 4:
        return deduped[:4]

    ans_clean = str(correct_answer or "").strip()
    if ans_clean and ans_clean.lower() not in seen_low:
        deduped.insert(0, ans_clean)
        seen_low.add(ans_clean.lower())

    # Build plausible distractors (numeric near-misses if numeric answer, else generic CBSE distractors)
    distractors: List[str] = []
    if ans_clean:
        import re

        m_num = re.fullmatch(r"[-+]?\d+(?:\.\d+)?", ans_clean.replace("(", "").replace(")", "").replace("A", "").replace("B", "").replace("C", "").replace("D", "").strip())
        if m_num:
            num = float(m_num.group(0))
            is_int = num.is_integer()
            for delta in (2, -2, 4, 1, -1, 5):
                cand = num + delta
                if is_int:
                    distractors.append(str(int(round(cand))))
                else:
                    distractors.append(f"{cand:.2f}".rstrip("0").rstrip("."))

    distractors.extend(
        [
            "Cannot be determined from the given data",
            "None of the above",
            "Both values are equal to zero",
            "Half of the correct value",
            "Twice the correct value",
        ]
    )

    for d in distractors:
        if len(deduped) >= 4:
            break
        if d.lower() not in seen_low:
            seen_low.add(d.lower())
            deduped.append(d)

    labels = ["(A)", "(B)", "(C)", "(D)"]
    if any(_has_option_prefix(o) for o in deduped):
        return deduped[:4]
    return [f"{labels[idx]} {opt}" for idx, opt in enumerate(deduped[:4])]


def _normalize_eval_stage(status: Optional[str], eval_status: Optional[str], released: bool) -> str:
    if released and status == "GRADED":
        return "FINALIZED"
    if eval_status == "UPDATED_FINALIZED":
        return "FINALIZED"
    if eval_status == "AI_EVALUATED":
        return "AI_EVALUATED"
    if status == "GRADED":
        return "FINALIZED"
    if status == "SUBMITTED":
        return "PENDING"
    if status == "IN_PROGRESS":
        return "IN_PROGRESS"
    return "NOT_STARTED"


def collect_unified_students(db: Any) -> List[Dict[str, Any]]:
    """Return every student in users merged with any student_id found in attempts, saved_answers, or question_marks.

    Deduplicated by student_id so no student with marks, attempts, or activity can be missing.
    """
    from app.models import User, Attempt, SavedAnswer, QuestionMark, Question

    users_all = db.query(User).all()
    users_by_id = {u.id: u for u in users_all}
    student_ids = {u.id for u in users_all if (u.role or "").lower() == "student"}

    # Merge any student_id referenced in attempts, saved_answers, or question_marks
    for (sid,) in db.query(Attempt.student_id).distinct().all():
        if sid:
            student_ids.add(sid)

    for (sid,) in (
        db.query(Attempt.student_id)
        .join(SavedAnswer, SavedAnswer.attempt_id == Attempt.id)
        .distinct()
        .all()
    ):
        if sid:
            student_ids.add(sid)

    for (sid,) in (
        db.query(Attempt.student_id)
        .join(QuestionMark, QuestionMark.attempt_id == Attempt.id)
        .distinct()
        .all()
    ):
        if sid:
            student_ids.add(sid)

    # Preload attempts, answer counts, and question marks keyed by attempt / student
    attempts = db.query(Attempt).order_by(Attempt.started_at.desc()).all()
    atts_by_student: Dict[str, List[Any]] = {}
    for a in attempts:
        atts_by_student.setdefault(a.student_id, []).append(a)

    ans_counts_by_att = {
        att_id: cnt
        for att_id, cnt in db.query(SavedAnswer.attempt_id, func.count(SavedAnswer.id))
        .group_by(SavedAnswer.attempt_id)
        .all()
    }

    qmarks_all = (
        db.query(QuestionMark, Question.subject, Question.topic)
        .outerjoin(Question, Question.id == QuestionMark.question_id)
        .all()
    )
    qmarks_by_att: Dict[str, List[tuple]] = {}
    for qm, subj, topic in qmarks_all:
        qmarks_by_att.setdefault(qm.attempt_id, []).append((qm, subj or "Mathematics", topic or "General"))

    unified: List[Dict[str, Any]] = []
    seen_ids = set()

    for sid in sorted(student_ids):
        if sid in seen_ids:
            continue
        seen_ids.add(sid)

        u = users_by_id.get(sid)
        stu_atts = atts_by_student.get(sid, [])

        # Choose most relevant attempt for evaluation (submitted/graded with activity first, else latest)
        eval_atts = [
            a
            for a in stu_atts
            if a.status in {"SUBMITTED", "GRADED"}
            or ans_counts_by_att.get(a.id, 0) > 0
            or len(qmarks_by_att.get(a.id, [])) > 0
        ]
        latest_att = eval_atts[0] if eval_atts else (stu_atts[0] if stu_atts else None)

        has_answers = any(ans_counts_by_att.get(a.id, 0) > 0 for a in stu_atts)
        has_marks = any(len(qmarks_by_att.get(a.id, [])) > 0 for a in stu_atts)
        completed_tests_count = sum(1 for a in stu_atts if a.status in {"SUBMITTED", "GRADED"})

        # Compute topic mastery from released/graded marks
        topic_agg: Dict[str, Dict[str, Any]] = {}
        for a in stu_atts:
            if not a.released:
                continue
            for qm, subj, topic in qmarks_by_att.get(a.id, []):
                if qm.status not in {"AUTO_GRADED", "GRADED"} or qm.awarded_marks is None:
                    continue
                if topic not in topic_agg:
                    topic_agg[topic] = {
                        "subject": subj,
                        "topic": topic,
                        "earned": 0.0,
                        "possible": 0.0,
                        "count": 0,
                    }
                topic_agg[topic]["earned"] += float(qm.awarded_marks or 0.0)
                topic_agg[topic]["possible"] += float(qm.max_marks or 0.0)
                topic_agg[topic]["count"] += 1

        topic_history: List[Dict[str, Any]] = []
        est_values: List[int] = []
        weakest_topic = "No evidence yet"
        weakest_pct: Optional[int] = None

        for t_name, v in topic_agg.items():
            est = compute_topic_estimate(v["earned"], v["possible"], v["count"])
            pct = est["estimate_percent"]
            topic_history.append(
                {
                    "subject": v["subject"],
                    "topic": t_name,
                    "earned": est["earned"],
                    "possible": est["possible"],
                    "gradedQuestions": est["graded_questions"],
                    "estimate_percent": pct,
                }
            )
            if pct is not None:
                est_values.append(pct)
                if weakest_pct is None or pct < weakest_pct:
                    weakest_pct = pct
                    weakest_topic = f"{t_name} ({pct}%)"

        avg_mastery = round(sum(est_values) / len(est_values)) if est_values else None
        latest_stage = (
            _normalize_eval_stage(latest_att.status, latest_att.eval_status, bool(latest_att.released))
            if latest_att
            else "NOT_STARTED"
        )

        if latest_stage == "FINALIZED":
            w13_status = "Graded & Released"
        elif latest_stage == "AI_EVALUATED":
            w13_status = "AI Evaluated (Pending Approval)"
        elif latest_stage == "PENDING":
            w13_status = "Submitted (Pending Written Marking)"
        elif latest_stage == "IN_PROGRESS":
            w13_status = "In Progress"
        else:
            w13_status = "Not Started"

        full_name = u.name if u else sid
        login_id = u.login_id if u else sid
        batch = (u.batch if u and u.batch else "Batch A")

        unified.append(
            {
                "id": sid,
                "student_id": sid,
                "name": full_name,
                "full_name": full_name,
                "login_id": login_id,
                "role": "student",
                "batch": batch,
                "subject": u.subject if u and u.subject else "Mathematics & Science",
                "class_level": u.class_level if u and u.class_level else "Class 10",
                "bank_access": bool(u.bank_access) if u else False,
                "active": bool(u.active) if u else True,
                "last_active_at": u.last_active_at if u else None,
                "is_new_student": len(est_values) == 0 and not has_marks,
                "has_activity": bool(stu_atts) or has_answers or has_marks,
                "has_marks": has_marks,
                "completed_tests_count": completed_tests_count,
                "latest_attempt_id": latest_att.id if latest_att else None,
                "latest_eval_status": latest_stage,
                "w13_status": w13_status,
                "avg_mastery_percent": avg_mastery,
                "weakest_topic": weakest_topic,
                "topic_history": topic_history,
            }
        )

    unified.sort(key=lambda r: (0 if r["batch"] == "Batch A" else 1 if r["batch"] == "Batch B" else 2, r["student_id"]))
    return unified


def compute_topic_estimate(earned: float, possible: float, graded_questions: int) -> Dict[str, Any]:
    if graded_questions <= 0 or possible <= 0:
        return {
            "estimate_percent": None,
            "label": "No evidence yet",
            "earned": 0.0,
            "possible": 0.0,
            "graded_questions": 0,
        }
    smoothed = round(((earned + 2.0) / (possible + 4.0)) * 100)
    return {
        "estimate_percent": smoothed,
        "label": f"{smoothed}%",
        "earned": round(earned, 2),
        "possible": round(possible, 2),
        "graded_questions": graded_questions,
    }


CORE_MATH_TOPICS = {
    "Polynomials",
    "Pair of Linear Equations",
    "Quadratic Equations",
    "Arithmetic Progressions",
    "Factorisation",
    "Real Numbers",
}

CORE_SCI_TOPICS = {
    "Chemical Reactions & Equations",
    "Chemical Reactions and Equations",
    "Acids, Bases and Salts",
    "Acids Bases & Salts",
    "Life Processes",
    "Electricity",
}


def validate_blueprint(
    questions: List[Any],
    rules: Optional[Any] = None,
    marks_overrides: Optional[Dict[str, int]] = None,
) -> Dict[str, Any]:
    if rules is None:
        r = {
            "subject": questions[0].subject if questions else "Mathematics",
            "target_total_marks": 20,
            "req_1m_mcq": 4,
            "req_2m_short": 4,
            "req_4m_long": 2,
            "core_weight_min": 35,
            "core_weight_max": 45,
        }
    elif isinstance(rules, dict):
        r = rules
    else:
        r = {
            "subject": rules.subject,
            "target_total_marks": rules.target_total_marks,
            "req_1m_mcq": rules.req_1m_mcq,
            "req_2m_short": rules.req_2m_short,
            "req_4m_long": rules.req_4m_long,
            "core_weight_min": rules.core_weight_min,
            "core_weight_max": rules.core_weight_max,
        }

    overrides = marks_overrides or {}

    def _eff_marks(q: Any) -> int:
        raw_ov = overrides.get(q.id, None)
        val = raw_ov if raw_ov is not None else getattr(q, "marks", None)
        try:
            return max(1, int(val)) if val is not None else 1
        except (TypeError, ValueError):
            return 1

    errors: List[str] = []
    warnings: List[str] = []

    unapproved = [q.id for q in questions if str(getattr(q, "status", None) or "PENDING").upper() != "APPROVED"]
    if unapproved:
        errors.append(f"Unapproved questions included: {', '.join(unapproved)}")

    total_marks = sum(_eff_marks(q) for q in questions)
    target_total = int(r.get("target_total_marks", 20) or 20)
    if total_marks != target_total:
        errors.append(f"Total marks must be {target_total} (got {total_marks})")

    # Count sections by question type so LONG questions can carry 4m, 5m, 10m, or custom marks
    c_1m = sum(1 for q in questions if str(getattr(q, "type", None) or "").upper() == "MCQ")
    c_2m = sum(1 for q in questions if str(getattr(q, "type", None) or "").upper() == "SHORT")
    c_4m = sum(1 for q in questions if str(getattr(q, "type", None) or "").upper() == "LONG")

    section_counts_match_standard = (
        c_1m == r["req_1m_mcq"] and c_2m == r["req_2m_short"] and c_4m == r["req_4m_long"]
    )
    if not section_counts_match_standard and total_marks != target_total:
        if c_1m != r["req_1m_mcq"]:
            errors.append(f"MCQ count must be {r['req_1m_mcq']} (got {c_1m})")
        if c_2m != r["req_2m_short"]:
            errors.append(f"SHORT count must be {r['req_2m_short']} (got {c_2m})")
        if c_4m != r["req_4m_long"]:
            errors.append(f"LONG count must be {r['req_4m_long']} (got {c_4m})")
    elif not section_counts_match_standard and total_marks == target_total:
        warnings.append(
            f"Custom mark distribution used ({c_1m} MCQ, {c_2m} SHORT, {c_4m} LONG = {total_marks}m)."
        )

    subject = r.get("subject") or (getattr(questions[0], "subject", "Mathematics") if questions else "Mathematics")
    core_set = CORE_MATH_TOPICS if subject == "Mathematics" else CORE_SCI_TOPICS
    core_marks = sum(
        _eff_marks(q)
        for q in questions
        if bool(getattr(q, "is_core_topic", False))
        or (getattr(q, "topic", None) or "") in core_set
        or "Algebra" in (getattr(q, "chapter", None) or "")
    )
    core_weight_percent = round((core_marks / total_marks) * 100) if total_marks > 0 else 0
    if core_weight_percent < r["core_weight_min"] or core_weight_percent > r["core_weight_max"]:
        errors.append(
            f"Core weight must be between {r['core_weight_min']}% and {r['core_weight_max']}% "
            f"(got {core_weight_percent}%)"
        )

    # Soft Quality Warnings (non-blocking)
    if total_marks > 0:
        chapter_marks: Dict[str, int] = {}
        for q in questions:
            ch = getattr(q, "chapter", None) or getattr(q, "topic", None) or "General"
            chapter_marks[ch] = chapter_marks.get(ch, 0) + _eff_marks(q)
        for ch, m in chapter_marks.items():
            if (m / total_marks) > 0.50:
                warnings.append(
                    f"Single chapter '{ch}' accounts for {round((m / total_marks) * 100)}% (>50%) of total marks."
                )

        easy_count = sum(1 for q in questions if (getattr(q, "difficulty", None) or "") == "Easy")
        hard_marks = sum(_eff_marks(q) for q in questions if (getattr(q, "difficulty", None) or "") == "Hard")
        if easy_count == 0:
            warnings.append("Difficulty imbalance: 0 Easy questions selected.")
        if (hard_marks / total_marks) > 0.60:
            warnings.append(
                f"Difficulty imbalance: Hard questions exceed 60% of total marks ({round((hard_marks / total_marks) * 100)}%)."
            )

    return {
        "valid": len(errors) == 0,
        "total_marks": total_marks,
        "target_total_marks": target_total,
        "core_weight_percent": core_weight_percent,
        "section_counts": {"1m": c_1m, "2m": c_2m, "4m": c_4m},
        "errors": errors,
        "warnings": warnings,
    }


def generate_practice_recommendations(
    topic_estimates: List[Dict[str, Any]],
    approved_questions: List[Any],
    topic_notes: List[Any],
    recent_question_ids: Optional[List[str]] = None,
    limit: int = 8,
) -> List[Dict[str, Any]]:
    recent_set = set(recent_question_ids or [])
    notes_by_topic = {n.topic: n for n in topic_notes}
    available = [q for q in approved_questions if q.id not in recent_set] or list(approved_questions)

    graded_topics = [t for t in topic_estimates if t.get("estimate_percent") is not None]
    if not graded_topics:
        recs = []
        for q in available[:limit]:
            note = notes_by_topic.get(q.topic)
            recs.append(
                {
                    "question_id": q.id,
                    "subject": q.subject,
                    "topic": q.topic,
                    "difficulty": q.difficulty,
                    "marks": q.marks,
                    "prompt": q.prompt,
                    "reason": "Syllabus-order starter practice (no graded evidence yet).",
                    "teacher_note": note.title if note else None,
                }
            )
        return recs

    sorted_topics = sorted(graded_topics, key=lambda x: x["estimate_percent"])
    recs = []
    used_ids = set()

    # Alternate across weakest topics
    round_idx = 0
    while len(recs) < limit and round_idx < 10:
        added_in_round = False
        for t in sorted_topics:
            if len(recs) >= limit:
                break
            topic_name = t["topic"]
            est = t["estimate_percent"]
            candidates = [
                q for q in available if q.topic == topic_name and q.id not in used_ids
            ]
            if not candidates:
                continue
            if est < 60:
                easy_first = [q for q in candidates if q.difficulty == "Easy"]
                chosen = easy_first[0] if easy_first else candidates[0]
            else:
                chosen = candidates[0]

            used_ids.add(chosen.id)
            added_in_round = True
            note = notes_by_topic.get(topic_name)
            recs.append(
                {
                    "question_id": chosen.id,
                    "subject": chosen.subject,
                    "topic": chosen.topic,
                    "difficulty": chosen.difficulty,
                    "marks": chosen.marks,
                    "prompt": chosen.prompt,
                    "reason": f"Recommended because your smoothed mastery in {topic_name} is {est}%.",
                    "teacher_note": note.title if note else None,
                }
            )
        if not added_in_round:
            break
        round_idx += 1

    return recs
