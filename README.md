# MarkSense — CBSE Class 10 AI-Powered Assessment & Learning Platform

MarkSense is a full-stack educational assessment platform built for a **CBSE Class 10 Mathematics & Science** tuition centre, powered by **SvelteKit + Tailwind CSS** on the frontend and **FastAPI + SQLAlchemy (PostgreSQL / SQLite fallback) + Redis + Google Gemini** on the backend.

---

## Key Features

- **Admin Portal (`Gajavanan R`):** Real-time Teacher & Student activity monitoring, Credential Vault (`[First4Letters][6Digits]` Login IDs), Account Provisioning, One-Click Dashboard Jump, and Live Audit Logs.
- **Teacher Studio:** Question Bank (310+ CBSE Class 10 items), Blueprint Validation Gate (20/30/40m rules, soft advisories, Student Paper Preview, `jsPDF` & FastAPI PDF export), AI Syllabus & Question Generator, AI Smart Paper Generator, AI Teacher Insights, and **Human-in-the-Loop Evaluation** (`0.5`-mark CBSE step credit).
- **Student Portal:** Strict role-isolated dashboard, Assigned Board-Pattern Assessments with timed countdown & monotonic autosave, Result & Mistake Review, Smoothed Topic Mastery `(earned + 2) / (possible + 4)` charts, and AI Personalized Learning Assistant.

---

## Local Windows Setup & Run Instructions

### 1. Backend (`backend/`)

1. Configure `backend/.env` (copy from `backend/.env.example`) and add your `GEMINI_API_KEY`:
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   GEMINI_MODEL=gemini-2.5-flash
   ENVIRONMENT=development
   ```
2. Install dependencies and start FastAPI (uses automatic SQLite and in-memory deadline queue fallbacks if PostgreSQL/Redis are offline):
   ```powershell
   cd backend
   py -m pip install -r requirements.txt
   py -m uvicorn app.main:app --reload --port 8000
   ```
   - API Docs: `http://localhost:8000/docs`
   - Health Check: `http://localhost:8000/api/v1/health`

### 2. Frontend (`frontend/`)

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```
- Web App: `http://localhost:5173`

### 3. Automated Verification

```powershell
# Backend tests
py -m pytest backend/tests/test_marksense.py -v

# Frontend production build
cd frontend; npm.cmd run build
```

---

## Demo Credentials (CBSE Class 10 Tuition Centre)

| Role | Name | Login ID | Password |
| :--- | :--- | :--- | :--- |
| **Master Admin** | Gajavanan R | `Gaja200627` | `GAja27` |
| **Teacher (Maths)** | Meera Nair | `Meer198814` | `MEer14` |
| **Teacher (Science)** | Raghavendra Iyer | `Ragh198522` | `RAgh22` |
| **Teacher (Math & Sci)** | Ananya Krishnan | `Anan199109` | `ANan09` |
| **Student (Batch A)** | Aarav Sharma | `Aara201101` | `AAra01` |
| **New Student (Batch A)** | Kavya Narayanan | `Kavy201129` | `KAvy29` |
| **Student (Batch B)** | Diya Menon | `Diya201201` | `DIya01` |
