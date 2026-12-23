from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session
from app.models import (
    User,
    Question,
    Blueprint,
    PaperVersion,
    PaperQuestion,
    Attempt,
    SavedAnswer,
    QuestionMark,
    TopicNote,
    AuditLog,
)
from app.security import hash_password


def _name_prefixes(full_name: str):
    first = (full_name or "User").strip().split()[0]
    padded = first.ljust(4, "x")
    prefix4 = padded[0].upper() + padded[1:4].lower()
    pass_prefix = padded[:2].upper() + padded[2:4].lower()
    return prefix4, pass_prefix


BATCH_A_NAMES = [
    "Aarav Sharma", "Vihaan Verma", "Aditya Patel", "Rohan Gupta", "Ishaan Nair",
    "Arjun Reddy", "Kabir Malhotra", "Siddharth Joshi", "Pranav Kulkarni", "Nikhil Deshmukh",
    "Ananya Singh", "Saanvi Agarwal", "Meera Krishnan", "Tanvi Bansal", "Riya Kapoor",
    "Neha Choudhary", "Pooja Mishra", "Shreya Saxena", "Aditi Rao", "Divya Menon",
    "Karan Bhatia", "Varun Khanna", "Harshvardhan Jain", "Devansh Mehta", "Yashwant Tiwari",
    "Nandini Pillai", "Lakshmi Subramanian", "Swati Gokhale", "Kavya Narayanan", "Tanya Sengupta",
]

BATCH_B_NAMES = [
    "Diya Menon", "Sneha Iyer", "Aryan Nair", "Ritvik Sharma", "Kunal Joshi",
    "Manav Kulkarni", "Omkar Deshpande", "tejaswini Rao", "Bhavna Patel", "Charvi Gupta",
    "Darshan Verma", "Esha Singh", "Farhan Khan", "Gaurav Mehta", "Hitesh Bansal",
    "Ishaani Kapoor", "Jatin Malhotra", "Kritika Agarwal", "Lakshay Jain", "Mihir Tiwari",
    "Nisha Choudhary", "Ojasvi Pillai", "Piyush Saxena", "Rachit Bhatia", "Samarth Khanna",
    "Trisha Sengupta", "Udayan Mishra", "Vaishnavi Gokhale", "Yuvraj Reddy", "Zoya Akhtar",
]

MATH_TOPICS = [
    ("Algebra", "Factorisation"),
    ("Algebra", "Quadratic Equations"),
    ("Algebra", "Arithmetic Progressions"),
    ("Geometry", "Similarity & Geometry"),
    ("Trigonometry", "Trigonometric Identities"),
    ("Statistics & Probability", "Probability"),
]

SCI_TOPICS = [
    ("Chemical Substances", "Chemical Reactions & Equations"),
    ("Chemical Substances", "Acids, Bases and Salts"),
    ("World of Living", "Life Processes"),
    ("Effects of Current", "Electricity"),
    ("Natural Phenomena", "Light – Reflection & Refraction"),
]


def seed_database(db: Session):
    if db.query(User).count() > 0:
        return

    now = datetime.now(timezone.utc)

    # 1. Master Admin + 3 Teachers
    admin = User(
        id="adm_01",
        login_id="Gaja200627",
        password_hash=hash_password("GAja27"),
        name="Gajavanan R",
        role="admin",
        batch="All",
        subject="Mathematics & Science",
        bank_access=True,
        active=True,
        last_active_at=now,
    )
    teachers = [
        User(
            id="tch_01",
            login_id="Meer198814",
            password_hash=hash_password("MEer14"),
            name="Meera Nair",
            role="teacher",
            batch="Both Batches",
            subject="Mathematics",
            bank_access=True,
            active=True,
            last_active_at=now - timedelta(minutes=12),
        ),
        User(
            id="tch_02",
            login_id="Ragh198522",
            password_hash=hash_password("RAgh22"),
            name="Raghavendra Iyer",
            role="teacher",
            batch="Both Batches",
            subject="Science",
            bank_access=True,
            active=True,
            last_active_at=now - timedelta(minutes=28),
        ),
        User(
            id="tch_03",
            login_id="Anan199109",
            password_hash=hash_password("ANan09"),
            name="Ananya Krishnan",
            role="teacher",
            batch="Both Batches",
            subject="Mathematics & Science",
            bank_access=True,
            active=True,
            last_active_at=now - timedelta(hours=1),
        ),
    ]
    db.add(admin)
    db.add_all(teachers)

    # 2. 60 Students (30 Batch A, 30 Batch B)
    students = []
    for idx, full_name in enumerate(BATCH_A_NAMES, start=1):
        clean_name = full_name[0].upper() + full_name[1:]
        p4, pp = _name_prefixes(clean_name)
        num = f"{idx:02d}"
        students.append(
            User(
                id=f"STU_A{num}",
                login_id=f"{p4}2011{num}",
                password_hash=hash_password(f"{pp}{num}"),
                name=clean_name,
                role="student",
                batch="Batch A",
                subject="Mathematics & Science",
                bank_access=False,
                active=True,
                last_active_at=now - timedelta(minutes=5 + idx),
            )
        )

    for idx, full_name in enumerate(BATCH_B_NAMES, start=1):
        clean_name = full_name[0].upper() + full_name[1:]
        p4, pp = _name_prefixes(clean_name)
        num = f"{idx:02d}"
        students.append(
            User(
                id=f"STU_B{num}",
                login_id=f"{p4}2012{num}",
                password_hash=hash_password(f"{pp}{num}"),
                name=clean_name,
                role="student",
                batch="Batch B",
                subject="Mathematics & Science",
                bank_access=False,
                active=True,
                last_active_at=now - timedelta(minutes=10 + idx),
            )
        )
    db.add_all(students)
    db.flush()

    # 3. 310 APPROVED Questions + 10 PENDING Questions
    questions = []
    q_types = [("MCQ", 1), ("SHORT", 2), ("LONG", 4)]
    diffs = ["Easy", "Medium", "Hard"]

    for i in range(1, 321):
        is_math = i <= 165
        subject = "Mathematics" if is_math else "Science"
        topic_pool = MATH_TOPICS if is_math else SCI_TOPICS
        chapter, topic = topic_pool[(i - 1) % len(topic_pool)]
        q_type, marks = q_types[(i - 1) % len(q_types)]
        diff = diffs[(i - 1) % len(diffs)]
        status = "APPROVED" if i <= 310 else "PENDING"

        questions.append(
            Question(
                id=f"Q_{i:03d}",
                subject=subject,
                chapter=chapter,
                topic=topic,
                type=q_type,
                marks=marks,
                difficulty=diff,
                status=status,
                prompt=f"CBSE Class 10 {subject} ({topic}) — Sample {q_type} Question #{i}.",
                options=["(A) Option 1", "(B) Option 2", "(C) Option 3", "(D) Option 4"] if q_type == "MCQ" else None,
                answer_key="(A) Option 1" if q_type == "MCQ" else f"Standard CBSE step-by-step solution for Q_{i:03d}.",
                marking_scheme=[{"step": "Formula / Concept", "marks": 1}, {"step": "Final Answer", "marks": max(0, marks - 1)}]
                if marks > 1
                else [{"step": "Correct Option", "marks": 1}],
                author_id="tch_01" if is_math else "tch_02",
            )
        )
    db.add_all(questions)
    db.flush()

    # 4. Blueprint
    db.add(
        Blueprint(
            id="BP_CBSE_10_20",
            title="CBSE Class 10 Standard 20-Mark Blueprint",
            subject="Mathematics",
            total_marks=20,
            mcq_count=4,
            short_count=4,
            long_count=2,
            core_weight_percent=40,
        )
    )

    # 5. Active Assigned Paper (PV_2026_W13) - 4 MCQ (1m), 4 SHORT (2m), 2 LONG (4m) = 20m
    math_mcqs = [q for q in questions if q.subject == "Mathematics" and q.status == "APPROVED" and q.type == "MCQ"][:4]
    math_shorts = [q for q in questions if q.subject == "Mathematics" and q.status == "APPROVED" and q.type == "SHORT"][:4]
    math_longs = [q for q in questions if q.subject == "Mathematics" and q.status == "APPROVED" and q.type == "LONG"][:2]
    w13_qs = math_mcqs + math_shorts + math_longs

    pv_w13 = PaperVersion(
        id="PV_2026_W13",
        title="Weekly Assessment W13 — CBSE Class 10 Mathematics",
        subject="Mathematics",
        batch="Batch A",
        duration_minutes=30,
        total_marks=20,
        is_active=True,
        is_completed_batch_test=False,
        published_by="tch_01",
    )
    db.add(pv_w13)
    for idx, q in enumerate(w13_qs, start=1):
        db.add(PaperQuestion(paper_id="PV_2026_W13", question_id=q.id, order_index=idx))

    # 6. 12 Completed Batch Tests (6 Batch A, 6 Batch B)
    for b_idx, batch_name in enumerate(["Batch A", "Batch B"]):
        for w in range(1, 7):
            subj = "Mathematics" if w % 2 == 1 else "Science"
            db.add(
                PaperVersion(
                    id=f"PV_COMP_{b_idx}_{w}",
                    title=f"Weekly Test W0{w} — {subj} ({batch_name})",
                    subject=subj,
                    batch=batch_name,
                    duration_minutes=30,
                    total_marks=20,
                    is_active=False,
                    is_completed_batch_test=True,
                    published_by="tch_01" if subj == "Mathematics" else "tch_02",
                )
            )

    # 7. Partially Graded Attempt ATT_8801 for Aarav Sharma (STU_A01)
    att_8801 = Attempt(
        id="ATT_8801",
        paper_id="PV_2026_W13",
        student_id="STU_A01",
        status="SUBMITTED",
        released=False,
        started_at=now - timedelta(hours=2),
        deadline_at=now - timedelta(hours=1, minutes=30),
        submitted_at=now - timedelta(hours=1, minutes=35),
    )
    db.add(att_8801)
    for q in w13_qs:
        is_mcq = q.type == "MCQ"
        db.add(
            SavedAnswer(
                attempt_id="ATT_8801",
                question_id=q.id,
                answer_text="(A) Option 1" if is_mcq else "Student written step-by-step response.",
                flagged=False,
                answer_version=1,
            )
        )
        db.add(
            QuestionMark(
                attempt_id="ATT_8801",
                question_id=q.id,
                max_marks=float(q.marks),
                awarded_marks=float(q.marks) if is_mcq else None,
                status="AUTO_GRADED" if is_mcq else "PENDING_TEACHER",
            )
        )

    # 8. Historical Graded & Released Attempt for Aarav Sharma (STU_A01)
    # Exact topic history: Factorisation 4/12 (6 qs)=38%, Chemical Reactions 3/8 (4 qs)=42%,
    # Similarity & Geometry 5/10 (5 qs)=50%, Electricity 5/9 (4 qs)=54%, Trigonometric Identities 9/12 (4 qs)=69%
    hist_paper = PaperVersion(
        id="PV_HIST_AARAV",
        title="Cumulative Diagnostic Assessment",
        subject="Mathematics",
        batch="Batch A",
        duration_minutes=45,
        total_marks=51,
        is_active=False,
        is_completed_batch_test=True,
        published_by="tch_01",
    )
    db.add(hist_paper)
    hist_att = Attempt(
        id="ATT_HIST_AARAV",
        paper_id="PV_HIST_AARAV",
        student_id="STU_A01",
        status="GRADED",
        released=True,
        started_at=now - timedelta(days=3),
        deadline_at=now - timedelta(days=3) + timedelta(minutes=45),
        submitted_at=now - timedelta(days=3) + timedelta(minutes=40),
    )
    db.add(hist_att)

    hist_specs = [
        ("Factorisation", 6, 4.0, 12.0),
        ("Chemical Reactions & Equations", 4, 3.0, 8.0),
        ("Similarity & Geometry", 5, 5.0, 10.0),
        ("Electricity", 4, 5.0, 9.0),
        ("Trigonometric Identities", 4, 9.0, 12.0),
    ]
    for topic_name, q_count, total_earned, total_possible in hist_specs:
        topic_qs = [q for q in questions if q.topic == topic_name][:q_count]
        per_q_earned = total_earned / max(1, len(topic_qs))
        per_q_possible = total_possible / max(1, len(topic_qs))
        for q in topic_qs:
            db.add(
                QuestionMark(
                    attempt_id="ATT_HIST_AARAV",
                    question_id=q.id,
                    max_marks=per_q_possible,
                    awarded_marks=per_q_earned,
                    status="GRADED",
                )
            )

    # 9. 42 Teacher-Written Topic Revision Notes (NOTE_01–NOTE_42)
    all_topics = MATH_TOPICS + SCI_TOPICS
    for idx in range(1, 43):
        chap, top = all_topics[(idx - 1) % len(all_topics)]
        subj = "Mathematics" if (idx - 1) % len(all_topics) < len(MATH_TOPICS) else "Science"
        db.add(
            TopicNote(
                id=f"NOTE_{idx:02d}",
                subject=subj,
                topic=top,
                title=f"{top} — Key Revision Note #{idx}",
                key_concept=f"Core CBSE Class 10 concept summary for {top} ({chap}).",
                formula_or_rule=f"Standard formula / rule for {top}.",
                common_mistake_to_avoid="Watch out for sign errors and missing SI units.",
                author_id="tch_01" if subj == "Mathematics" else "tch_02",
            )
        )

    db.add(
        AuditLog(
            id="LOG_INIT_1",
            actor_id="adm_01",
            action="Initialized MarkSense CBSE Class 10 database (3 Teachers, 60 Students, 310 Approved Questions).",
        )
    )
    db.commit()


def ensure_subject_papers(db: Session):
    """Idempotently ensure separate Mathematics and Science subject papers exist for Batch A & B."""
    for batch_name, suffix in [("Batch A", ""), ("Batch B", "_B")]:
        math_id = f"PV_2026_MATH_01{suffix}"
        if not db.query(PaperVersion).filter(PaperVersion.id == math_id).first():
            m_mcqs = db.query(Question).filter(Question.subject == "Mathematics", Question.status == "APPROVED", Question.type == "MCQ").limit(4).all()
            m_shorts = db.query(Question).filter(Question.subject == "Mathematics", Question.status == "APPROVED", Question.type == "SHORT").limit(4).all()
            m_longs = db.query(Question).filter(Question.subject == "Mathematics", Question.status == "APPROVED", Question.type == "LONG").limit(2).all()
            m_qs = m_mcqs + m_shorts + m_longs
            if m_qs:
                db.add(
                    PaperVersion(
                        id=math_id,
                        title="CBSE Class 10 Mathematics — Subject Assessment",
                        subject="Mathematics",
                        batch=batch_name,
                        duration_minutes=30,
                        total_marks=sum(q.marks for q in m_qs),
                        is_active=True,
                        is_completed_batch_test=False,
                        published_by="tch_01",
                    )
                )
                for idx, q in enumerate(m_qs, start=1):
                    db.add(PaperQuestion(paper_id=math_id, question_id=q.id, order_index=idx))

        sci_id = f"PV_2026_SCI_01{suffix}"
        if not db.query(PaperVersion).filter(PaperVersion.id == sci_id).first():
            s_mcqs = db.query(Question).filter(Question.subject == "Science", Question.status == "APPROVED", Question.type == "MCQ").limit(4).all()
            s_shorts = db.query(Question).filter(Question.subject == "Science", Question.status == "APPROVED", Question.type == "SHORT").limit(4).all()
            s_longs = db.query(Question).filter(Question.subject == "Science", Question.status == "APPROVED", Question.type == "LONG").limit(2).all()
            s_qs = s_mcqs + s_shorts + s_longs
            if s_qs:
                db.add(
                    PaperVersion(
                        id=sci_id,
                        title="CBSE Class 10 Science — Subject Assessment",
                        subject="Science",
                        batch=batch_name,
                        duration_minutes=30,
                        total_marks=sum(q.marks for q in s_qs),
                        is_active=True,
                        is_completed_batch_test=False,
                        published_by="tch_02",
                    )
                )
                for idx, q in enumerate(s_qs, start=1):
                    db.add(PaperQuestion(paper_id=sci_id, question_id=q.id, order_index=idx))

    db.commit()
