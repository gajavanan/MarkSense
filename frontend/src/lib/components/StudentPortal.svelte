<script>
  import { onMount, onDestroy } from 'svelte';
  import { authStore } from '$lib/stores/auth';
  import { activeTheme } from '$lib/stores/theme';
  import {
    usersStore,
    questionsStore,
    topicNotesStore,
    completedTestsStore,
    activePapersStore,
    publishedPapersStore,
    submittedEvaluationsStore
  } from '$lib/stores/centerData';
  import {
    mergeEvaluationsIntoStore,
    roundHalf
  } from '$lib/stores/evaluationStore';
  import {
    computeTopicEstimate,
    generatePracticeRecommendations,
    getStudentAssessments,
    startStudentAssessment,
    saveStudentAnswer,
    submitStudentAttempt,
    submitStudentAssessmentByPaper,
    saveSubmittedEvaluationLocal,
    getStudentAssessmentResult,
    getLocalStudentAttempt,
    saveLocalStudentAttempt
  } from '$lib/api/client';
  import TopicChart from './TopicChart.svelte';
  import StudentLearningInsights from '$lib/components/ai/StudentLearningInsights.svelte';
  import {
    Clock,
    Play,
    Flag,
    ChevronLeft,
    ChevronRight,
    CheckCircle2,
    Sparkles,
    BookOpenCheck,
    Users,
    ClipboardCheck,
    ChevronDown,
    ChevronUp,
    BookMarked,
    AlertCircle
  } from 'lucide-svelte';

  const STORAGE_KEY = 'marksense_active_attempt_v1';

  let view = $state('dashboard'); // 'dashboard' | 'exam'
  let studentTab = $state('overview'); // 'overview' | 'ai_learning'
  let currentIndex = $state(0);

  // Batch & Student inspection controls (defaults to Aarav Sharma STU_A01, Batch A)
  let selectedBatch = $state('Batch A');
  let selectedStudentId = $state('STU_A01');
  let subjectFilter = $state('All'); // 'All' | 'Mathematics' | 'Science'
  let expandedTestId = $state(null);

  // Sync with top navbar role switcher ("Student (Aarav)" or "New Student")
  $effect(() => {
    if ($authStore.role === 'STUDENT' && $authStore.studentId) {
      selectedBatch = $authStore.batch || 'Batch A';
      selectedStudentId = $authStore.studentId;
      expandedTestId = null;
    }
  });

  let batchAStudents = $derived(
    $usersStore.filter((u) => u.role === 'STUDENT' && u.batch === 'Batch A')
  );
  let batchBStudents = $derived(
    $usersStore.filter((u) => u.role === 'STUDENT' && u.batch === 'Batch B')
  );
  let batchStudents = $derived(
    selectedBatch === 'Batch A' ? batchAStudents : batchBStudents
  );
  let selectedStudent = $derived(
    batchStudents.find((s) => s.id === selectedStudentId) || batchStudents[0]
  );

  let filteredTopicHistory = $derived(
    (selectedStudent?.topicHistory || []).filter(
      (t) => subjectFilter === 'All' || t.subject === subjectFilter
    )
  );

  let filteredApprovedQuestions = $derived(
    $questionsStore.filter(
      (q) => q.status === 'APPROVED' && (subjectFilter === 'All' || q.subject === subjectFilter)
    )
  );

  let recommendations = $derived(
    generatePracticeRecommendations(filteredTopicHistory, filteredApprovedQuestions, 8)
  );

  let batchCompletedTests = $derived(
    $completedTestsStore.filter((t) => t.batch === (selectedStudent?.batch || selectedBatch))
  );

  let assessmentSubjectTab = $state('All'); // 'All' | 'Mathematics' | 'Science'
  let activePaperId = $state('PV_2026_MATH_01');
  let apiAssessments = $state([]);
  let evaluatedResult = $state(null);
  let isLoadingResult = $state(false);

  function buildQuestionMeta(item) {
    const qLookup = new Map($questionsStore.map((q) => [q.id, q]));
    const bankQ = qLookup.get(item.question_id || item.qId || item.questionId) || null;
    const correctAns = item.correct_answer || item.answer_key || bankQ?.answerKey || bankQ?.answer_key || '';
    const rawScheme = item.marking_scheme || bankQ?.markingScheme || bankQ?.marking_scheme || [];
    const schemeLines = Array.isArray(rawScheme)
      ? rawScheme.map((st) =>
          typeof st === 'string'
            ? st
            : `${st.step || st.criterion || ''}${st.marks !== undefined ? ` (${st.marks}m)` : ''}`
        )
      : [];
    const modelSol =
      item.model_solution ||
      [
        ...schemeLines.map((s, idx) => `Step ${idx + 1}: ${s}`),
        correctAns ? `Final Answer: ${correctAns}` : ''
      ]
        .filter(Boolean)
        .join('\n');
    const qType = String(item.question_type || item.type || bankQ?.type || 'SHORT').toUpperCase();
    const maxM = Number(item.max_marks ?? item.maxMarks ?? bankQ?.marks ?? 1);
    const awarded =
      item.awarded_marks !== undefined && item.awarded_marks !== null
        ? Number(item.awarded_marks)
        : item.awardedMarks !== undefined && item.awardedMarks !== null
          ? Number(item.awardedMarks)
          : null;
    const isCorrect = awarded !== null && maxM > 0 && awarded >= maxM;
    const isPartial = awarded !== null && awarded > 0 && awarded < maxM;
    const suggestion =
      qType === 'MCQ'
        ? ''
        : item.improvement_suggestion ||
          (isCorrect
            ? `Well-structured CBSE board answer (${awarded}/${maxM}). Keep stating the formula first, showing intermediate steps, and boxing the final answer with units.`
            : `Start by stating the relevant formula/theorem clearly, show intermediate working steps without skipping signs, and box the final answer${correctAns ? ` (${correctAns})` : ''} with SI units for full ${maxM} marks.`);
    return {
      question_id: item.question_id || item.qId || item.questionId,
      question_text: item.question_text || item.prompt || bankQ?.prompt || '',
      subject: item.subject || bankQ?.subject || 'Mathematics',
      topic: item.topic || bankQ?.topic || 'General',
      question_type: qType,
      student_answer: item.student_answer ?? item.typedAnswer ?? item.studentAnswer ?? '',
      correct_answer: correctAns,
      model_solution: modelSol,
      marking_scheme: schemeLines,
      awarded_marks: awarded,
      max_marks: maxM,
      is_correct: isCorrect,
      is_partial: isPartial,
      step_feedback:
        item.step_feedback ||
        item.stepFeedback ||
        item.teacherFeedback ||
        (awarded === null
          ? 'Submitted — awaiting teacher evaluation.'
          : isCorrect
            ? 'Full marks awarded.'
            : awarded === 0
              ? qType === 'MCQ'
                ? `Incorrect option selected. Expected ${correctAns}.`
                : 'No valid working or concept shown'
              : 'Partial credit awarded; review the missing CBSE steps below.'),
      improvement_suggestion: suggestion
    };
  }

  function scoreBadgeMeta(awarded, maxM) {
    if (awarded === null || awarded === undefined) {
      return {
        label: `Pending • —/${maxM} Marks`,
        cls: 'bg-slate-100 text-slate-700 border-slate-300'
      };
    }
    if (awarded >= maxM && maxM > 0) {
      return {
        label: `Correct • ${awarded}/${maxM} Marks`,
        cls: 'bg-emerald-100 text-emerald-800 border-emerald-300'
      };
    }
    if (awarded > 0) {
      return {
        label: `Partial • ${awarded}/${maxM} Marks`,
        cls: 'bg-amber-100 text-amber-800 border-amber-300'
      };
    }
    return {
      label: `Incorrect • 0/${maxM} Marks`,
      cls: 'bg-rose-100 text-rose-800 border-rose-300'
    };
  }

  async function openEvaluatedSheet(paper) {
    if (!paper) return;
    isLoadingResult = true;
    evaluatedResult = null;
    view = 'result';
    const stuId = selectedStudent?.id || selectedStudentId;
    try {
      const remote = await getStudentAssessmentResult(paper.id, stuId);
      if (remote && Array.isArray(remote.questions) && remote.questions.length > 0) {
        evaluatedResult = {
          ...remote,
          questions: remote.questions.map((q) => buildQuestionMeta(q))
        };
        return;
      }
    } catch {
      // fall through to local synthesis
    } finally {
      isLoadingResult = false;
    }
    const localAtt = getLocalStudentAttempt(stuId, paper.id);
    const localQuestions = (paper.questions || []).map((q) =>
      buildQuestionMeta({
        question_id: q.id,
        question_text: q.prompt,
        subject: q.subject || paper.subject,
        topic: q.topic,
        question_type: q.type,
        student_answer: localAtt?.answers?.[q.id] ?? '',
        max_marks: q.marks
      })
    );
    const totalPossible = localQuestions.reduce((acc, q) => acc + q.max_marks, 0);
    evaluatedResult = {
      paper_id: paper.id,
      paper_title: paper.title,
      subject: paper.subject,
      eval_status: paper.attemptStatus === 'FINALIZED' ? 'FINALIZED' : 'PENDING',
      total_awarded: localQuestions.reduce((acc, q) => acc + (q.awarded_marks || 0), 0),
      total_possible: totalPossible,
      questions: localQuestions
    };
  }

  function buildDefaultSubjectPaper(subject, id, title) {
    const approved = $questionsStore.filter((q) => q.status === 'APPROVED' && q.subject === subject);
    const mcqs = approved.filter((q) => q.type === 'MCQ').slice(0, 4);
    const shorts = approved.filter((q) => q.type === 'SHORT').slice(0, 4);
    const longs = approved.filter((q) => q.type === 'LONG').slice(0, 2);
    const picked = [...mcqs, ...shorts, ...longs];
    const totalMarks = picked.reduce((sum, q) => sum + (Number(q.marks) || 0), 0) || 20;
    const durationMinutes = Math.max(15, Math.round(totalMarks * 1.5));
    return {
      id,
      title,
      subject,
      batch: selectedStudent?.batch || selectedBatch,
      totalMarks,
      durationMinutes,
      durationSeconds: durationMinutes * 60,
      questions: picked.map((q, idx) => ({
        id: q.id,
        number: idx + 1,
        subject: q.subject,
        type: q.type,
        marks: q.marks,
        topic: q.topic,
        prompt: q.prompt,
        options: q.options || []
      }))
    };
  }

  function normalizeBatchToken(val) {
    return String(val || '').trim().toLowerCase().replace('batch ', '').trim();
  }

  function batchMatchesStudent(paperBatch, stuBatch) {
    const raw = String(paperBatch || '').trim().toLowerCase();
    if (!raw || raw === 'all' || raw === 'both' || raw === 'both batches' || raw === 'all batches') return true;
    return normalizeBatchToken(paperBatch) === normalizeBatchToken(stuBatch);
  }

  async function refreshAssessments() {
    try {
      const remotePapers = await getStudentAssessments();
      if (Array.isArray(remotePapers)) apiAssessments = remotePapers;
    } catch {
      // Offline / unauthenticated fallback keeps seeded local subject papers
    }
  }

  let availableAssessments = $derived.by(() => {
    const stuBatch = selectedStudent?.batch || selectedBatch;
    const byId = new Map();

    // 1. Papers returned from FastAPI /api/v1/student/assessments (authoritative status & PV_* IDs)
    for (const p of apiAssessments) {
      if (!p || !p.id) continue;
      if (!batchMatchesStudent(p.batch, stuBatch)) continue;
      const durMin = computeEffectiveDurationMinutes(p);
      byId.set(String(p.id), {
        id: String(p.id),
        title: p.title,
        subject: p.subject,
        batch: p.batch,
        totalMarks: p.total_marks,
        durationMinutes: durMin,
        durationSeconds: durMin * 60,
        attemptStatus: p.attempt_status || 'NOT_STARTED',
        canAttempt: p.can_attempt !== undefined ? p.can_attempt : true,
        isPreviousPending: Boolean(p.is_previous_pending),
        attemptId: p.attempt_id || null,
        questions: (p.questions || []).map((q, idx) => ({
          ...q,
          number: idx + 1,
          options: q.options || []
        }))
      });
    }

    // 2. Newly published teacher papers from shared localStorage store (merged without dropping API papers)
    for (const p of Array.isArray($publishedPapersStore) ? $publishedPapersStore : []) {
      if (!p || !p.id) continue;
      const pStatus = String(p.status || 'PUBLISHED').toUpperCase();
      if (pStatus !== 'PUBLISHED') continue;
      if (batchMatchesStudent(p.batch, stuBatch) && !byId.has(String(p.id))) {
        const durMin = computeEffectiveDurationMinutes(p);
        byId.set(String(p.id), {
          ...p,
          id: String(p.id),
          durationMinutes: durMin,
          durationSeconds: durMin * 60,
          attemptStatus: p.attemptStatus || 'NOT_STARTED',
          canAttempt: true
        });
      }
    }

    // 3. Always expose separate CBSE Class 10 Mathematics & Science subject assessments
    if (!Array.from(byId.values()).some((p) => p.id.startsWith('PV_2026_MATH_01'))) {
      byId.set(
        'PV_2026_MATH_01',
        buildDefaultSubjectPaper(
          'Mathematics',
          'PV_2026_MATH_01',
          'CBSE Class 10 Mathematics — Subject Assessment'
        )
      );
    }
    if (!Array.from(byId.values()).some((p) => p.id.startsWith('PV_2026_SCI_01'))) {
      byId.set(
        'PV_2026_SCI_01',
        buildDefaultSubjectPaper(
          'Science',
          'PV_2026_SCI_01',
          'CBSE Class 10 Science — Subject Assessment'
        )
      );
    }

    // Hydrate per-(student_id, paper_id) local attempt status so one student NEVER affects another
    const stuId = selectedStudent?.id || selectedStudentId;
    const rawList = Array.from(byId.values());
    // Trigger reactive recompute whenever attemptState changes
    const _rev = attemptState.answerVersion;
    const _sub = attemptState.submitted;

    return rawList.map((p, idx) => {
      const localAtt = getLocalStudentAttempt(stuId, p.id);
      const sharedSub = $submittedEvaluationsStore.find(
        (s) => s.student_id === stuId && s.paper_id === p.id
      );
      let status = p.attemptStatus || 'NOT_STARTED';
      const sharedStage = String(sharedSub?.eval_status || sharedSub?.status || '').toUpperCase();
      if (sharedStage === 'FINALIZED' || sharedStage === 'UPDATED_FINALIZED' || sharedStage === 'GRADED') {
        status = 'FINALIZED';
      } else if (sharedSub || localAtt?.submitted) {
        status = status === 'FINALIZED' ? 'FINALIZED' : 'SUBMITTED';
      } else if (localAtt?.expiresAt && status === 'NOT_STARTED') {
        status = 'IN_PROGRESS';
      }
      const canAttempt = status === 'NOT_STARTED' || status === 'IN_PROGRESS';
      const isPreviousPending = (p.isPreviousPending || idx > 0) && canAttempt;
      return {
        ...p,
        attemptStatus: status,
        canAttempt,
        isPreviousPending
      };
    });
  });

  let filteredAssessments = $derived(
    availableAssessments.filter((p) => {
      if (assessmentSubjectTab === 'All') return true;
      return p.subject === assessmentSubjectTab || p.subject === 'Mathematics & Science';
    })
  );

  let activeAndPendingAssessments = $derived(
    filteredAssessments.filter((p) => p.canAttempt)
  );
  let completedAssessments = $derived(
    filteredAssessments.filter((p) => !p.canAttempt)
  );
  let previousPendingCount = $derived(
    availableAssessments.filter((p) => p.isPreviousPending).length
  );

  let assignedPaper = $derived(
    availableAssessments.find((p) => p.id === activePaperId) ||
      availableAssessments[0] ||
      $activePapersStore[selectedStudent?.batch || selectedBatch] ||
      $activePapersStore['Batch A']
  );

  function findNoteForTopic(topic) {
    return $topicNotesStore.find((n) => n.topic === topic) || null;
  }

  function switchBatch(nextBatch) {
    selectedBatch = nextBatch;
    const firstInBatch = nextBatch === 'Batch A' ? batchAStudents[0] : batchBStudents[0];
    if (firstInBatch) {
      selectedStudentId = firstInBatch.id;
    }
    expandedTestId = null;
  }

  function toggleTestBreakdown(testId) {
    expandedTestId = expandedTestId === testId ? null : testId;
  }

  function computeTopicLossSummary(items) {
    const lossByTopic = new Map();
    for (const item of items || []) {
      const lost = Number(item.maxMarks) - Number(item.awardedMarks);
      if (lost > 0) {
        lossByTopic.set(item.topic, (lossByTopic.get(item.topic) || 0) + lost);
      }
    }
    return Array.from(lossByTopic.entries()).sort((a, b) => b[1] - a[1]);
  }

  // ----------------- TIMED EXAM RUNNER STATE -----------------
  let attemptState = $state({
    paperId: 'PV_2026_W13',
    expiresAt: null,
    answers: {},
    flagged: {},
    answerVersion: 0,
    submitted: false
  });

  let remainingSeconds = $state(1800);
  let timerInterval = null;

  function normalizeMcqOptions(q) {
    if (!q) return [];
    const rawOpts = q.options;
    let list = [];
    if (Array.isArray(rawOpts)) {
      list = rawOpts.map((o) => String(o ?? '').trim()).filter(Boolean);
    } else if (typeof rawOpts === 'string' && rawOpts.trim()) {
      try {
        const parsed = JSON.parse(rawOpts);
        if (Array.isArray(parsed)) {
          list = parsed.map((o) => String(o ?? '').trim()).filter(Boolean);
        }
      } catch {
        list = rawOpts.split('\n').map((o) => o.trim()).filter(Boolean);
      }
    }
    if (list.length >= 4) return list.slice(0, 4);
    const ans = String(q.correct_answer || q.answer_key || q.answerKey || '').trim();
    const seen = new Set(list.map((o) => o.toLowerCase()));
    if (ans && !seen.has(ans.toLowerCase())) {
      list.unshift(ans);
      seen.add(ans.toLowerCase());
    }
    const fallbacks = [
      'Cannot be determined from the given data',
      'None of the above',
      'Both values are equal to zero',
      'Half of the correct value'
    ];
    for (const d of fallbacks) {
      if (list.length >= 4) break;
      if (!seen.has(d.toLowerCase())) {
        list.push(d);
        seen.add(d.toLowerCase());
      }
    }
    const labels = ['(A)', '(B)', '(C)', '(D)'];
    const hasPrefix = list.some((o) => /^\(?[A-D][).:]/i.test(o));
    return hasPrefix ? list.slice(0, 4) : list.slice(0, 4).map((o, i) => `${labels[i]} ${o}`);
  }

  let currentQuestion = $derived(assignedPaper.questions[currentIndex] || assignedPaper.questions[0]);
  let currentMcqOptions = $derived(
    currentQuestion?.type === 'MCQ' ? normalizeMcqOptions(currentQuestion) : []
  );

  function loadFromStorage() {
    if (typeof window === 'undefined') return;
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed && parsed.expiresAt) {
          attemptState = parsed;
          syncRemaining();
        }
      }
    } catch {
      // ignore storage errors
    }
  }

  function saveToStorage(nextState) {
    if (typeof window === 'undefined') return;
    try {
      const stuId = selectedStudent?.id || selectedStudentId;
      if (stuId && nextState?.paperId) {
        saveLocalStudentAttempt(stuId, nextState.paperId, nextState);
      }
      localStorage.setItem(STORAGE_KEY, JSON.stringify(nextState));
    } catch {
      // ignore storage errors
    }
  }

  function computeEffectiveDurationMinutes(paper) {
    const total = Number(paper?.totalMarks ?? paper?.total_marks ?? 20) || 20;
    const stored = Number(paper?.durationMinutes ?? paper?.duration_minutes ?? 0) || 0;
    const minScaled = Math.max(30, Math.round(total * 1.5));
    if (total >= 40 && stored <= 30) return minScaled;
    return Math.max(stored, minScaled);
  }

  function syncRemaining() {
    if (!attemptState.expiresAt) {
      remainingSeconds = computeEffectiveDurationMinutes(assignedPaper) * 60;
      return;
    }
    const diff = Math.max(0, Math.floor((attemptState.expiresAt - Date.now()) / 1000));
    remainingSeconds = diff;
    if (diff === 0 && attemptState.expiresAt && !attemptState.submitted && view === 'exam') {
      finalizeSubmission(true);
    }
  }

  async function startOrResumeTest(paper = assignedPaper) {
    if (!paper) return;
    if (timerInterval) {
      clearInterval(timerInterval);
      timerInterval = null;
    }

    const effMinutes = computeEffectiveDurationMinutes(paper);
    const targetDurationSec = effMinutes * 60;
    activePaperId = paper.id;

    const stuId = selectedStudent?.id || selectedStudentId;
    const existingForPaper = getLocalStudentAttempt(stuId, paper.id);

    // Completed / finalized papers open directly in read-only review mode (avoid HTTP 409)
    if (!paper.canAttempt) {
      attemptState = {
        attemptId: existingForPaper?.attemptId || paper.attemptId || null,
        paperId: paper.id,
        expiresAt: Date.now(),
        answers: existingForPaper?.answers || {},
        flagged: existingForPaper?.flagged || {},
        answerVersion: existingForPaper?.answerVersion || 0,
        submitted: true
      };
      currentIndex = 0;
      remainingSeconds = 0;
      view = 'exam';
      return;
    }

    let backendAttempt = null;
    try {
      backendAttempt = await startStudentAssessment(paper.id);
    } catch {
      // Offline / local-only paper fallback
    }

    const hasSavedAnswers =
      existingForPaper && Object.keys(existingForPaper.answers || {}).length > 0;
    const isStaleExpired =
      existingForPaper &&
      !existingForPaper.submitted &&
      existingForPaper.expiresAt &&
      existingForPaper.expiresAt <= Date.now() &&
      !hasSavedAnswers;

    let next;
    if (backendAttempt && backendAttempt.id) {
      const serverRemSec =
        typeof backendAttempt.remaining_seconds === 'number' && backendAttempt.remaining_seconds > 0
          ? backendAttempt.remaining_seconds
          : targetDurationSec;
      next = {
        attemptId: backendAttempt.id,
        paperId: paper.id,
        expiresAt:
          backendAttempt.status === 'IN_PROGRESS'
            ? Date.now() + serverRemSec * 1000
            : Date.now(),
        answers: isStaleExpired ? {} : existingForPaper?.answers || {},
        flagged: isStaleExpired ? {} : existingForPaper?.flagged || {},
        answerVersion: isStaleExpired ? 0 : existingForPaper?.answerVersion || 0,
        submitted: backendAttempt.status !== 'IN_PROGRESS'
      };
    } else if (existingForPaper && existingForPaper.expiresAt && !isStaleExpired) {
      next = existingForPaper;
    } else {
      next = {
        attemptId: null,
        paperId: paper.id,
        expiresAt: Date.now() + targetDurationSec * 1000,
        answers: {},
        flagged: {},
        answerVersion: 0,
        submitted: false
      };
    }

    attemptState = next;
    currentIndex = 0;
    saveToStorage(next);
    remainingSeconds = next.submitted
      ? 0
      : Math.max(0, Math.floor((next.expiresAt - Date.now()) / 1000));
    view = 'exam';

    timerInterval = setInterval(() => {
      if (attemptState.expiresAt && !attemptState.submitted && view === 'exam') {
        syncRemaining();
      }
    }, 1000);
  }

  function recordAnswer(qId, value) {
    if (attemptState.submitted) return;
    const nextVersion = (attemptState.answerVersion || 0) + 1;
    const next = {
      ...attemptState,
      answers: { ...attemptState.answers, [qId]: value },
      answerVersion: nextVersion
    };
    attemptState = next;
    saveToStorage(next);

    if (next.attemptId) {
      saveStudentAnswer(next.attemptId, {
        question_id: qId,
        answer_text: String(value ?? ''),
        flagged: Boolean(next.flagged[qId]),
        answer_version: nextVersion
      }).catch(() => {});
    }
  }

  function toggleFlag(qId) {
    if (attemptState.submitted) return;
    const nextVersion = (attemptState.answerVersion || 0) + 1;
    const nextFlagged = !attemptState.flagged[qId];
    const next = {
      ...attemptState,
      flagged: { ...attemptState.flagged, [qId]: nextFlagged },
      answerVersion: nextVersion
    };
    attemptState = next;
    saveToStorage(next);

    if (next.attemptId) {
      saveStudentAnswer(next.attemptId, {
        question_id: qId,
        answer_text: String(next.answers[qId] ?? ''),
        flagged: nextFlagged,
        answer_version: nextVersion
      }).catch(() => {});
    }
  }

  function buildSubmittedEvaluationPayload(paper, attId, answersMap, flaggedMap, submittedAtIso) {
    const stu = selectedStudent;
    const stuId = stu?.id || selectedStudentId;
    const stuName = stu?.name || stuId;
    const stuLogin = stu?.loginId || stu?.login_id || stuId;
    const stuBatch = stu?.batch || selectedBatch;
    const qLookup = new Map($questionsStore.map((item) => [item.id, item]));

    let totalAwarded = 0;
    let totalPossible = 0;

    const questions = (paper.questions || []).map((pq) => {
      const bankQ = qLookup.get(pq.id) || qLookup.get(pq.originalQuestionId) || null;
      const ansText = String(answersMap[pq.id] ?? '');
      const isMcq = pq.type === 'MCQ';
      const maxMarks = Number(pq.marks || bankQ?.marks || 1);
      totalPossible += maxMarks;

      const expected = bankQ?.answerKey || bankQ?.answer_key || '';
      const rawScheme = bankQ?.markingScheme || bankQ?.marking_scheme || [];
      const markingScheme = rawScheme.map((st) =>
        typeof st === 'string'
          ? st
          : `${st.step || st.criterion || ''}${st.marks !== undefined ? ` (${st.marks}m)` : ''}`
      );

      let autoScore = null;
      if (isMcq) {
        const matches = Boolean(expected && ansText.trim().toLowerCase() === expected.trim().toLowerCase());
        autoScore = matches ? maxMarks : 0;
        totalAwarded += autoScore;
      }

      return {
        question_id: pq.id,
        section: isMcq ? 'Section A (MCQ)' : pq.type === 'LONG' ? 'Section C (Long)' : 'Section B (Short)',
        topic: pq.topic || bankQ?.topic || 'General',
        type: pq.type || bankQ?.type || 'SHORT',
        max_marks: maxMarks,
        prompt: pq.prompt || bankQ?.prompt || '',
        question_text: pq.prompt || bankQ?.prompt || '',
        student_answer: ansText,
        selected_option: isMcq ? ansText : null,
        written_answer: isMcq ? null : ansText,
        auto_score: autoScore,
        answer_key: expected,
        correct_answer: expected,
        marking_scheme: markingScheme,
        model_solution: [
          ...markingScheme.map((s, idx) => `Step ${idx + 1}: ${s}`),
          expected ? `Final Answer: ${expected}` : ''
        ]
          .filter(Boolean)
          .join('\n'),
        step_feedback: isMcq
          ? autoScore === maxMarks
            ? 'Correct MCQ option.'
            : `Incorrect option selected. Expected ${expected}.`
          : 'Submitted — awaiting teacher evaluation.',
        improvement_suggestion: isMcq
          ? ''
          : `State the relevant formula/theorem first, show intermediate steps clearly, and box the final answer${expected ? ` (${expected})` : ''} for full ${maxMarks} marks.`,
        ai_suggested_marks: autoScore,
        ai_confidence: null,
        ai_confidence_label: null,
        ai_step_breakdown: null,
        ai_feedback: null,
        awarded_marks: autoScore,
        teacher_feedback: '',
        flagged: Boolean(flaggedMap[pq.id])
      };
    });

    const primaryQ = questions.find((q) => q.type === 'SHORT' || q.type === 'LONG') || questions[0] || {};
    const totalMarks = Number(paper.totalMarks || totalPossible);

    return {
      attempt_id: attId,
      student_id: stuId,
      student_name: stuName,
      student_login_id: stuLogin,
      batch: stuBatch,
      paper_id: paper.id,
      paper_title: paper.title,
      subject: paper.subject,
      total_marks: totalMarks,
      submitted_at: submittedAtIso,
      topic: primaryQ.topic || '',
      question_prompt: primaryQ.prompt || '',
      max_marks: primaryQ.max_marks || 0,
      typed_answer: primaryQ.student_answer || '',
      expected_answer: primaryQ.answer_key || '',
      marking_scheme: primaryQ.marking_scheme || [],
      ai_breakdown: null,
      ai_suggested_marks: primaryQ.ai_suggested_marks ?? null,
      ai_feedback: null,
      missing_steps: [],
      mistakes: [],
      teacher_awarded: primaryQ.awarded_marks ?? null,
      status: 'SUBMITTED',
      eval_status: 'PENDING',
      total_awarded: roundHalf(totalAwarded),
      total_possible: roundHalf(totalPossible || totalMarks),
      questions
    };
  }

  async function finalizeSubmission(isAuto = false) {
    if (attemptState.submitted) return;
    if (!isAuto && typeof window !== 'undefined') {
      const ok = window.confirm('Submit your assessment now? You will not be able to change your answers afterward.');
      if (!ok) return;
    }

    const answersPayload = (assignedPaper.questions || []).map((q) => {
      const rawAns = String(attemptState.answers[q.id] ?? '');
      const isMcq = q.type === 'MCQ';
      return {
        question_id: q.id,
        answer_text: rawAns,
        selected_option: isMcq ? rawAns : null,
        written_answer: isMcq ? null : rawAns,
        flagged: Boolean(attemptState.flagged[q.id])
      };
    });

    let backendResp = null;
    try {
      if (attemptState.attemptId) {
        backendResp = await submitStudentAttempt(attemptState.attemptId, { answers: answersPayload });
      } else if (assignedPaper?.id) {
        backendResp = await submitStudentAssessmentByPaper(assignedPaper.id, { answers: answersPayload });
      }
    } catch {
      // Keep local submission state even if backend is temporarily offline
    }

    const submittedAtIso = backendResp?.submitted_at || new Date().toISOString();
    const resolvedAttemptId = backendResp?.id || attemptState.attemptId || `ATT_LOCAL_${Date.now()}`;

    const submissionRecord = buildSubmittedEvaluationPayload(
      assignedPaper,
      resolvedAttemptId,
      attemptState.answers,
      attemptState.flagged,
      submittedAtIso
    );
    if (backendResp?.status === 'GRADED' && backendResp?.released) {
      submissionRecord.status = 'FINALIZED';
      submissionRecord.eval_status = 'FINALIZED';
    }

    saveSubmittedEvaluationLocal(submissionRecord);
    submittedEvaluationsStore.update((list) => {
      const idx = list.findIndex(
        (s) =>
          s.attempt_id === submissionRecord.attempt_id ||
          (s.student_id === submissionRecord.student_id && s.paper_id === submissionRecord.paper_id)
      );
      if (idx >= 0) {
        const copy = [...list];
        copy[idx] = { ...copy[idx], ...submissionRecord };
        return copy;
      }
      return [submissionRecord, ...list];
    });
    mergeEvaluationsIntoStore([submissionRecord]);

    if (timerInterval) {
      clearInterval(timerInterval);
      timerInterval = null;
    }
    const next = { ...attemptState, attemptId: resolvedAttemptId, submitted: true, submittedAt: submittedAtIso };
    attemptState = next;
    saveToStorage(next);
  }

  function submitAttempt() {
    finalizeSubmission(false);
  }

  function formatMMSS(totalSec) {
    const safe = Math.max(0, Math.floor(Number(totalSec) || 0));
    const hrs = Math.floor(safe / 3600);
    const mins = Math.floor((safe % 3600) / 60);
    const secs = safe % 60;
    if (hrs > 0) {
      return `${String(hrs).padStart(2, '0')}:${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
    }
    return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
  }

  onMount(async () => {
    loadFromStorage();
    await refreshAssessments();
    timerInterval = setInterval(() => {
      if (attemptState.expiresAt && !attemptState.submitted) {
        syncRemaining();
      }
    }, 1000);
  });

  onDestroy(() => {
    if (timerInterval) clearInterval(timerInterval);
  });
</script>

{#if view === 'dashboard'}
  <div class="space-y-6">
    <!-- Student Dashboard Navigation Tabs -->
    <div class="flex flex-wrap gap-2">
      <button
        type="button"
        onclick={() => {
          studentTab = 'overview';
          refreshAssessments();
        }}
        class="px-4 py-2 rounded-lg text-sm font-medium shadow-sm transition-all cursor-pointer {studentTab === 'overview'
          ? 'bg-indigo-600 text-white border border-indigo-600'
          : 'bg-white text-slate-700 border border-slate-200 hover:bg-indigo-50/70 hover:border-indigo-200'}"
      >
        1. My Assessments &amp; Mastery
      </button>
      <button
        type="button"
        onclick={() => (studentTab = 'ai_learning')}
        class="px-4 py-2 rounded-lg text-sm font-medium shadow-sm transition-all cursor-pointer {studentTab === 'ai_learning'
          ? 'bg-purple-600 text-white border border-purple-600'
          : 'bg-white text-slate-700 border border-slate-200 hover:bg-indigo-50/70 hover:border-indigo-200'}"
      >
        2. AI Learning Assistant
      </button>
    </div>

    {#if studentTab === 'ai_learning'}
      <StudentLearningInsights student={selectedStudent} />
    {:else}
    <!-- Student Identity Banner -->
    <div class="rounded-xl border shadow-sm p-4 flex flex-col md:flex-row md:items-center md:justify-between gap-4 {$activeTheme === 'midnight-dark'
      ? 'bg-gradient-to-r from-emerald-950/70 via-slate-900 to-sky-950/70 border-emerald-800/60'
      : 'bg-gradient-to-r from-emerald-50/85 via-white to-sky-50/85 border-emerald-200/80'}">
      <div class="flex items-center gap-3">
        <div class="h-10 w-10 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center shrink-0">
          <Users class="w-5 h-5" />
        </div>
        <div>
          <div class="flex items-center gap-2">
            <h2 class="text-base font-bold text-slate-900">{selectedStudent?.name}</h2>
            <span class="text-xs font-mono bg-slate-100 text-slate-600 px-2 py-0.5 rounded">
              {selectedStudent?.id}
            </span>
            {#if selectedStudent?.isNewStudent}
              <span class="text-[11px] font-semibold bg-amber-100 text-amber-800 px-2 py-0.5 rounded-full">
                New Student
              </span>
            {/if}
          </div>
          <p class="text-xs text-slate-500">
            CBSE Class 10 &bull; Mathematics &amp; Science &bull; {selectedStudent?.batch}
          </p>
        </div>
      </div>
    </div>

    <!-- Unattended Previous-Week Alert Banner -->
    {#if previousPendingCount > 0}
      <div class="rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 flex items-center gap-3 text-amber-900 shadow-xs">
        <AlertCircle class="w-5 h-5 text-amber-600 shrink-0" />
        <p class="text-sm font-medium">
          You have <strong>{previousPendingCount}</strong> unattended test(s) from a previous week. Complete your pending assessment(s) below.
        </p>
      </div>
    {/if}

    <!-- Assigned Assessments with Separate Subject Selector -->
    <div class="space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="flex items-center gap-2">
          <BookOpenCheck class="w-5 h-5 text-indigo-600" />
          <h3 class="text-base font-semibold text-slate-900">
            Active &amp; Pending Assessments ({activeAndPendingAssessments.length})
          </h3>
        </div>
        <div class="inline-flex rounded-lg border border-slate-200 bg-white p-1 shadow-xs">
          {#each [
            { val: 'All', label: 'All Tests' },
            { val: 'Mathematics', label: 'Mathematics' },
            { val: 'Science', label: 'Science' }
          ] as tab}
            <button
              type="button"
              onclick={() => (assessmentSubjectTab = tab.val)}
              class="px-3.5 py-1.5 rounded-md text-xs font-semibold transition-colors cursor-pointer {assessmentSubjectTab === tab.val
                ? tab.val === 'Science'
                  ? 'bg-emerald-600 text-white shadow-xs'
                  : 'bg-indigo-600 text-white shadow-xs'
                : 'text-slate-600 hover:bg-slate-100'}"
            >
              {tab.label}
            </button>
          {/each}
        </div>
      </div>

      {#if activeAndPendingAssessments.length === 0}
        <div class="bg-white rounded-xl border border-slate-200 p-5 text-center text-xs text-slate-500">
          No active or pending tests in this subject right now.
        </div>
      {:else}
        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          {#each activeAndPendingAssessments as paper (paper.id)}
            {@const isSci = paper.subject === 'Science'}
            {@const durMins = computeEffectiveDurationMinutes(paper)}
            <div class="bg-white rounded-xl border shadow-sm p-5 flex flex-col justify-between gap-4 {paper.isPreviousPending ? 'border-amber-300 ring-1 ring-amber-200/70' : isSci ? 'border-emerald-200/90' : 'border-indigo-200/90'}">
              <div class="space-y-2">
                <div class="flex flex-wrap items-center justify-between gap-2">
                  <div class="flex flex-wrap items-center gap-1.5">
                    <span class="text-[11px] font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-full {isSci
                      ? 'bg-emerald-100 text-emerald-800 border border-emerald-200'
                      : 'bg-indigo-100 text-indigo-800 border border-indigo-200'}">
                      {paper.subject}
                    </span>
                    {#if paper.isPreviousPending}
                      <span class="text-[10px] font-bold uppercase tracking-wide px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 border border-amber-300">
                        Pending &bull; Previous Week
                      </span>
                    {/if}
                  </div>
                  <span class="text-[11px] font-mono text-slate-500">{paper.id}</span>
                </div>
                <h4 class="text-base font-bold text-slate-900">{paper.title}</h4>
                <p class="text-xs text-slate-600 font-medium">
                  {paper.questions?.length || 0} Questions &bull; {paper.totalMarks} Marks &bull; {durMins} Minutes
                </p>
              </div>

              <div class="flex items-center justify-between gap-2 pt-3 border-t border-slate-100">
                <span class="text-xs font-semibold {paper.attemptStatus === 'IN_PROGRESS' ? 'text-amber-700' : 'text-slate-500'}">
                  {paper.attemptStatus === 'IN_PROGRESS' ? 'In Progress' : 'Not Started'}
                </span>
                <button
                  type="button"
                  onclick={() => startOrResumeTest(paper)}
                  class="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-semibold text-white shadow-xs transition-colors cursor-pointer {paper.isPreviousPending
                    ? 'bg-amber-600 hover:bg-amber-700'
                    : isSci
                      ? 'bg-emerald-600 hover:bg-emerald-700'
                      : 'bg-indigo-600 hover:bg-indigo-700'}"
                >
                  <Play class="w-3.5 h-3.5" />
                  {paper.attemptStatus === 'IN_PROGRESS'
                    ? 'Resume Attempt'
                    : paper.isPreviousPending
                      ? 'Start Pending Test'
                      : 'Start Test'}
                </button>
              </div>
            </div>
          {/each}
        </div>
      {/if}

      {#if completedAssessments.length > 0}
        <div class="pt-2 space-y-3">
          <h4 class="text-sm font-semibold text-slate-700">
            Completed &amp; Graded History ({completedAssessments.length})
          </h4>
          <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
            {#each completedAssessments as paper (paper.id)}
              {@const isFinal = paper.attemptStatus === 'FINALIZED'}
              {@const durMins = computeEffectiveDurationMinutes(paper)}
              <div class="bg-slate-50 rounded-xl border border-slate-200 p-4 flex flex-col justify-between gap-3">
                <div class="space-y-1">
                  <div class="flex items-center justify-between gap-2">
                    <span class="text-[11px] font-bold px-2 py-0.5 rounded-full {isFinal
                      ? 'bg-emerald-100 text-emerald-800 border border-emerald-200'
                      : 'bg-blue-100 text-blue-800 border border-blue-200'}">
                      {isFinal ? 'Graded & Finalized' : 'Submitted'}
                    </span>
                    <span class="text-[11px] font-mono text-slate-500">{paper.id}</span>
                  </div>
                  <h5 class="text-sm font-bold text-slate-800">{paper.title}</h5>
                  <p class="text-xs text-slate-500">
                    {paper.subject} &bull; {paper.totalMarks} Marks &bull; {durMins} Minutes
                  </p>
                </div>
                <div class="flex justify-end">
                  <button
                    type="button"
                    onclick={() => openEvaluatedSheet(paper)}
                    class="px-3 py-1.5 rounded-lg bg-white border border-slate-300 hover:bg-slate-100 text-slate-700 text-xs font-semibold cursor-pointer"
                  >
                    {isFinal ? 'View Graded Result' : 'View Responses'}
                  </button>
                </div>
              </div>
            {/each}
          </div>
        </div>
      {/if}
    </div>

    <!-- Subject Filter + Mastery Chart + Topic Evidence Summary -->
    <div class="space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <h3 class="text-base font-semibold text-slate-900">Topic Mastery &amp; Evidence Analytics</h3>
        <div class="inline-flex rounded-lg border border-slate-200 bg-white p-1 shadow-xs">
          {#each [
            { val: 'All', label: 'All Subjects' },
            { val: 'Mathematics', label: 'Mathematics' },
            { val: 'Science', label: 'Science' }
          ] as opt}
            <button
              type="button"
              onclick={() => (subjectFilter = opt.val)}
              class="px-3 py-1.5 rounded-md text-xs font-medium cursor-pointer transition-colors {subjectFilter === opt.val
                ? 'bg-indigo-600 text-white'
                : 'text-slate-600 hover:text-slate-900'}"
            >
              {opt.label}
            </button>
          {/each}
        </div>
      </div>

      <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div class="lg:col-span-2 bg-white rounded-xl border border-slate-200 shadow-sm p-5">
          <h4 class="text-sm font-semibold text-slate-800 mb-4">
            Topic Mastery Overview ({subjectFilter === 'All' ? 'Mathematics & Science' : subjectFilter})
          </h4>
          <TopicChart topicHistory={filteredTopicHistory} />
        </div>

        <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-3">
          <h4 class="text-sm font-semibold text-slate-800">Topic Evidence Summary</h4>
          <div class="space-y-2.5 max-h-72 overflow-y-auto pr-1">
            {#each filteredTopicHistory as item (item.topic)}
              {@const est = computeTopicEstimate(item)}
              <div class="p-3 rounded-lg border border-slate-200 bg-slate-50/70">
                <div class="flex items-center justify-between gap-2">
                  <div>
                    <div class="text-sm font-semibold text-slate-900">{item.topic}</div>
                    <div class="text-[11px] text-slate-400">{item.subject}</div>
                  </div>
                  <span
                    class="text-xs font-bold px-2 py-0.5 rounded-full shrink-0 {est.estimatePercent === null
                      ? 'bg-slate-200 text-slate-600'
                      : est.estimatePercent < 50
                        ? 'bg-rose-100 text-rose-700'
                        : est.estimatePercent < 70
                          ? 'bg-amber-100 text-amber-700'
                          : 'bg-emerald-100 text-emerald-700'}"
                  >
                    {est.displayLabel}
                  </span>
                </div>
                <p class="text-xs text-slate-500 mt-1">
                  {#if est.estimatePercent === null}
                    No evidence yet (0 graded questions)
                  {:else}
                    {item.earned}/{item.possible} marks &bull; {item.gradedQuestions} graded questions &bull; {item.attempts} attempts
                  {/if}
                </p>
              </div>
            {/each}
          </div>
        </div>
      </div>
    </div>

    <!-- Completed Batch Tests (6) with Inline Step-by-Step Breakdown -->
    <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div class="flex items-center gap-2">
          <ClipboardCheck class="w-5 h-5 text-indigo-600" />
          <h3 class="text-base font-semibold text-slate-900">
            Completed Batch Tests ({batchCompletedTests.length}) &mdash; {selectedStudent?.batch}
          </h3>
        </div>
        <span class="text-xs text-slate-500">Click any test to inspect question-level marks &amp; step feedback</span>
      </div>

      <div class="space-y-3">
        {#each batchCompletedTests as test (test.id)}
          {@const stuAttempt = test.attemptsByStudent[selectedStudent?.id]}
          {@const isExpanded = expandedTestId === test.id}
          {@const lossSummary = stuAttempt ? computeTopicLossSummary(stuAttempt.items) : []}

          <div class="rounded-xl border border-slate-200 overflow-hidden">
            <button
              type="button"
              onclick={() => toggleTestBreakdown(test.id)}
              class="w-full p-4 bg-slate-50/70 hover:bg-slate-100/70 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 text-left transition-colors cursor-pointer"
            >
              <div>
                <div class="flex flex-wrap items-center gap-2">
                  <span class="text-xs font-mono font-bold bg-slate-200 text-slate-700 px-2 py-0.5 rounded">{test.id}</span>
                  <span class="text-xs font-medium text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded">{test.subject}</span>
                  <span class="text-xs text-slate-500">{test.date}</span>
                </div>
                <div class="text-sm font-semibold text-slate-900 mt-1">{test.title}</div>
              </div>

              <div class="flex items-center gap-3 shrink-0">
                {#if stuAttempt}
                  <span class="text-sm font-bold px-3 py-1 rounded-full {stuAttempt.totalScore >= 14
                    ? 'bg-emerald-100 text-emerald-800'
                    : stuAttempt.totalScore >= 10
                      ? 'bg-amber-100 text-amber-800'
                      : 'bg-rose-100 text-rose-800'}">
                    {stuAttempt.totalScore} / {stuAttempt.maxMarks}
                  </span>
                {:else}
                  <span class="text-xs font-medium bg-slate-200 text-slate-600 px-3 py-1 rounded-full">
                    Not attempted yet
                  </span>
                {/if}
                {#if isExpanded}
                  <ChevronUp class="w-4 h-4 text-slate-500" />
                {:else}
                  <ChevronDown class="w-4 h-4 text-slate-500" />
                {/if}
              </div>
            </button>

            {#if isExpanded}
              <div class="p-4 bg-white border-t border-slate-200 space-y-4">
                {#if !stuAttempt}
                  <p class="text-xs text-slate-500">
                    {selectedStudent?.name} joined recently and has not attempted {test.title} yet.
                  </p>
                {:else}
                  {#if lossSummary.length > 0}
                    <div class="bg-rose-50 border border-rose-200 rounded-lg p-3 space-y-1">
                      <div class="flex items-center gap-1.5 text-xs font-semibold text-rose-800">
                        <AlertCircle class="w-4 h-4" />
                        Topics Causing Mark Loss in This Test:
                      </div>
                      <div class="flex flex-wrap gap-2 pt-1">
                        {#each lossSummary as [topicName, marksLost]}
                          <span class="text-xs bg-white border border-rose-200 text-rose-700 px-2.5 py-0.5 rounded-full font-medium">
                            {topicName}: -{marksLost}m
                          </span>
                        {/each}
                      </div>
                    </div>
                  {/if}

                  <div class="space-y-3">
                    {#each stuAttempt.items as rawItem, qIdx (rawItem.qId || rawItem.question_id)}
                      {@const item = buildQuestionMeta(rawItem)}
                      {@const sBadge = scoreBadgeMeta(item.awarded_marks, item.max_marks)}
                      {@const isWritten = item.question_type === 'SHORT' || item.question_type === 'LONG'}
                      {@const needsSolution = item.awarded_marks !== null && item.awarded_marks < item.max_marks}
                      <div class="p-4 rounded-xl border border-slate-200 text-xs space-y-2.5 bg-white">
                        <div class="flex flex-wrap items-center justify-between gap-2">
                          <div class="flex flex-wrap items-center gap-2">
                            <span class="font-bold text-slate-800">Q{qIdx + 1} ({item.question_id})</span>
                            <span class="text-indigo-700 font-medium bg-indigo-50 px-2 py-0.5 rounded">{item.topic}</span>
                            <span class="text-slate-500">{item.question_type}</span>
                          </div>
                          <span class="font-bold px-2.5 py-0.5 rounded-full border {sBadge.cls}">
                            {sBadge.label}
                          </span>
                        </div>

                        <p class="text-slate-900 font-semibold text-sm">{item.question_text}</p>

                        <div class="text-slate-700 bg-slate-50 p-2.5 rounded-lg border border-slate-200">
                          <span class="font-semibold text-slate-700">Typed Answer:</span>
                          <pre class="whitespace-pre-wrap font-sans mt-0.5">{item.student_answer || '(No answer submitted)'}</pre>
                        </div>

                        {#if needsSolution}
                          <div class="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-950 space-y-1.5">
                            <p class="font-bold text-emerald-800">Correct Answer &amp; Step-by-Step Solution</p>
                            <p><strong>Correct Answer:</strong> {item.correct_answer || 'Refer to CBSE marking scheme below.'}</p>
                            {#if item.model_solution || item.marking_scheme.length > 0}
                              <div>
                                <p class="font-semibold text-emerald-900">CBSE Step-by-Step Solution:</p>
                                <pre class="whitespace-pre-wrap font-sans text-emerald-900 mt-0.5">{item.model_solution || item.marking_scheme.join('\n')}</pre>
                              </div>
                            {/if}
                          </div>
                        {/if}

                        <div class="text-slate-700 bg-indigo-50/40 p-2.5 rounded-lg border border-indigo-100">
                          <span class="font-semibold text-indigo-800">Step Feedback:</span> {item.step_feedback}
                        </div>

                        {#if isWritten && item.improvement_suggestion}
                          <div class="p-3 rounded-lg bg-purple-50/70 border border-purple-200 text-purple-950 space-y-1">
                            <p class="font-bold text-purple-800">Written Answer Suggestion</p>
                            <p class="leading-relaxed">{item.improvement_suggestion}</p>
                            {#if needsSolution && item.marking_scheme.length > 0}
                              <p class="text-[11px] text-purple-800 pt-1">
                                <strong>Key CBSE steps for full {item.max_marks} marks:</strong> {item.marking_scheme.join(' • ')}
                              </p>
                            {/if}
                          </div>
                        {/if}
                      </div>
                    {/each}
                  </div>
                {/if}
              </div>
            {/if}
          </div>
        {/each}
      </div>
    </div>

    <!-- Recommended Practice Next (With Reasons + Teacher Topic Revision Note) -->
    <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-4">
      <div class="flex items-center gap-2">
        <Sparkles class="w-5 h-5 text-indigo-600" />
        <h3 class="text-base font-semibold text-slate-900">Recommended Practice Next (With Reasons &amp; Teacher Revision Notes)</h3>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
        {#each recommendations as rec, idx (rec.question.id)}
          {@const matchingNote = findNoteForTopic(rec.topic)}
          <div class="p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-3 flex flex-col justify-between">
            <div class="space-y-2">
              <div class="flex items-center justify-between">
                <span class="text-xs font-bold text-indigo-700">
                  #{idx + 1} &bull; {rec.question.subject} &bull; {rec.topic}
                </span>
                <span class="text-xs font-medium text-slate-600">
                  {rec.question.difficulty} &bull; {rec.question.marks}m ({rec.question.id})
                </span>
              </div>
              <p class="text-sm font-medium text-slate-900">{rec.question.prompt}</p>
              <p class="text-xs text-slate-700 bg-white p-2.5 rounded-lg border border-slate-200">
                {rec.reason}
              </p>
            </div>

            {#if matchingNote}
              <div class="bg-indigo-50/60 border border-indigo-200 rounded-lg p-3 space-y-1.5 text-xs">
                <div class="flex items-center justify-between gap-2 text-indigo-900 font-semibold">
                  <span class="inline-flex items-center gap-1">
                    <BookMarked class="w-3.5 h-3.5 text-indigo-600" />
                    Note: {matchingNote.title}
                  </span>
                  <span class="text-[11px] font-normal text-indigo-700">By {matchingNote.authorName}</span>
                </div>
                <p class="text-slate-700"><span class="font-semibold">Rule / Formula:</span> {matchingNote.formulaOrRule}</p>
                <p class="text-amber-900 bg-amber-50/90 px-2 py-1 rounded border border-amber-200">
                  <span class="font-semibold">Avoid Mistake:</span> {matchingNote.commonMistakeToAvoid}
                </p>
              </div>
            {/if}
          </div>
        {/each}
      </div>
    </div>
    {/if}
  </div>
{:else if view === 'result'}
  <!-- EVALUATED ANSWER SHEET VIEW -->
  <div class="space-y-6">
    <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-5 flex flex-wrap items-center justify-between gap-4">
      <div>
        <h2 class="text-lg font-bold text-slate-900">
          {evaluatedResult?.paper_title || 'Evaluated Answer Sheet'}
        </h2>
        <p class="text-xs text-slate-500 mt-0.5">
          {evaluatedResult?.subject || ''} &bull; {evaluatedResult?.paper_id || ''} &bull;
          {evaluatedResult?.eval_status === 'FINALIZED' ? 'Graded & Finalized' : 'Submitted / Pending Final Release'}
        </p>
      </div>
      <div class="flex items-center gap-3">
        {#if evaluatedResult}
          <span class="px-3.5 py-1.5 rounded-lg bg-slate-900 text-white text-sm font-bold">
            Score: {evaluatedResult.total_awarded} / {evaluatedResult.total_possible} Marks
          </span>
        {/if}
        <button
          type="button"
          onclick={() => (view = 'dashboard')}
          class="text-sm text-slate-600 hover:text-slate-900 px-3 py-2 rounded-lg border border-slate-200 cursor-pointer"
        >
          Back to Dashboard
        </button>
      </div>
    </div>

    {#if isLoadingResult}
      <div class="bg-white rounded-xl border border-slate-200 p-8 text-center text-sm text-slate-500">
        Loading evaluated answer sheet...
      </div>
    {:else if evaluatedResult && evaluatedResult.questions?.length > 0}
      <div class="space-y-4">
        {#each evaluatedResult.questions as rawQ, qIdx (rawQ.question_id)}
          {@const q = buildQuestionMeta(rawQ)}
          {@const badge = scoreBadgeMeta(q.awarded_marks, q.max_marks)}
          {@const isWritten = q.question_type === 'SHORT' || q.question_type === 'LONG'}
          {@const needsSolution = q.awarded_marks !== null && q.awarded_marks < q.max_marks}
          <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-3 text-xs">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <div class="flex flex-wrap items-center gap-2">
                <span class="font-bold bg-slate-100 text-slate-800 px-2 py-0.5 rounded">Q{qIdx + 1} ({q.question_id})</span>
                <span class="text-indigo-700 font-medium bg-indigo-50 px-2 py-0.5 rounded">{q.subject} &bull; {q.topic}</span>
                <span class="text-slate-500">{q.question_type}</span>
              </div>
              <span class="font-bold px-2.5 py-1 rounded-full border {badge.cls}">
                {badge.label}
              </span>
            </div>

            <p class="text-sm font-semibold text-slate-900">{q.question_text}</p>

            <div class="p-3 rounded-lg bg-slate-50 border border-slate-200">
              <p class="font-bold text-slate-700 mb-1">Typed Answer</p>
              <pre class="whitespace-pre-wrap font-sans text-slate-800">{q.student_answer || '(No answer submitted)'}</pre>
            </div>

            {#if needsSolution}
              <div class="p-3.5 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-950 space-y-1.5">
                <p class="font-bold text-emerald-800">Correct Answer &amp; Step-by-Step Solution</p>
                <p><strong>Correct Answer:</strong> {q.correct_answer || 'Refer to CBSE step solution below.'}</p>
                {#if q.model_solution || q.marking_scheme.length > 0}
                  <div>
                    <p class="font-semibold text-emerald-900">CBSE Step-by-Step Solution:</p>
                    <pre class="whitespace-pre-wrap font-sans text-emerald-900 mt-0.5">{q.model_solution || q.marking_scheme.join('\n')}</pre>
                  </div>
                {/if}
              </div>
            {/if}

            <div class="p-3 rounded-lg bg-indigo-50/40 border border-indigo-100 text-slate-800">
              <span class="font-bold text-indigo-900">Step Feedback:</span> {q.step_feedback}
            </div>

            {#if isWritten && q.improvement_suggestion}
              <div class="p-3.5 rounded-lg bg-purple-50/70 border border-purple-200 text-purple-950 space-y-1">
                <p class="font-bold text-purple-800">Written Answer Suggestion</p>
                <p class="leading-relaxed">{q.improvement_suggestion}</p>
                {#if needsSolution && q.marking_scheme.length > 0}
                  <p class="text-[11px] text-purple-800 pt-1">
                    <strong>Key CBSE steps for full {q.max_marks} marks:</strong> {q.marking_scheme.join(' • ')}
                  </p>
                {/if}
              </div>
            {/if}
          </div>
        {/each}
      </div>
    {:else}
      <div class="bg-white rounded-xl border border-slate-200 p-8 text-center text-sm text-slate-500">
        No evaluated responses available yet for this assessment.
      </div>
    {/if}
  </div>
{:else}
  <!-- TIMED EXAM RUNNER VIEW -->
  <div class="space-y-6">
    <!-- Top Exam Bar -->
    <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-4 flex flex-wrap items-center justify-between gap-4">
      <div>
        <h2 class="text-base font-bold text-slate-900">{assignedPaper.title}</h2>
        <p class="text-xs text-slate-500">
          Question {currentIndex + 1} of {assignedPaper.questions.length} &bull;
          <span class="text-emerald-600 font-medium">Saved</span>
        </p>
      </div>

      <div class="flex items-center gap-3">
        <div
          class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg font-mono text-sm font-bold {remainingSeconds < 60
            ? 'bg-rose-100 text-rose-700 border border-rose-300 animate-pulse'
            : remainingSeconds < 300
              ? 'bg-amber-100 text-amber-800 border border-amber-300'
              : 'bg-slate-100 text-slate-800'}"
        >
          <Clock class="w-4 h-4" />
          {formatMMSS(remainingSeconds)}
        </div>

        {#if !attemptState.submitted}
          <button
            type="button"
            onclick={submitAttempt}
            class="bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-medium px-4 py-2 rounded-lg cursor-pointer"
          >
            Submit Assessment
          </button>
        {/if}

        <button
          type="button"
          onclick={() => (view = 'dashboard')}
          class="text-sm text-slate-600 hover:text-slate-900 px-3 py-2 rounded-lg border border-slate-200 cursor-pointer"
        >
          Back to Dashboard
        </button>
      </div>
    </div>

    {#if attemptState.submitted}
      <div class="bg-emerald-50 border border-emerald-200 rounded-xl p-5 flex items-center gap-3 text-emerald-900">
        <CheckCircle2 class="w-6 h-6 text-emerald-600 shrink-0" />
        <div>
          <p class="font-semibold text-sm">Assessment Submitted — Objective MCQs auto-scored; written responses queued for teacher evaluation</p>
          <p class="text-xs text-emerald-700 mt-0.5">
            Your answers are now locked in read-only review mode.
          </p>
        </div>
      </div>
    {/if}

    <div class="grid grid-cols-1 lg:grid-cols-4 gap-6">
      <!-- Question Area -->
      <div class="lg:col-span-3 bg-white rounded-xl border border-slate-200 shadow-sm p-6 space-y-5">
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-2">
            <span class="text-xs font-bold bg-indigo-50 text-indigo-700 px-2.5 py-1 rounded">
              Q{currentQuestion.number} &bull; {currentQuestion.type}
            </span>
            <span class="text-xs text-slate-500">
              {currentQuestion.subject} &bull; {currentQuestion.topic} &bull; {currentQuestion.marks} Mark(s)
            </span>
          </div>
          <button
            type="button"
            disabled={attemptState.submitted}
            onclick={() => toggleFlag(currentQuestion.id)}
            class="inline-flex items-center gap-1.5 text-xs font-medium px-3 py-1.5 rounded-lg border cursor-pointer {attemptState.flagged[currentQuestion.id]
              ? 'bg-amber-50 border-amber-300 text-amber-800'
              : 'bg-white border-slate-200 text-slate-600 hover:bg-slate-50'}"
          >
            <Flag class="w-3.5 h-3.5" />
            {attemptState.flagged[currentQuestion.id] ? 'Flagged for Review' : 'Flag for Review'}
          </button>
        </div>

        <p class="text-base font-medium text-slate-900">{currentQuestion.prompt}</p>

        {#if currentQuestion.type === 'MCQ'}
          <div class="space-y-2.5">
            {#each currentMcqOptions as opt}
              {@const selected = attemptState.answers[currentQuestion.id] === opt}
              <label
                class="flex items-center gap-3 p-3.5 rounded-xl border cursor-pointer transition-colors {selected
                  ? 'border-indigo-600 bg-indigo-50/50'
                  : 'border-slate-200 hover:bg-slate-50'}"
              >
                <input
                  type="radio"
                  name="q-{currentQuestion.id}"
                  value={opt}
                  checked={selected}
                  disabled={attemptState.submitted}
                  onchange={() => recordAnswer(currentQuestion.id, opt)}
                  class="text-indigo-600"
                />
                <span class="text-sm text-slate-800">{opt}</span>
              </label>
            {/each}
          </div>
        {:else}
          <div>
            <label for="written-ans" class="block text-xs font-medium text-slate-600 mb-1.5">
              Type Your Written Solution (step-by-step)
            </label>
            <textarea
              id="written-ans"
              rows="5"
              disabled={attemptState.submitted}
              value={attemptState.answers[currentQuestion.id] ?? ''}
              oninput={(e) => recordAnswer(currentQuestion.id, e.currentTarget.value)}
              placeholder="Type your stepwise solution here..."
              class="w-full rounded-xl border border-slate-300 p-3 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
            ></textarea>
          </div>
        {/if}

        <div class="flex items-center justify-between pt-2 border-t border-slate-100">
          <button
            type="button"
            disabled={currentIndex === 0}
            onclick={() => (currentIndex -= 1)}
            class="inline-flex items-center gap-1 px-4 py-2 rounded-lg text-sm font-medium border border-slate-200 disabled:opacity-40 cursor-pointer"
          >
            <ChevronLeft class="w-4 h-4" />
            Previous
          </button>
          <button
            type="button"
            disabled={currentIndex === assignedPaper.questions.length - 1}
            onclick={() => (currentIndex += 1)}
            class="inline-flex items-center gap-1 px-4 py-2 rounded-lg text-sm font-medium bg-indigo-600 text-white disabled:opacity-40 cursor-pointer"
          >
            Next
            <ChevronRight class="w-4 h-4" />
          </button>
        </div>
      </div>

      <!-- 1-10 Question Palette -->
      <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-5 h-fit space-y-4">
        <h3 class="text-sm font-semibold text-slate-900">Question Palette</h3>
        <div class="grid grid-cols-5 gap-2">
          {#each assignedPaper.questions as q, idx (q.id)}
            {@const answered = Boolean(attemptState.answers[q.id] && String(attemptState.answers[q.id]).trim() !== '')}
            {@const isFlagged = Boolean(attemptState.flagged[q.id])}
            {@const isCurrent = idx === currentIndex}
            <button
              type="button"
              onclick={() => (currentIndex = idx)}
              class="relative h-10 rounded-lg text-xs font-bold transition-all cursor-pointer {isCurrent
                ? 'ring-2 ring-indigo-600 ring-offset-1'
                : ''} {answered
                ? 'bg-emerald-500 text-white'
                : 'bg-slate-100 text-slate-700 hover:bg-slate-200'}"
            >
              {q.number}
              {#if isFlagged}
                <span class="absolute -top-1 -right-1 w-3 h-3 rounded-full bg-amber-400 border-2 border-white"></span>
              {/if}
            </button>
          {/each}
        </div>
        <div class="text-xs text-slate-500 space-y-1 pt-2 border-t border-slate-100">
          <div class="flex items-center gap-2">
            <span class="w-3 h-3 rounded bg-emerald-500 inline-block"></span> Answered
          </div>
          <div class="flex items-center gap-2">
            <span class="w-3 h-3 rounded-full bg-amber-400 inline-block"></span> Flagged for Review
          </div>
        </div>
      </div>
    </div>
  </div>
{/if}
