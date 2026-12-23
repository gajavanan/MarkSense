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
    publishedPapersStore
  } from '$lib/stores/centerData';
  import {
    computeTopicEstimate,
    generatePracticeRecommendations,
    getStudentAssessments
  } from '$lib/api/client';
  import TopicChart from './TopicChart.svelte';
  import StudentLearningInsights from '$lib/components/ai/StudentLearningInsights.svelte';
  import {
    Clock,
    Play,
    RotateCcw,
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

  function buildDefaultSubjectPaper(subject, id, title) {
    const approved = $questionsStore.filter((q) => q.status === 'APPROVED' && q.subject === subject);
    const mcqs = approved.filter((q) => q.type === 'MCQ' && q.marks === 1).slice(0, 4);
    const shorts = approved.filter((q) => q.type === 'SHORT' && q.marks === 2).slice(0, 4);
    const longs = approved.filter((q) => q.type === 'LONG' && q.marks === 4).slice(0, 2);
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

  let availableAssessments = $derived.by(() => {
    const stuBatch = selectedStudent?.batch || selectedBatch;
    const byId = new Map();

    // 1. Newly published teacher papers from localStorage store
    for (const p of $publishedPapersStore) {
      if (p.batch === stuBatch || p.batch === 'Both' || p.batch === 'Both Batches') {
        const durMin = Number(p.durationMinutes) || Math.max(15, Math.round((Number(p.totalMarks) || 20) * 1.5));
        byId.set(p.id, {
          ...p,
          durationMinutes: durMin,
          durationSeconds: Number(p.durationSeconds) || durMin * 60
        });
      }
    }

    // 2. Papers returned from FastAPI /api/v1/student/assessments
    for (const p of apiAssessments) {
      const durMin = Number(p.duration_minutes) || Math.max(15, Math.round((Number(p.total_marks) || 20) * 1.5));
      if (!byId.has(p.id)) {
        byId.set(p.id, {
          id: p.id,
          title: p.title,
          subject: p.subject,
          batch: p.batch,
          totalMarks: p.total_marks,
          durationMinutes: durMin,
          durationSeconds: durMin * 60,
          questions: (p.questions || []).map((q, idx) => ({
            ...q,
            number: idx + 1,
            options: q.options || []
          }))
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

    return Array.from(byId.values());
  });

  let filteredAssessments = $derived(
    availableAssessments.filter((p) => {
      if (assessmentSubjectTab === 'All') return true;
      return p.subject === assessmentSubjectTab || p.subject === 'Mathematics & Science';
    })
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

  let currentQuestion = $derived(assignedPaper.questions[currentIndex] || assignedPaper.questions[0]);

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
      localStorage.setItem(STORAGE_KEY, JSON.stringify(nextState));
      if (nextState?.paperId) {
        localStorage.setItem(`${STORAGE_KEY}_${nextState.paperId}`, JSON.stringify(nextState));
      }
    } catch {
      // ignore storage errors
    }
  }

  function syncRemaining() {
    if (!attemptState.expiresAt) {
      remainingSeconds = assignedPaper.durationSeconds;
      return;
    }
    const diff = Math.max(0, Math.floor((attemptState.expiresAt - Date.now()) / 1000));
    remainingSeconds = diff;
    if (diff === 0 && !attemptState.submitted && view === 'exam') {
      submitAttempt();
    }
  }

  function startOrResumeTest(paper = assignedPaper) {
    if (!paper) return;
    const targetDurationSec =
      Number(paper.durationSeconds) ||
      (Number(paper.durationMinutes) ? Number(paper.durationMinutes) * 60 : 1800);

    const switchedPaper = activePaperId !== paper.id || attemptState.paperId !== paper.id;
    activePaperId = paper.id;

    if (switchedPaper || !attemptState.expiresAt) {
      let existingForPaper = null;
      if (typeof window !== 'undefined') {
        try {
          const saved = localStorage.getItem(`${STORAGE_KEY}_${paper.id}`);
          if (saved) existingForPaper = JSON.parse(saved);
        } catch {
          // ignore
        }
      }
      const next =
        existingForPaper && existingForPaper.expiresAt
          ? existingForPaper
          : {
              paperId: paper.id,
              expiresAt: Date.now() + targetDurationSec * 1000,
              answers: {},
              flagged: {},
              answerVersion: 0,
              submitted: false
            };
      attemptState = next;
      currentIndex = 0;
      saveToStorage(next);
      if (typeof window !== 'undefined') {
        try {
          localStorage.setItem(`${STORAGE_KEY}_${paper.id}`, JSON.stringify(next));
        } catch {
          // ignore
        }
      }
    }
    syncRemaining();
    view = 'exam';
  }

  function recordAnswer(qId, value) {
    if (attemptState.submitted) return;
    const next = {
      ...attemptState,
      answers: { ...attemptState.answers, [qId]: value },
      answerVersion: attemptState.answerVersion + 1
    };
    attemptState = next;
    saveToStorage(next);
  }

  function toggleFlag(qId) {
    if (attemptState.submitted) return;
    const next = {
      ...attemptState,
      flagged: { ...attemptState.flagged, [qId]: !attemptState.flagged[qId] }
    };
    attemptState = next;
    saveToStorage(next);
  }

  function submitAttempt() {
    const next = { ...attemptState, submitted: true };
    attemptState = next;
    saveToStorage(next);
  }

  function resetDemoAttempt() {
    if (typeof window !== 'undefined') {
      localStorage.removeItem(STORAGE_KEY);
    }
    attemptState = {
      paperId: assignedPaper.id,
      expiresAt: null,
      answers: {},
      flagged: {},
      answerVersion: 0,
      submitted: false
    };
    remainingSeconds = assignedPaper.durationSeconds;
    currentIndex = 0;
    view = 'dashboard';
  }

  function formatMMSS(totalSec) {
    const mins = Math.floor(totalSec / 60);
    const secs = totalSec % 60;
    return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
  }

  onMount(async () => {
    loadFromStorage();
    try {
      const remotePapers = await getStudentAssessments();
      if (Array.isArray(remotePapers)) apiAssessments = remotePapers;
    } catch {
      // Offline / unauthenticated fallback keeps seeded local subject papers
    }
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
        onclick={() => (studentTab = 'overview')}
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

    <!-- Assigned Assessments with Separate Subject Selector -->
    <div class="space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="flex items-center gap-2">
          <BookOpenCheck class="w-5 h-5 text-indigo-600" />
          <h3 class="text-base font-semibold text-slate-900">
            Assigned Assessments ({selectedStudent?.batch})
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

      <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
        {#each filteredAssessments as paper (paper.id)}
          {@const isSci = paper.subject === 'Science'}
          {@const isCurrent = attemptState.paperId === paper.id}
          {@const durMins = paper.durationMinutes || Math.round((paper.durationSeconds || 1800) / 60)}
          <div class="bg-white rounded-xl border shadow-sm p-5 flex flex-col justify-between gap-4 {isSci ? 'border-emerald-200/90' : 'border-indigo-200/90'}">
            <div class="space-y-2">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <span class="text-[11px] font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-full {isSci
                  ? 'bg-emerald-100 text-emerald-800 border border-emerald-200'
                  : 'bg-indigo-100 text-indigo-800 border border-indigo-200'}">
                  {paper.subject}
                </span>
                <span class="text-[11px] font-mono text-slate-500">{paper.id}</span>
              </div>
              <h4 class="text-base font-bold text-slate-900">{paper.title}</h4>
              <p class="text-xs text-slate-600 font-medium">
                {paper.questions?.length || 0} Questions &bull; {paper.totalMarks} Marks &bull; {durMins} Minutes
              </p>
            </div>

            <div class="flex items-center justify-between gap-2 pt-3 border-t border-slate-100">
              <span class="text-xs font-semibold {isCurrent && attemptState.submitted
                ? 'text-emerald-700'
                : isCurrent && attemptState.expiresAt
                  ? 'text-amber-700'
                  : 'text-slate-500'}">
                {isCurrent && attemptState.submitted
                  ? 'Submitted'
                  : isCurrent && attemptState.expiresAt
                    ? 'In Progress'
                    : 'Not Started'}
              </span>
              <button
                type="button"
                onclick={() => startOrResumeTest(paper)}
                class="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-semibold text-white shadow-xs transition-colors cursor-pointer {isSci
                  ? 'bg-emerald-600 hover:bg-emerald-700'
                  : 'bg-indigo-600 hover:bg-indigo-700'}"
              >
                <Play class="w-3.5 h-3.5" />
                {isCurrent && attemptState.expiresAt && !attemptState.submitted
                  ? 'Resume Attempt'
                  : isCurrent && attemptState.submitted
                    ? 'View Attempt'
                    : 'Start Test'}
              </button>
            </div>
          </div>
        {/each}
      </div>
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

                  <div class="space-y-2.5">
                    {#each stuAttempt.items as item, qIdx (item.qId)}
                      <div class="p-3 rounded-lg border border-slate-200 text-xs space-y-1.5">
                        <div class="flex flex-wrap items-center justify-between gap-2">
                          <div class="flex items-center gap-2">
                            <span class="font-bold text-slate-800">Q{qIdx + 1} ({item.qId})</span>
                            <span class="text-indigo-700 font-medium bg-indigo-50 px-2 py-0.5 rounded">{item.topic}</span>
                            <span class="text-slate-500">{item.type}</span>
                          </div>
                          <span class="font-bold px-2 py-0.5 rounded {item.awardedMarks === item.maxMarks
                            ? 'bg-emerald-100 text-emerald-700'
                            : item.awardedMarks === 0
                              ? 'bg-rose-100 text-rose-700'
                              : 'bg-amber-100 text-amber-700'}">
                            {item.awardedMarks} / {item.maxMarks} marks
                          </span>
                        </div>
                        <p class="text-slate-900 font-medium">{item.prompt}</p>
                        <div class="text-slate-600 bg-slate-50 p-2 rounded border border-slate-100">
                          <span class="font-semibold text-slate-700">Typed Answer:</span> {item.typedAnswer}
                        </div>
                        <div class="text-slate-700 bg-indigo-50/40 p-2 rounded border border-indigo-100">
                          <span class="font-semibold text-indigo-800">Step Feedback:</span> {item.stepFeedback}
                        </div>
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
{:else}
  <!-- TIMED EXAM RUNNER VIEW -->
  <div class="space-y-6">
    <!-- Top Exam Bar -->
    <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-4 flex flex-wrap items-center justify-between gap-4">
      <div>
        <h2 class="text-base font-bold text-slate-900">{assignedPaper.title}</h2>
        <p class="text-xs text-slate-500">
          Question {currentIndex + 1} of {assignedPaper.questions.length} &bull;
          <span class="text-emerald-600 font-medium">Saved (v{attemptState.answerVersion})</span>
        </p>
      </div>

      <div class="flex items-center gap-3">
        <div
          class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg font-mono text-sm font-bold {remainingSeconds < 300
            ? 'bg-rose-100 text-rose-700'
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
            Submit Attempt
          </button>
        {:else}
          <button
            type="button"
            onclick={resetDemoAttempt}
            class="inline-flex items-center gap-1.5 bg-slate-800 hover:bg-slate-900 text-white text-sm font-medium px-4 py-2 rounded-lg cursor-pointer"
          >
            <RotateCcw class="w-4 h-4" />
            Reset Demo Attempt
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
          <p class="font-semibold text-sm">Attempt Submitted Successfully (v{attemptState.answerVersion})</p>
          <p class="text-xs text-emerald-700 mt-0.5">
            Objective MCQs are auto-scored; typed written responses are queued for teacher marking. Use "Reset Demo Attempt" to test again.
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
            {#each currentQuestion.options as opt}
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
