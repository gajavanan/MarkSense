from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
from app.main import app
from app.database import SessionLocal
from app.models import Attempt, Question, PaperVersion

client = TestClient(app)


def _login(login_id: str, password: str) -> str:
    res = client.post("/api/v1/auth/login", json={"login_id": login_id, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def test_1_login_and_role_access_control():
    with TestClient(app) as c:
        adm_tok = c.post("/api/v1/auth/login", json={"login_id": "Gaja200627", "password": "GAja27"}).json()["access_token"]
        tch_tok = c.post("/api/v1/auth/login", json={"login_id": "Meer198814", "password": "MEer14"}).json()["access_token"]
        stu_tok = c.post("/api/v1/auth/login", json={"login_id": "Aara201101", "password": "AAra01"}).json()["access_token"]

        assert c.get("/api/v1/admin/activity", headers={"Authorization": f"Bearer {adm_tok}"}).status_code == 200
        assert c.get("/api/v1/teacher/questions", headers={"Authorization": f"Bearer {tch_tok}"}).status_code == 200

        # Student blocked from Admin & Teacher endpoints
        assert c.get("/api/v1/admin/activity", headers={"Authorization": f"Bearer {stu_tok}"}).status_code == 403
        assert c.get("/api/v1/teacher/questions", headers={"Authorization": f"Bearer {stu_tok}"}).status_code == 403

        # Student blocked from another student's attempt
        diya_tok = c.post("/api/v1/auth/login", json={"login_id": "Diya201201", "password": "DIya01"}).json()["access_token"]
        assert (
            c.post("/api/v1/student/attempts/ATT_8801/submit", headers={"Authorization": f"Bearer {diya_tok}"}).status_code
            == 403
        )


def test_2_student_paper_strips_answer_key():
    with TestClient(app) as c:
        stu_tok = c.post("/api/v1/auth/login", json={"login_id": "Aara201101", "password": "AAra01"}).json()["access_token"]
        res = c.get("/api/v1/student/dashboard", headers={"Authorization": f"Bearer {stu_tok}"})
        assert res.status_code == 200
        papers = res.json()["assigned_papers"]
        assert len(papers) >= 1
        for q in papers[0]["questions"]:
            assert "answer_key" not in q
            assert "marking_scheme" not in q


def test_3_blueprint_validation():
    with TestClient(app) as c:
        tch_tok = c.post("/api/v1/auth/login", json={"login_id": "Meer198814", "password": "MEer14"}).json()["access_token"]
        headers = {"Authorization": f"Bearer {tch_tok}"}

        qs = c.get("/api/v1/teacher/questions", headers=headers).json()
        pending_q = next(q for q in qs if q["status"] == "PENDING")

        # Unapproved question blocked
        res_unapp = c.post(
            "/api/v1/teacher/papers/validate",
            headers=headers,
            json={"subject": "Mathematics", "question_ids": [pending_q["id"]]},
        )
        assert res_unapp.status_code == 200
        assert res_unapp.json()["valid"] is False

        # Valid 20-mark paper (4 MCQ x1m, 4 SHORT x2m, 2 LONG x4m, 40% = 8m Algebra)
        math_app = [q for q in qs if q["subject"] == "Mathematics" and q["status"] == "APPROVED"]
        alg_topics = {"Factorisation", "Quadratic Equations", "Arithmetic Progressions"}
        alg_long = [q["id"] for q in math_app if q["type"] == "LONG" and q["topic"] in alg_topics][:2]  # 8m
        non_alg_mcq = [q["id"] for q in math_app if q["type"] == "MCQ" and q["topic"] not in alg_topics][:4]  # 4m
        non_alg_short = [q["id"] for q in math_app if q["type"] == "SHORT" and q["topic"] not in alg_topics][:4]  # 8m

        valid_ids = non_alg_mcq + non_alg_short + alg_long
        res_ok = c.post(
            "/api/v1/teacher/papers/validate",
            headers=headers,
            json={"subject": "Mathematics", "question_ids": valid_ids},
        )
        assert res_ok.status_code == 200
        assert res_ok.json()["valid"] is True


def test_4_timed_test_autosave_and_deadline_fallback():
    with TestClient(app) as c:
        stu_tok = c.post("/api/v1/auth/login", json={"login_id": "Aara201101", "password": "AAra01"}).json()["access_token"]
        headers = {"Authorization": f"Bearer {stu_tok}"}

        dash = c.get("/api/v1/student/dashboard", headers=headers).json()
        paper = dash["assigned_papers"][0]
        q_id = paper["questions"][0]["id"]

        start_res = c.post(f"/api/v1/student/tests/{paper['id']}/start", headers=headers)
        assert start_res.status_code == 200
        att_id = start_res.json()["id"]

        # v1 accepted
        r1 = c.put(
            f"/api/v1/student/attempts/{att_id}/autosave",
            headers=headers,
            json={"question_id": q_id, "answer_text": "(A) Option 1", "flagged": False, "answer_version": 1},
        )
        assert r1.status_code == 200

        # duplicate v1 rejected with 409
        r_dup = c.put(
            f"/api/v1/student/attempts/{att_id}/autosave",
            headers=headers,
            json={"question_id": q_id, "answer_text": "(B) Option 2", "flagged": False, "answer_version": 1},
        )
        assert r_dup.status_code == 409

        # Force deadline expiry and verify fallback auto-submit
        db = SessionLocal()
        att = db.query(Attempt).filter(Attempt.id == att_id).first()
        att.deadline_at = datetime.now(timezone.utc) - timedelta(seconds=5)
        db.commit()
        db.close()

        r_exp = c.put(
            f"/api/v1/student/attempts/{att_id}/autosave",
            headers=headers,
            json={"question_id": q_id, "answer_text": "(C) Option 3", "flagged": False, "answer_version": 2},
        )
        assert r_exp.status_code == 409


def test_5_pending_marks_excluded_and_new_student_no_evidence():
    with TestClient(app) as c:
        # Kavya Narayanan (Kavy201129) has 0 graded questions -> empty topic_estimates
        kavya_tok = c.post("/api/v1/auth/login", json={"login_id": "Kavy201129", "password": "KAvy29"}).json()["access_token"]
        k_dash = c.get("/api/v1/student/dashboard", headers={"Authorization": f"Bearer {kavya_tok}"}).json()
        assert k_dash["topic_estimates"] == []
        assert len(k_dash["recommendations"]) > 0
        assert "no graded evidence yet" in k_dash["recommendations"][0]["reason"].lower()

        # Aarav Sharma (ATT_8801) is unreleased -> not counted in topic_estimates until teacher releases
        aara_tok = c.post("/api/v1/auth/login", json={"login_id": "Aara201101", "password": "AAra01"}).json()["access_token"]
        a_dash = c.get("/api/v1/student/dashboard", headers={"Authorization": f"Bearer {aara_tok}"}).json()
        assert len(a_dash["topic_estimates"]) == 5


def test_6_custom_blueprint_and_duration_propagation():
    with TestClient(app) as c:
        tch_tok = c.post("/api/v1/auth/login", json={"login_id": "Meer198814", "password": "MEer14"}).json()["access_token"]
        headers = {"Authorization": f"Bearer {tch_tok}"}
        qs = c.get("/api/v1/teacher/questions", headers=headers).json()
        math_app = [q for q in qs if q["subject"] == "Mathematics" and q["status"] == "APPROVED"]

        alg_topics = {"Factorisation", "Quadratic Equations", "Arithmetic Progressions", "Polynomials", "Pair of Linear Equations"}
        # 30-mark paper: 6x1m MCQ, 4x2m SHORT, 4x4m LONG, 45 min duration
        # Core Algebra = 12m (40% of 30m): 3x4m LONG Algebra (12m) + 1x4m LONG non-Alg (4m) + 4x2m SHORT non-Alg (8m) + 6x1m MCQ non-Alg (6m) = 30m
        alg_long = [q["id"] for q in math_app if q["type"] == "LONG" and q["topic"] in alg_topics][:3]
        non_alg_long = [q["id"] for q in math_app if q["type"] == "LONG" and q["topic"] not in alg_topics][:1]
        non_alg_short = [q["id"] for q in math_app if q["type"] == "SHORT" and q["topic"] not in alg_topics][:4]
        non_alg_mcq = [q["id"] for q in math_app if q["type"] == "MCQ" and q["topic"] not in alg_topics][:6]
        q_ids = non_alg_mcq + non_alg_short + alg_long + non_alg_long

        rules = {
            "title": "Custom 30-Mark Mock",
            "subject": "Mathematics",
            "target_total_marks": 30,
            "req_1m_mcq": 6,
            "req_2m_short": 4,
            "req_4m_long": 4,
            "core_weight_min": 35,
            "core_weight_max": 45,
            "duration_minutes": 45,
            "target_batch": "Batch A",
        }

        pub = c.post(
            "/api/v1/teacher/papers/publish",
            headers=headers,
            json={
                "title": "Custom 30-Mark Mock",
                "subject": "Mathematics",
                "batch": "Batch A",
                "duration_minutes": 45,
                "question_ids": q_ids,
                "rules": rules,
            },
        )
        assert pub.status_code == 200, pub.text
        assert pub.json()["duration_seconds"] == 2700
        paper_id = pub.json()["paper_id"]

        stu_tok = c.post("/api/v1/auth/login", json={"login_id": "Diya201201", "password": "DIya01"}).json()["access_token"]
        # Use Batch A student Kavya to start the Batch A paper
        kavya_tok = c.post("/api/v1/auth/login", json={"login_id": "Kavy201129", "password": "KAvy29"}).json()["access_token"]
        start_res = c.post(f"/api/v1/student/tests/{paper_id}/start", headers={"Authorization": f"Bearer {kavya_tok}"})
        assert start_res.status_code == 200
        data = start_res.json()
        started = datetime.fromisoformat(data["started_at"].replace("Z", "+00:00"))
        deadline = datetime.fromisoformat(data["deadline_at"].replace("Z", "+00:00"))
        assert round((deadline - started).total_seconds()) == 2700


def test_7_single_chapter_concentration_warning():
    with TestClient(app) as c:
        tch_tok = c.post("/api/v1/auth/login", json={"login_id": "Meer198814", "password": "MEer14"}).json()["access_token"]
        headers = {"Authorization": f"Bearer {tch_tok}"}
        qs = c.get("/api/v1/teacher/questions", headers=headers).json()
        math_app = [q for q in qs if q["subject"] == "Mathematics" and q["status"] == "APPROVED"]

        # Put >50% marks in Algebra (12m out of 20m = 60%)
        alg_long = [q["id"] for q in math_app if q["type"] == "LONG" and q["chapter"] == "Algebra"][:2]  # 8m
        alg_short = [q["id"] for q in math_app if q["type"] == "SHORT" and q["chapter"] == "Algebra"][:2]  # 4m
        non_alg_short = [q["id"] for q in math_app if q["type"] == "SHORT" and q["chapter"] != "Algebra"][:2]  # 4m
        non_alg_mcq = [q["id"] for q in math_app if q["type"] == "MCQ" and q["chapter"] != "Algebra"][:4]  # 4m
        q_ids = non_alg_mcq + alg_short + non_alg_short + alg_long

        res = c.post(
            "/api/v1/teacher/papers/validate",
            headers=headers,
            json={
                "subject": "Mathematics",
                "question_ids": q_ids,
                "rules": {
                    "title": "Algebra Heavy Test",
                    "subject": "Mathematics",
                    "target_total_marks": 20,
                    "req_1m_mcq": 4,
                    "req_2m_short": 4,
                    "req_4m_long": 2,
                    "core_weight_min": 35,
                    "core_weight_max": 65,
                    "duration_minutes": 30,
                    "target_batch": "Both",
                },
            },
        )
        assert res.status_code == 200
        body = res.json()
        assert body["valid"] is True, body["errors"]
        assert any(">50%" in w for w in body["warnings"])


def test_8_evaluation_hitl_half_marks_and_recalculation():
    with TestClient(app) as c:
        tch_tok = c.post("/api/v1/auth/login", json={"login_id": "Meer198814", "password": "MEer14"}).json()["access_token"]
        t_headers = {"Authorization": f"Bearer {tch_tok}"}
        aara_tok = c.post("/api/v1/auth/login", json={"login_id": "Aara201101", "password": "AAra01"}).json()["access_token"]
        s_headers = {"Authorization": f"Bearer {aara_tok}"}

        # 1. List evaluations and inspect ATT_8801 (initially unfinalized)
        evals = c.get("/api/v1/teacher/evaluations", headers=t_headers).json()
        att_8801 = next(e for e in evals if e["attempt_id"] == "ATT_8801")
        assert att_8801["status"] == "PENDING_AI_EVAL"

        before_dash = c.get("/api/v1/student/dashboard", headers=s_headers).json()
        before_graded_sum = sum(t["graded_questions"] for t in before_dash["topic_estimates"])

        # 2. Run AI Evaluate Full Sheet -> Human-in-the-Loop must keep draft status AI_EVALUATED
        ai_res = c.post("/api/v1/teacher/evaluations/ATT_8801/ai-evaluate", headers=t_headers, json={})
        assert ai_res.status_code == 200, ai_res.text
        ai_sub = ai_res.json()
        assert ai_sub["status"] == "AI_EVALUATED"
        for q in ai_sub["questions"]:
            assert q["ai_suggested_marks"] is not None
            # Verify strict 0.5-mark increment
            assert abs(q["ai_suggested_marks"] * 2 - round(q["ai_suggested_marks"] * 2)) < 1e-6
            assert q["ai_confidence_label"] in {"High", "Medium", "Low"}
            assert isinstance(q["ai_step_breakdown"], list) and len(q["ai_step_breakdown"]) >= 1

        # Student analytics MUST remain unchanged before teacher clicks Update Student Marks
        mid_dash = c.get("/api/v1/student/dashboard", headers=s_headers).json()
        mid_graded_sum = sum(t["graded_questions"] for t in mid_dash["topic_estimates"])
        assert mid_graded_sum == before_graded_sum

        # 3. Invalid 0.3 increment rejected with 400
        first_q = ai_sub["questions"][0]
        bad = c.patch(
            "/api/v1/teacher/evaluations/ATT_8801/marks",
            headers=t_headers,
            json={"updates": [{"question_id": first_q["question_id"], "awarded_marks": 0.3, "teacher_feedback": ""}]},
        )
        assert bad.status_code == 400

        # 4. Teacher confirms valid 0.5-step marks -> UPDATED_FINALIZED + recalculated smoothed mastery
        updates = [
            {
                "question_id": q["question_id"],
                "awarded_marks": min(q["max_marks"], max(0.0, round(q["max_marks"] / 2.0 * 2) / 2.0)),
                "teacher_feedback": "Good step attempt",
            }
            for q in ai_sub["questions"]
        ]
        upd_res = c.patch("/api/v1/teacher/evaluations/ATT_8801/marks", headers=t_headers, json={"updates": updates})
        assert upd_res.status_code == 200, upd_res.text
        upd_body = upd_res.json()
        assert upd_body["submission"]["status"] == "UPDATED_FINALIZED"

        # Verify smoothed formula round(((earned + 2) / (possible + 4)) * 100)
        for t in upd_body["topic_estimates"]:
            expected = round(((t["earned"] + 2.0) / (t["possible"] + 4.0)) * 100)
            assert t["estimate_percent"] == expected

        after_dash = c.get("/api/v1/student/dashboard", headers=s_headers).json()
        after_graded_sum = sum(t["graded_questions"] for t in after_dash["topic_estimates"])
        assert after_graded_sum > before_graded_sum


def test_9_gemini_ai_router_and_mocked_service(monkeypatch):
    from app.services import gemini_service

    # 1. Status endpoint works cleanly even when API key is placeholder
    with TestClient(app) as c:
        st = c.get("/api/v1/ai/status")
        assert st.status_code == 200
        assert st.json()["provider"] == "Google Gemini"

        tch_tok = c.post("/api/v1/auth/login", json={"login_id": "Meer198814", "password": "MEer14"}).json()["access_token"]
        headers = {"Authorization": f"Bearer {tch_tok}"}

        # 2. Mock Gemini JSON response and verify live path
        monkeypatch.setattr(gemini_service, "is_gemini_configured", lambda: True)
        monkeypatch.setattr(
            gemini_service,
            "_generate_json",
            lambda contents: [
                {
                    "type": "SHORT",
                    "marks": 2,
                    "chapter": "4. Quadratic Equations",
                    "topic": "Factorisation",
                    "difficulty": "Medium",
                    "prompt": "Solve x^2 - 9x + 20 = 0.",
                    "options": None,
                    "answer_key": "x = 4 or x = 5",
                    "explanation": "Split -9x into -4x - 5x.",
                    "marking_scheme": [
                        {"step": "Split middle term", "marks": 1.0},
                        {"step": "Find roots x = 4, 5", "marks": 1.0},
                    ],
                }
            ],
        )

        q_res = c.post(
            "/api/v1/ai/questions/generate",
            headers=headers,
            json={
                "subject": "Mathematics",
                "chapter": "4. Quadratic Equations",
                "topic": "Factorisation",
                "count": 1,
                "difficulty": "Medium",
                "question_types": ["SHORT"],
                "save_to_bank": False,
            },
        )
        assert q_res.status_code == 200, q_res.text
        q_body = q_res.json()["questions"][0]
        assert q_body["marks"] == 2
        assert q_body["provider"] == "gemini"
        assert sum(s["marks"] for s in q_body["marking_scheme"]) == 2.0


def test_10_unified_student_roster_and_diya_patel_eval():
    with TestClient(app) as c:
        adm_tok = c.post("/api/v1/auth/login", json={"login_id": "Gaja200627", "password": "GAja27"}).json()["access_token"]
        tch_tok = c.post("/api/v1/auth/login", json={"login_id": "Meer198814", "password": "MEer14"}).json()["access_token"]
        a_headers = {"Authorization": f"Bearer {adm_tok}"}
        t_headers = {"Authorization": f"Bearer {tch_tok}"}

        # 1. Unified teacher student roster includes Diya Patel (STU_A02 / Diya201102, Batch A) and no duplicate student_id
        t_students = c.get("/api/v1/teacher/students", headers=t_headers)
        assert t_students.status_code == 200, t_students.text
        roster = t_students.json()
        sids = [s["student_id"] for s in roster]
        assert len(sids) == len(set(sids)), "Duplicate student_id found in /teacher/students"
        diya = next(s for s in roster if s["student_id"] == "STU_A02")
        assert diya["full_name"] == "Diya Patel"
        assert diya["login_id"] == "Diya201102"
        assert diya["batch"] == "Batch A"

        # 2. Admin overview and users include Diya Patel with unique student_ids
        overview = c.get("/api/v1/admin/overview", headers=a_headers)
        assert overview.status_code == 200, overview.text
        ov_students = overview.json()["students"]
        ov_ids = [s["student_id"] for s in ov_students]
        assert len(ov_ids) == len(set(ov_ids))
        assert any(s["student_id"] == "STU_A02" and s["full_name"] == "Diya Patel" for s in ov_students)

        adm_users = c.get("/api/v1/admin/users", headers=a_headers)
        assert adm_users.status_code == 200, adm_users.text
        assert any(u["id"] == "STU_A02" and u["name"] == "Diya Patel" and u["login_id"] == "Diya201102" for u in adm_users.json())

        # 3. Teacher evaluations list & detail return Diya Patel's full evaluation record (by attempt_id and student_id)
        evals = c.get("/api/v1/teacher/evaluations", headers=t_headers)
        assert evals.status_code == 200, evals.text
        eval_list = evals.json()
        diya_eval = next(e for e in eval_list if e["student_id"] == "STU_A02")
        assert diya_eval["student_name"] == "Diya Patel"
        assert diya_eval["batch"] == "Batch A"
        assert diya_eval["subject"] == "Science"
        assert diya_eval["topic"] == "Electricity"
        assert diya_eval["typed_answer"]
        assert diya_eval["expected_answer"] == "R = 6 Ω"
        assert isinstance(diya_eval["marking_scheme"], list) and len(diya_eval["marking_scheme"]) >= 1
        assert isinstance(diya_eval["ai_breakdown"], list) and len(diya_eval["ai_breakdown"]) >= 1
        assert diya_eval["eval_status"] in {"PENDING", "AI_EVALUATED", "FINALIZED"}

        detail_by_att = c.get(f"/api/v1/teacher/evaluations/{diya_eval['attempt_id']}", headers=t_headers)
        assert detail_by_att.status_code == 200
        assert detail_by_att.json()["student_id"] == "STU_A02"

        detail_by_stu = c.get("/api/v1/teacher/evaluations/STU_A02", headers=t_headers)
        assert detail_by_stu.status_code == 200
        assert detail_by_stu.json()["student_name"] == "Diya Patel"


def test_11_dynamic_paper_submit_and_teacher_evaluation_queue():
    from app.models import PaperQuestion, SavedAnswer, QuestionMark

    with TestClient(app) as c:
        tch_tok = c.post("/api/v1/auth/login", json={"login_id": "Meer198814", "password": "MEer14"}).json()["access_token"]
        stu_tok = c.post("/api/v1/auth/login", json={"login_id": "Diya201201", "password": "DIya01"}).json()["access_token"]
        t_headers = {"Authorization": f"Bearer {tch_tok}"}
        s_headers = {"Authorization": f"Bearer {stu_tok}"}

        qs = c.get("/api/v1/teacher/questions", headers=t_headers).json()
        sci_app = [q for q in qs if q["subject"] == "Science" and q["status"] == "APPROVED"]
        core_topics = {"Chemical Reactions & Equations", "Acids, Bases and Salts", "Life Processes", "Electricity"}
        core_long = [q["id"] for q in sci_app if q["type"] == "LONG" and q["topic"] in core_topics][:2]  # 8m
        non_core_mcq = [q["id"] for q in sci_app if q["type"] == "MCQ" and q["topic"] not in core_topics][:4]  # 4m
        non_core_short = [q["id"] for q in sci_app if q["type"] == "SHORT" and q["topic"] not in core_topics][:4]  # 8m
        q_ids = non_core_mcq + non_core_short + core_long

        pub = c.post(
            "/api/v1/teacher/papers/publish",
            headers=t_headers,
            json={
                "title": "Weekly Board Practice Test #15",
                "subject": "Science",
                "batch": "Batch B",
                "duration_minutes": 30,
                "question_ids": q_ids,
                "rules": {
                    "title": "Weekly Board Practice Test #15",
                    "subject": "Science",
                    "target_total_marks": 20,
                    "req_1m_mcq": 4,
                    "req_2m_short": 4,
                    "req_4m_long": 2,
                    "core_weight_min": 35,
                    "core_weight_max": 45,
                    "duration_minutes": 30,
                    "target_batch": "Batch B",
                },
            },
        )
        assert pub.status_code == 200, pub.text
        paper_id = pub.json()["paper_id"]

        # Submit dynamic paper directly via /assessments/{paper_id}/submit with mixed MCQ + written answers
        answers = []
        for idx, qid in enumerate(q_ids):
            if idx < 4:
                answers.append({"question_id": qid, "selected_option": "(A) Option 1", "flagged": False})
            else:
                answers.append({"question_id": qid, "written_answer": "Step-by-step science answer.", "flagged": False})

        sub_res = c.post(f"/api/v1/student/assessments/{paper_id}/submit", headers=s_headers, json={"answers": answers})
        assert sub_res.status_code == 200, sub_res.text
        att_id = sub_res.json()["id"]
        assert sub_res.json()["status"] == "SUBMITTED"
        assert sub_res.json()["paper_title"] == "Weekly Board Practice Test #15"

        try:
            # Verify it appears immediately at the TOP of GET /api/v1/teacher/evaluations
            evals = c.get("/api/v1/teacher/evaluations", headers=t_headers)
            assert evals.status_code == 200, evals.text
            eval_list = evals.json()
            assert eval_list[0]["attempt_id"] == att_id
            assert eval_list[0]["paper_id"] == paper_id
            assert eval_list[0]["paper_title"] == "Weekly Board Practice Test #15"
            assert eval_list[0]["student_id"] == "STU_B01"
            assert len(eval_list[0]["questions"]) == len(q_ids)

            # AI Evaluate dynamic paper
            ai_res = c.post(f"/api/v1/teacher/evaluations/{att_id}/ai-evaluate", headers=t_headers, json={})
            assert ai_res.status_code == 200, ai_res.text
            assert ai_res.json()["status"] == "AI_EVALUATED"

            # Finalize marks in 0.5-mark increments
            updates = [
                {
                    "question_id": q["question_id"],
                    "awarded_marks": min(q["max_marks"], 1.0 if q["max_marks"] >= 1.0 else 0.5),
                    "teacher_feedback": "Checked",
                }
                for q in ai_res.json()["questions"]
            ]
            fin = c.patch(f"/api/v1/teacher/evaluations/{att_id}/marks", headers=t_headers, json={"updates": updates})
            assert fin.status_code == 200, fin.text
            assert fin.json()["submission"]["eval_status"] == "FINALIZED"

            # Student dashboard reflects FINALIZED
            stu_papers = c.get("/api/v1/student/assessments", headers=s_headers).json()
            matched_paper = next(p for p in stu_papers if p["id"] == paper_id)
            assert matched_paper["attempt_status"] == "FINALIZED"
        finally:
            db = SessionLocal()
            try:
                db.query(SavedAnswer).filter(SavedAnswer.attempt_id == att_id).delete()
                db.query(QuestionMark).filter(QuestionMark.attempt_id == att_id).delete()
                db.query(Attempt).filter(Attempt.id == att_id).delete()
                db.query(PaperQuestion).filter(PaperQuestion.paper_id == paper_id).delete()
                db.query(PaperVersion).filter(PaperVersion.id == paper_id).delete()
                db.commit()
            finally:
                db.close()


def test_12_gibberish_zero_marks_and_student_evaluated_sheet():
    from app.ai_evaluator import evaluate_question_rubric, is_gibberish_answer
    from app.services.gemini_service import evaluate_submission_with_gemini

    # 1. Gibberish detection strictly assigns 0 marks (no 0.5 step credit) & gives improvement_suggestion
    lcm_q = {
        "id": "Q_TEST_LCM",
        "prompt": "Find LCM(12, 30) using HCF or prime factorisation.",
        "type": "SHORT",
        "marks": 2.0,
        "topic": "Real Numbers",
        "answer_key": "60",
        "marking_scheme": [
            {"step": "Prime factorisation / LCM formula", "marks": 1.0},
            {"step": "Final answer 60", "marks": 1.0},
        ],
    }
    assert is_gibberish_answer("hvkhbkj", lcm_q) is True
    assert is_gibberish_answer("asdfgh qwerty", lcm_q) is True
    assert is_gibberish_answer("LCM(12, 30) = 60", lcm_q) is False
    assert is_gibberish_answer("Using Ohm law V = IR, R = 6", lcm_q) is False

    res_det = evaluate_question_rubric(lcm_q, "hvkhbkj")
    assert res_det["ai_suggested_marks"] == 0.0
    assert res_det["ai_feedback"] == "No valid working or concept shown"
    assert "lcm" in res_det["improvement_suggestion"].lower()
    assert "60" in res_det["improvement_suggestion"]

    res_gem = evaluate_submission_with_gemini(lcm_q, "hvkhbkj")
    assert res_gem["ai_suggested_marks"] == 0.0
    assert res_gem["ai_feedback"] == "No valid working or concept shown"

    # 2. Student evaluated sheet endpoints return full solution & suggestions and enforce ownership
    with TestClient(app) as c:
        aara_tok = c.post("/api/v1/auth/login", json={"login_id": "Aara201101", "password": "AAra01"}).json()["access_token"]
        diya_tok = c.post("/api/v1/auth/login", json={"login_id": "Diya201201", "password": "DIya01"}).json()["access_token"]
        a_headers = {"Authorization": f"Bearer {aara_tok}"}
        d_headers = {"Authorization": f"Bearer {diya_tok}"}

        r_by_att = c.get("/api/v1/student/attempts/ATT_8801", headers=a_headers)
        assert r_by_att.status_code == 200, r_by_att.text
        body = r_by_att.json()
        assert body["attempt_id"] == "ATT_8801"
        assert len(body["questions"]) >= 1
        for q in body["questions"]:
            assert "question_id" in q
            assert "question_text" in q
            assert "subject" in q
            assert "topic" in q
            assert "question_type" in q
            assert "student_answer" in q
            assert "correct_answer" in q and q["correct_answer"] != ""
            assert "model_solution" in q and q["model_solution"] != ""
            assert "awarded_marks" in q
            assert "max_marks" in q
            assert "is_correct" in q
            assert "step_feedback" in q
            if q["question_type"] in {"SHORT", "LONG"}:
                assert q["improvement_suggestion"]

        r_by_paper = c.get(f"/api/v1/student/assessments/{body['paper_id']}/result", headers=a_headers)
        assert r_by_paper.status_code == 200
        assert r_by_paper.json()["paper_id"] == body["paper_id"]

        # Another student blocked from accessing Aarav's evaluated sheet
        assert c.get("/api/v1/student/attempts/ATT_8801", headers=d_headers).status_code == 403


def test_13_all_60_students_login_including_hars201121():
    from app.seed import BATCH_A_NAMES, BATCH_B_NAMES, _name_prefixes, _derive_student_password

    with TestClient(app) as c:
        # Explicit spot checks including case-insensitive Login ID + exact password
        spot_checks = [
            ("Aara201101", "AAra01", "STU_A01"),
            ("Diya201102", "DIya02", "STU_A02"),
            ("Ishi201104", "IShi04", "STU_A04"),
            ("Hars201121", "HArs21", "STU_A21"),
            (" hars201121 ", "HArs21", "STU_A21"),
            ("Kavy201129", "KAvy29", "STU_A29"),
            ("Diya201201", "DIya01", "STU_B01"),
            ("Nith201230", "NIth30", "STU_B30"),
        ]
        for lid, pw, expected_id in spot_checks:
            r = c.post("/api/v1/auth/login", json={"login_id": lid, "password": pw})
            assert r.status_code == 200, f"{lid} failed: {r.status_code} {r.text}"
            body = r.json()
            assert body["access_token"]
            assert body["user"]["id"] == expected_id
            assert body["user"]["role"] == "student"

        # Wrong password case must fail
        r_bad = c.post("/api/v1/auth/login", json={"login_id": "Hars201121", "password": "hars21"})
        assert r_bad.status_code == 401

        # Verify ALL 60 seeded student accounts exist in DB with exact Login IDs & valid password hashes
        from app.security import verify_password
        from app.models import User

        db = SessionLocal()
        try:
            for idx, name in enumerate(BATCH_A_NAMES, start=1):
                p4, _ = _name_prefixes(name)
                num = f"{idx:02d}"
                lid = f"{p4}2011{num}"
                pw = _derive_student_password(lid)
                u = db.query(User).filter(User.id == f"STU_A{num}").first()
                assert u is not None and u.login_id == lid and u.active, f"Missing/mismatch {lid}"
                assert verify_password(pw, u.password_hash), f"Bad hash for {lid}"

            for idx, name in enumerate(BATCH_B_NAMES, start=1):
                p4, _ = _name_prefixes(name)
                num = f"{idx:02d}"
                lid = f"{p4}2012{num}"
                pw = _derive_student_password(lid)
                u = db.query(User).filter(User.id == f"STU_B{num}").first()
                assert u is not None and u.login_id == lid and u.active, f"Missing/mismatch {lid}"
                assert verify_password(pw, u.password_hash), f"Bad hash for {lid}"
        finally:
            db.close()


def test_14_custom_question_marks_and_overrides():
    from app.models import Question, PaperVersion, PaperQuestion, Attempt, SavedAnswer, QuestionMark

    with TestClient(app) as c:
        t_tok = c.post("/api/v1/auth/login", json={"login_id": "Meer198814", "password": "MEer14"}).json()["access_token"]
        s_tok = c.post("/api/v1/auth/login", json={"login_id": "Diya201201", "password": "DIya01"}).json()["access_token"]
        t_headers = {"Authorization": f"Bearer {t_tok}"}
        s_headers = {"Authorization": f"Bearer {s_tok}"}

        qs = c.get("/api/v1/teacher/questions", headers=t_headers).json()
        sci_app = [q for q in qs if q["subject"] == "Science" and q["status"] == "APPROVED"]
        core_topics = {"Chemical Reactions & Equations", "Acids, Bases and Salts", "Life Processes", "Electricity"}
        target_long = next(q for q in sci_app if q["type"] == "LONG" and q["topic"] in core_topics)
        orig_marks = target_long["marks"]
        orig_scheme = target_long["marking_scheme"]

        paper_id = None
        att_id = None
        try:
            # 1. PATCH /api/v1/teacher/questions/{id} -> change 4m to 5m and 10m
            p5 = c.patch(
                f"/api/v1/teacher/questions/{target_long['id']}",
                headers=t_headers,
                json={"marks": 5},
            )
            assert p5.status_code == 200, p5.text
            assert p5.json()["marks"] == 5
            assert round(sum(float(s["marks"]) for s in p5.json()["marking_scheme"]), 2) == 5.0

            p10 = c.patch(
                f"/api/v1/teacher/questions/{target_long['id']}",
                headers=t_headers,
                json={"marks": 10},
            )
            assert p10.status_code == 200, p10.text
            assert p10.json()["marks"] == 10
            assert round(sum(float(s["marks"]) for s in p10.json()["marking_scheme"]), 2) == 10.0

            # Restore bank question back to original 4m so paper override test checks per-paper override cleanly
            restore = c.patch(
                f"/api/v1/teacher/questions/{target_long['id']}",
                headers=t_headers,
                json={"marks": orig_marks, "marking_scheme": orig_scheme},
            )
            assert restore.status_code == 200

            # 2. Validate & publish custom paper with 1 x 10m LONG (overridden from 4m) + 4 x 1m MCQ + 5 x 2m SHORT = 24m
            # Core weight = 10 / 24 = 42% (within 35% - 45%)
            non_core_mcq = [q["id"] for q in sci_app if q["type"] == "MCQ" and q["topic"] not in core_topics][:4]
            non_core_short = [q["id"] for q in sci_app if q["type"] == "SHORT" and q["topic"] not in core_topics][:5]
            q_ids = non_core_mcq + non_core_short + [target_long["id"]]
            overrides = {target_long["id"]: 10}
            rules = {
                "title": "Custom 10m Long Test",
                "subject": "Science",
                "target_total_marks": 24,
                "req_1m_mcq": 4,
                "req_2m_short": 4,
                "req_4m_long": 2,
                "core_weight_min": 35,
                "core_weight_max": 45,
                "duration_minutes": 36,
                "target_batch": "Batch B",
            }
            val_res = c.post(
                "/api/v1/teacher/papers/validate",
                headers=t_headers,
                json={"subject": "Science", "question_ids": q_ids, "rules": rules, "question_marks_overrides": overrides},
            )
            assert val_res.status_code == 200, val_res.text
            assert val_res.json()["valid"] is True, val_res.json()
            assert val_res.json()["total_marks"] == 24

            pub_res = c.post(
                "/api/v1/teacher/papers/publish",
                headers=t_headers,
                json={
                    "title": "Custom 10m Long Test",
                    "subject": "Science",
                    "batch": "Batch B",
                    "duration_minutes": 36,
                    "question_ids": q_ids,
                    "rules": rules,
                    "question_marks_overrides": overrides,
                },
            )
            assert pub_res.status_code == 200, pub_res.text
            paper_id = pub_res.json()["paper_id"]
            assert pub_res.json()["total_marks"] == 24

            # Verify student sees exact 10m on overridden question
            stu_papers = c.get("/api/v1/student/assessments", headers=s_headers).json()
            custom_p = next(p for p in stu_papers if p["id"] == paper_id)
            assert custom_p["total_marks"] == 24
            long_q_stu = next(q for q in custom_p["questions"] if q["id"] == target_long["id"])
            assert long_q_stu["marks"] == 10

            # Submit & grade up to 10.0 in 0.5 increments; 10.5 must be rejected
            answers = [{"question_id": qid, "written_answer": "Detailed science derivation and steps."} for qid in q_ids]
            sub_res = c.post(f"/api/v1/student/assessments/{paper_id}/submit", headers=s_headers, json={"answers": answers})
            assert sub_res.status_code == 200, sub_res.text
            att_id = sub_res.json()["id"]

            bad_grade = c.patch(
                f"/api/v1/teacher/evaluations/{att_id}/marks",
                headers=t_headers,
                json={"updates": [{"question_id": target_long["id"], "awarded_marks": 10.5, "teacher_feedback": "Too high"}]},
            )
            assert bad_grade.status_code == 400

            good_grade = c.patch(
                f"/api/v1/teacher/evaluations/{att_id}/marks",
                headers=t_headers,
                json={"updates": [{"question_id": target_long["id"], "awarded_marks": 7.5, "teacher_feedback": "Strong steps"}]},
            )
            assert good_grade.status_code == 200, good_grade.text
            graded_q = next(q for q in good_grade.json()["submission"]["questions"] if q["question_id"] == target_long["id"])
            assert graded_q["max_marks"] == 10.0
            assert graded_q["awarded_marks"] == 7.5

            # 3. AI question generation for 5m and 10m
            for target_m in (5, 10):
                ai_q = c.post(
                    "/api/v1/ai/questions/generate",
                    headers=t_headers,
                    json={
                        "subject": "Science",
                        "chapter": "Electricity",
                        "topic": "Ohm's Law",
                        "count": 1,
                        "marks": target_m,
                        "difficulty": "Hard",
                        "question_types": [f"{target_m}-mark"],
                        "save_to_bank": False,
                    },
                )
                assert ai_q.status_code == 200, ai_q.text
                gen = ai_q.json()["questions"][0]
                assert gen["marks"] == target_m
                assert round(sum(float(s["marks"]) for s in gen["marking_scheme"]), 2) == float(target_m)
        finally:
            db = SessionLocal()
            try:
                q_row = db.query(Question).filter(Question.id == target_long["id"]).first()
                if q_row:
                    q_row.marks = orig_marks
                    q_row.marking_scheme = orig_scheme
                if att_id:
                    db.query(SavedAnswer).filter(SavedAnswer.attempt_id == att_id).delete()
                    db.query(QuestionMark).filter(QuestionMark.attempt_id == att_id).delete()
                    db.query(Attempt).filter(Attempt.id == att_id).delete()
                if paper_id:
                    db.query(PaperQuestion).filter(PaperQuestion.paper_id == paper_id).delete()
                    db.query(PaperVersion).filter(PaperVersion.id == paper_id).delete()
                db.commit()
            finally:
                db.close()


def test_15_unified_question_bank_and_ai_syllabus():
    from app.models import Question

    with TestClient(app) as c:
        t_tok = c.post("/api/v1/auth/login", json={"login_id": "Meer198814", "password": "MEer14"}).json()["access_token"]
        t_headers = {"Authorization": f"Bearer {t_tok}"}

        created_ids = []
        try:
            # 1. Create manual question directly as APPROVED with is_core_topic=True
            m_res = c.post(
                "/api/v1/teacher/questions",
                headers=t_headers,
                json={
                    "subject": "Mathematics",
                    "chapter": "Quadratic Equations",
                    "topic": "Quadratic Equations",
                    "type": "SHORT",
                    "marks": 2,
                    "difficulty": "Medium",
                    "prompt": "Find the discriminant of x^2 - 4x + 4 = 0.",
                    "answer_key": "0",
                    "marking_scheme": [{"step": "D = b^2 - 4ac", "marks": 1.0}, {"step": "D = 0", "marks": 1.0}],
                    "status": "APPROVED",
                    "source": "manual",
                    "is_core_topic": True,
                },
            )
            assert m_res.status_code == 200, m_res.text
            m_q = m_res.json()
            created_ids.append(m_q["id"])
            assert m_q["source"] == "manual"
            assert m_q["status"] == "APPROVED"
            assert m_q["is_core_topic"] is True

            # 2. Extract syllabus from pasted text via /syllabus-plan alias
            s_res = c.post(
                "/api/v1/ai/syllabus-plan",
                headers=t_headers,
                data={
                    "subject": "Mathematics",
                    "syllabus_text": "1. Trigonometry: Sine Ratio, Trigonometric Identities",
                },
            )
            assert s_res.status_code == 200, s_res.text
            chapters = s_res.json()["chapters"]
            assert len(chapters) >= 1
            assert any("Trigonometry" in ch["name"] for ch in chapters)

            # 3. Generate AI syllabus questions saved to bank as PENDING with source='ai_syllabus'
            g_res = c.post(
                "/api/v1/ai/questions/generate",
                headers=t_headers,
                json={
                    "subject": "Mathematics",
                    "chapter": "1. Trigonometry",
                    "topic": "Sine Ratio",
                    "count": 2,
                    "marks": 5,
                    "difficulty": "Hard",
                    "question_types": ["LONG"],
                    "source": "ai_syllabus",
                    "is_core_topic": False,
                    "save_to_bank": True,
                },
            )
            assert g_res.status_code == 200, g_res.text
            ai_qs = g_res.json()["questions"]
            assert len(ai_qs) == 2
            for aq in ai_qs:
                created_ids.append(aq["id"])
                assert aq["source"] == "ai_syllabus"
                assert aq["status"] == "PENDING"
                assert aq["marks"] == 5

            # 4. Approve all pending AI syllabus questions via approve-all endpoint
            ai_ids = [aq["id"] for aq in ai_qs]
            ap_res = c.post(
                "/api/v1/teacher/questions/approve-all",
                headers=t_headers,
                json={"question_ids": ai_ids, "source": "ai_syllabus"},
            )
            assert ap_res.status_code == 200, ap_res.text
            assert ap_res.json()["approved_count"] == 2

            listed = c.get("/api/v1/teacher/questions", headers=t_headers).json()
            by_id = {q["id"]: q for q in listed}
            for qid in ai_ids:
                assert by_id[qid]["status"] == "APPROVED"
                assert by_id[qid]["source"] == "ai_syllabus"

            # 5. Delete newly created test question
            del_res = c.delete(f"/api/v1/teacher/questions/{ai_ids[0]}", headers=t_headers)
            assert del_res.status_code == 200, del_res.text
            created_ids.remove(ai_ids[0])

            # 6. Validate/publish returns exact missing IDs in HTTP 400 detail
            miss_res = c.post(
                "/api/v1/teacher/papers/validate",
                headers=t_headers,
                json={"subject": "Mathematics", "question_ids": [ai_ids[1], "Q_MISSING_999"]},
            )
            assert miss_res.status_code == 400, miss_res.text
            assert "Q_MISSING_999" in miss_res.json()["detail"]

            miss_pub = c.post(
                "/api/v1/teacher/papers/publish",
                headers=t_headers,
                json={"subject": "Mathematics", "question_ids": [ai_ids[1], "Q_MISSING_888"]},
            )
            assert miss_pub.status_code == 400, miss_pub.text
            assert "Q_MISSING_888" in miss_pub.json()["detail"]
        finally:
            if created_ids:
                db = SessionLocal()
                try:
                    db.query(Question).filter(Question.id.in_(created_ids)).delete(synchronize_session=False)
                    db.commit()
                finally:
                    db.close()


def test_16_smart_paper_publish_and_student_visibility():
    from app.models import Question, PaperVersion, PaperQuestion

    with TestClient(app) as c:
        t_tok = c.post("/api/v1/auth/login", json={"login_id": "Meer198814", "password": "MEer14"}).json()["access_token"]
        b_tok = c.post("/api/v1/auth/login", json={"login_id": "Diya201201", "password": "DIya01"}).json()["access_token"]
        a_tok = c.post("/api/v1/auth/login", json={"login_id": "Aara201101", "password": "AAra01"}).json()["access_token"]
        t_headers = {"Authorization": f"Bearer {t_tok}"}
        b_headers = {"Authorization": f"Bearer {b_tok}"}
        a_headers = {"Authorization": f"Bearer {a_tok}"}

        paper_ids = []
        created_qids = []
        try:
            pub = c.post(
                "/api/v1/ai/smart-paper/publish",
                headers=t_headers,
                json={
                    "title": "AI Smart Batch B Mock",
                    "subject": "Mathematics",
                    "batch": "Batch B",
                    "duration_minutes": 30,
                    "total_marks": 7,
                    "status": "PUBLISHED",
                    "questions": [
                        {
                            "id": "SP-MCQ-1",
                            "type": "MCQ",
                            "marks": 1,
                            "chapter": "Quadratic Equations",
                            "prompt": "Find the sum of roots of x^2 - 5x + 6 = 0.",
                            "options": ["(A) 5", "(B) -5", "(C) 6", "(D) -6"],
                            "answerKey": "(A) 5",
                            "markingScheme": [{"step": "Sum = -b/a = 5", "marks": 1.0}],
                        },
                        {
                            "id": "SP-SA-1",
                            "type": "SHORT",
                            "marks": 2,
                            "chapter": "Arithmetic Progressions",
                            "prompt": "Find the 10th term of AP 2, 5, 8, ...",
                            "answerKey": "29",
                            "markingScheme": [{"step": "a_n = a + (n-1)d", "marks": 1.0}, {"step": "29", "marks": 1.0}],
                        },
                        {
                            "id": "SP-LA-1",
                            "type": "LONG",
                            "marks": 4,
                            "chapter": "Triangles",
                            "prompt": "State and prove Basic Proportionality Theorem.",
                            "answerKey": "Proof complete.",
                            "markingScheme": [{"step": "Statement & diagram", "marks": 1.0}, {"step": "Proof", "marks": 3.0}],
                        },
                    ],
                },
            )
            assert pub.status_code == 200, pub.text
            body = pub.json()
            assert body["status"] == "PUBLISHED"
            assert body["paper_id"].startswith("PV_")
            assert body["batch"] == "Batch B"
            paper_ids.extend(body["paper_ids"])
            created_qids.extend(q["id"] for q in body["questions"])

            # Batch B student sees the newly published smart paper immediately
            b_papers = c.get("/api/v1/student/assessments", headers=b_headers).json()
            assert any(p["id"] == body["paper_id"] and p["title"] == "AI Smart Batch B Mock" for p in b_papers)

            # Batch A student does NOT see a Batch B-only smart paper
            a_papers = c.get("/api/v1/student/assessments", headers=a_headers).json()
            assert not any(p["id"] == body["paper_id"] for p in a_papers)

            # Also verify shorthand batch="ALL" matches both Batch A and Batch B
            pub_all = c.post(
                "/api/v1/ai/smart-paper/publish",
                headers=t_headers,
                json={
                    "title": "AI Smart All Batches Quiz",
                    "subject": "Science",
                    "batch": "ALL",
                    "duration_minutes": 15,
                    "total_marks": 1,
                    "questions": [
                        {
                            "id": created_qids[0],
                            "type": "MCQ",
                            "marks": 1,
                            "chapter": "Electricity",
                            "prompt": "Unit of resistance?",
                            "answerKey": "Ohm",
                        }
                    ],
                },
            )
            assert pub_all.status_code == 200, pub_all.text
            all_pids = pub_all.json()["paper_ids"]
            paper_ids.extend(all_pids)
            assert len(all_pids) == 2

            # Verify case-insensitive / shorthand matching in _batch_matches
            from app.routers.student import _batch_matches
            assert _batch_matches("B", "Batch B") is True
            assert _batch_matches("batch a", "A") is True
            assert _batch_matches("ALL", "Batch B") is True
            assert _batch_matches("Batch B", "Batch A") is False
        finally:
            db = SessionLocal()
            try:
                if paper_ids:
                    db.query(PaperQuestion).filter(PaperQuestion.paper_id.in_(paper_ids)).delete(synchronize_session=False)
                    db.query(PaperVersion).filter(PaperVersion.id.in_(paper_ids)).delete(synchronize_session=False)
                if created_qids:
                    db.query(Question).filter(Question.id.in_(created_qids)).delete(synchronize_session=False)
                db.commit()
            finally:
                db.close()


def test_17_mcq_options_persisted_and_returned_for_new_tests():
    from app.models import Question, PaperVersion, PaperQuestion

    with TestClient(app) as c:
        t_tok = c.post("/api/v1/auth/login", json={"login_id": "Meer198814", "password": "MEer14"}).json()["access_token"]
        b_tok = c.post("/api/v1/auth/login", json={"login_id": "Diya201201", "password": "DIya01"}).json()["access_token"]
        t_headers = {"Authorization": f"Bearer {t_tok}"}
        b_headers = {"Authorization": f"Bearer {b_tok}"}

        created_qids = []
        paper_ids = []
        try:
            # 1. Manual MCQ created with missing options -> safeguarded to 4 valid options including answer_key
            m_res = c.post(
                "/api/v1/teacher/questions",
                headers=t_headers,
                json={
                    "subject": "Mathematics",
                    "chapter": "Real Numbers",
                    "topic": "Real Numbers",
                    "type": "MCQ",
                    "marks": 1,
                    "difficulty": "Easy",
                    "prompt": "What is LCM(12, 30)?",
                    "options": None,
                    "answer_key": "60",
                    "status": "APPROVED",
                    "source": "manual",
                },
            )
            assert m_res.status_code == 200, m_res.text
            mq = m_res.json()
            created_qids.append(mq["id"])
            assert isinstance(mq["options"], list) and len(mq["options"]) == 4
            assert any("60" in o for o in mq["options"])

            # 2. PATCH options persists custom A/B/C/D options
            custom_opts = ["(A) 30", "(B) 60", "(C) 90", "(D) 120"]
            upd = c.patch(
                f"/api/v1/teacher/questions/{mq['id']}",
                headers=t_headers,
                json={"options": custom_opts},
            )
            assert upd.status_code == 200, upd.text
            assert upd.json()["options"] == custom_opts

            # 3. AI Syllabus MCQ always returns 4 options
            ai_res = c.post(
                "/api/v1/ai/questions/generate",
                headers=t_headers,
                json={
                    "subject": "Mathematics",
                    "chapter": "Quadratic Equations",
                    "topic": "Quadratic Formula",
                    "count": 1,
                    "marks": 1,
                    "difficulty": "Easy",
                    "question_types": ["MCQ"],
                    "source": "ai_syllabus",
                    "save_to_bank": True,
                },
            )
            assert ai_res.status_code == 200, ai_res.text
            ai_q = ai_res.json()["questions"][0]
            created_qids.append(ai_q["id"])
            assert isinstance(ai_q["options"], list) and len(ai_q["options"]) == 4

            # 4. Smart Paper published with MCQ options=None -> persists & returns 4 options in student endpoints
            sp_res = c.post(
                "/api/v1/ai/smart-paper/publish",
                headers=t_headers,
                json={
                    "title": "New MCQ Options Check Test",
                    "subject": "Mathematics",
                    "batch": "Batch B",
                    "duration_minutes": 20,
                    "total_marks": 2,
                    "questions": [
                        {
                            "id": "SP-MCQ-NOOPT",
                            "type": "MCQ",
                            "marks": 1,
                            "chapter": "Real Numbers",
                            "prompt": "Find HCF(12, 18).",
                            "options": None,
                            "answerKey": "6",
                        },
                        {
                            "id": mq["id"],
                            "type": "MCQ",
                            "marks": 1,
                            "chapter": "Real Numbers",
                            "prompt": "What is LCM(12, 30)?",
                            "answerKey": "60",
                        },
                    ],
                },
            )
            assert sp_res.status_code == 200, sp_res.text
            sp_body = sp_res.json()
            paper_ids.extend(sp_body["paper_ids"])
            for sq in sp_body["questions"]:
                created_qids.append(sq["id"])
                assert isinstance(sq["options"], list) and len(sq["options"]) == 4

            # Verify GET /api/v1/student/assessments and GET /api/v1/student/assessments/{paper_id}
            stu_list = c.get("/api/v1/student/assessments", headers=b_headers).json()
            paper = next(p for p in stu_list if p["id"] == sp_body["paper_id"])
            for q in paper["questions"]:
                assert isinstance(q["options"], list) and len(q["options"]) == 4

            detail = c.get(f"/api/v1/student/assessments/{sp_body['paper_id']}", headers=b_headers)
            assert detail.status_code == 200, detail.text
            for q in detail.json()["questions"]:
                assert isinstance(q["options"], list) and len(q["options"]) == 4
        finally:
            db = SessionLocal()
            try:
                if paper_ids:
                    db.query(PaperQuestion).filter(PaperQuestion.paper_id.in_(paper_ids)).delete(synchronize_session=False)
                    db.query(PaperVersion).filter(PaperVersion.id.in_(paper_ids)).delete(synchronize_session=False)
                for qid in set(created_qids):
                    db.query(Question).filter(Question.id == qid).delete()
                db.commit()
            finally:
                db.close()
