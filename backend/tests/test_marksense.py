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
