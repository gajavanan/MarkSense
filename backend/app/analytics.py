from typing import List, Dict, Any, Optional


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


def validate_blueprint(questions: List[Any], rules: Optional[Any] = None) -> Dict[str, Any]:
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

    errors: List[str] = []
    warnings: List[str] = []

    unapproved = [q.id for q in questions if q.status != "APPROVED"]
    if unapproved:
        errors.append(f"Unapproved questions included: {', '.join(unapproved)}")

    total_marks = sum(q.marks for q in questions)
    target_total = r["target_total_marks"]
    if total_marks != target_total:
        errors.append(f"Total marks must be {target_total} (got {total_marks})")

    c_1m = sum(1 for q in questions if q.type == "MCQ" and q.marks == 1)
    c_2m = sum(1 for q in questions if q.type == "SHORT" and q.marks == 2)
    c_4m = sum(1 for q in questions if q.type == "LONG" and q.marks == 4)

    if c_1m != r["req_1m_mcq"]:
        errors.append(f"1m MCQ count must be {r['req_1m_mcq']} (got {c_1m})")
    if c_2m != r["req_2m_short"]:
        errors.append(f"2m SHORT count must be {r['req_2m_short']} (got {c_2m})")
    if c_4m != r["req_4m_long"]:
        errors.append(f"4m LONG count must be {r['req_4m_long']} (got {c_4m})")

    subject = r.get("subject") or (questions[0].subject if questions else "Mathematics")
    core_set = CORE_MATH_TOPICS if subject == "Mathematics" else CORE_SCI_TOPICS
    core_marks = sum(
        q.marks for q in questions if q.topic in core_set or "Algebra" in (q.chapter or "")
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
            ch = q.chapter or q.topic
            chapter_marks[ch] = chapter_marks.get(ch, 0) + q.marks
        for ch, m in chapter_marks.items():
            if (m / total_marks) > 0.50:
                warnings.append(
                    f"Single chapter '{ch}' accounts for {round((m / total_marks) * 100)}% (>50%) of total marks."
                )

        easy_count = sum(1 for q in questions if q.difficulty == "Easy")
        hard_marks = sum(q.marks for q in questions if q.difficulty == "Hard")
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
