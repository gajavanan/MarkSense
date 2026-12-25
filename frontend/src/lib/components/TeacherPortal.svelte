<script>
  import { onMount } from 'svelte';
  import { currentUser } from '$lib/stores/auth';
  import {
    questionsStore,
    topicNotesStore,
    activePapersStore,
    publishedPapersStore,
    usersStore,
    mergeStudentsIntoUsers,
    scaleMarkingScheme
  } from '$lib/stores/centerData';
  import {
    selectedStudentId,
    requestedTeacherTab,
    mergeEvaluationsIntoStore,
    openStudentEvaluation
  } from '$lib/stores/evaluationStore';
  import {
    ALL_TOPICS,
    TEACHERS,
    BP_CBSE_10_MATH_20,
    BP_CBSE_10_SCI_20
  } from '$lib/data/seedData';
  import {
    apiClient,
    validatePaperAgainstBlueprint,
    generatePracticeRecommendations,
    getTeacherPapers,
    getTeacherStudents,
    getTeacherEvaluations,
    updateTeacherQuestion
  } from '$lib/api/client';
  import { downloadQuestionPaperPdf, downloadAnswerKeyPdf } from '$lib/utils/pdfExport';
  import {
    CheckCircle2,
    Clock,
    PlusCircle,
    FileCheck2,
    AlertTriangle,
    Sparkles,
    Search,
    StickyNote,
    ListChecks
  } from 'lucide-svelte';
  import SyllabusGenerator from '$lib/components/ai/SyllabusGenerator.svelte';
  import AIQuestionGenerator from '$lib/components/ai/AIQuestionGenerator.svelte';
  import SmartPaperGenerator from '$lib/components/ai/SmartPaperGenerator.svelte';
  import TeacherInsightsDashboard from '$lib/components/ai/TeacherInsightsDashboard.svelte';
  import EvaluationPanel from '$lib/components/EvaluationPanel.svelte';

  let activeTab = $state('bank'); // 'bank' | 'blueprint' | 'practice' | 'notes' | 'ai_syllabus' | 'ai_paper' | 'ai_insights' | 'evaluation'
  let showQuestionGen = $state(false);
  let teacherPapers = $state([]);
  let expandedPendingPaperId = $state(null);

  onMount(async () => {
    try {
      const [stuRes, evalRes] = await Promise.allSettled([
        getTeacherStudents(),
        getTeacherEvaluations()
      ]);
      if (stuRes.status === 'fulfilled' && Array.isArray(stuRes.value)) {
        mergeStudentsIntoUsers(stuRes.value);
      }
      if (evalRes.status === 'fulfilled' && Array.isArray(evalRes.value)) {
        mergeEvaluationsIntoStore(evalRes.value);
      }
    } catch {
      // Offline fallback already loaded from centerData & evaluationStore
    }
  });

  $effect(() => {
    if ($requestedTeacherTab) {
      activeTab = $requestedTeacherTab === 'marking' ? 'evaluation' : $requestedTeacherTab;
      requestedTeacherTab.set(null);
    }
  });

  function jumpToStudentEvaluation(studentId) {
    openStudentEvaluation(studentId, 'evaluation');
    activeTab = 'evaluation';
  }

  async function loadTeacherPapers() {
    try {
      const data = await getTeacherPapers();
      if (Array.isArray(data)) teacherPapers = data;
    } catch {
      // Fallback computed from local stores below
    }
  }

  let displayedPublishedPapers = $derived.by(() => {
    if (teacherPapers.length > 0) return teacherPapers;
    const allStu = $usersStore.filter((u) => u.role === 'STUDENT');
    return $publishedPapersStore.map((p) => {
      const target = p.batch === 'Both' || p.batch === 'Both Batches'
        ? allStu
        : allStu.filter((s) => s.batch === p.batch);
      return {
        id: p.id,
        title: p.title,
        subject: p.subject,
        batch: p.batch,
        total_marks: p.totalMarks,
        duration_minutes: p.durationMinutes,
        attended_count: 0,
        pending_count: target.length,
        pending_students: target.map((s) => ({ id: s.id, login_id: s.id, name: s.name, batch: s.batch }))
      };
    });
  });

  $effect(() => {
    if (activeTab === 'blueprint') {
      loadTeacherPapers();
    }
  });

  // ----------------- TAB 1: QUESTION BANK & APPROVAL -----------------
  let qbSubjectFilter = $state('All'); // 'All' | 'Mathematics' | 'Science'
  let qbTopicFilter = $state('All');
  let qbStatusFilter = $state('All'); // 'All' | 'APPROVED' | 'PENDING'
  let qbSearch = $state('');
  let qbPage = $state(1);
  const PAGE_SIZE = 15;

  let availableTopicsForFilter = $derived(
    qbSubjectFilter === 'All'
      ? ALL_TOPICS
      : ALL_TOPICS.filter((t) => t.subject === qbSubjectFilter)
  );

  let filteredQuestions = $derived(
    $questionsStore.filter((q) => {
      if (qbSubjectFilter !== 'All' && q.subject !== qbSubjectFilter) return false;
      if (qbTopicFilter !== 'All' && q.topic !== qbTopicFilter) return false;
      if (qbStatusFilter !== 'All' && q.status !== qbStatusFilter) return false;
      const term = qbSearch.trim().toLowerCase();
      if (term) {
        const hay = `${q.id} ${q.topic} ${q.chapter} ${q.prompt} ${q.subject}`.toLowerCase();
        if (!hay.includes(term)) return false;
      }
      return true;
    })
  );

  let totalPages = $derived(Math.max(1, Math.ceil(filteredQuestions.length / PAGE_SIZE)));
  let safePage = $derived(Math.min(qbPage, totalPages));
  let pagedQuestions = $derived(
    filteredQuestions.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE)
  );

  let pendingCount = $derived($questionsStore.filter((q) => q.status === 'PENDING').length);
  let approvedCount = $derived($questionsStore.filter((q) => q.status === 'APPROVED').length);

  // Import New Question Form
  let newSubject = $state('Mathematics');
  let newTopic = $state('Factorisation');
  let newType = $state('SHORT');
  let newMarks = $state(2);
  let newDifficulty = $state('Medium');
  let newPrompt = $state('');
  let newAnswerKey = $state('');
  let newRubricText = $state('Formula / setup identified (1m)\nFinal calculation & unit (1m)');

  let importTopics = $derived(ALL_TOPICS.filter((t) => t.subject === newSubject));

  function onNewSubjectChange() {
    const first = ALL_TOPICS.find((t) => t.subject === newSubject);
    if (first) newTopic = first.topic;
  }

  function importQuestion(e) {
    e.preventDefault();
    if (!newPrompt.trim()) return;
    const topicMeta = ALL_TOPICS.find((t) => t.topic === newTopic) || {
      chapter: newTopic,
      subject: newSubject
    };
    const clampedMarks = Math.max(1, Math.min(20, Math.round(Number(newMarks) || 1)));
    const nextNum = $questionsStore.length + 1;
    const rawSteps = newRubricText
      .split('\n')
      .map((line) => line.trim())
      .filter(Boolean)
      .map((line) => ({
        step: line,
        marks: clampedMarks
      }));
    const parsedSteps = scaleMarkingScheme(rawSteps, clampedMarks);

    const q = {
      id: `Q${String(nextNum).padStart(3, '0')}`,
      board: 'CBSE',
      classLevel: 'Class 10',
      subject: newSubject,
      chapter: topicMeta.chapter,
      topic: newTopic,
      marks: clampedMarks,
      difficulty: newDifficulty,
      type: newType,
      prompt: newPrompt.trim(),
      options: newType === 'MCQ' ? ['Option A', 'Option B', 'Option C', 'Option D'] : [],
      answerKey: newAnswerKey.trim() || 'Marking guide provided in rubric.',
      markingScheme: parsedSteps,
      status: 'PENDING'
    };

    questionsStore.update((list) => [q, ...list]);
    newPrompt = '';
    newAnswerKey = '';
    qbPage = 1;
  }

  function approveQuestion(id) {
    questionsStore.update((list) =>
      list.map((q) => (q.id === id ? { ...q, status: 'APPROVED' } : q))
    );
  }

  let markSavedId = $state('');

  function updateQuestionMarks(q, rawVal) {
    const clamped = Math.max(1, Math.min(20, Math.round(Number(rawVal) || 1)));
    const nextScheme = scaleMarkingScheme(q.markingScheme || [], clamped);
    questionsStore.update((list) =>
      list.map((item) =>
        item.id === q.id
          ? { ...item, marks: clamped, markingScheme: nextScheme }
          : item
      )
    );
    markSavedId = q.id;
    setTimeout(() => {
      if (markSavedId === q.id) markSavedId = '';
    }, 1500);
    updateTeacherQuestion(q.id, { marks: clamped, marking_scheme: nextScheme }).catch(() => {
      // Saved locally in questionsStore / localStorage when offline
    });
  }

  // ----------------- TAB 2: BLUEPRINT & PAPER CHECK -----------------
  let blueprintSubject = $state('Mathematics'); // 'Mathematics' | 'Science'
  let targetBatch = $state('Both Batches'); // 'Batch A' | 'Batch B' | 'Both Batches'
  let selectedIds = $state([]);
  let paperPublishedMsg = $state('');

  let activeBlueprint = $derived(
    blueprintSubject === 'Mathematics' ? BP_CBSE_10_MATH_20 : BP_CBSE_10_SCI_20
  );

  let blueprintPool = $derived(
    $questionsStore.filter((q) => q.subject === blueprintSubject).slice(0, 60)
  );

  // Blueprint Rules & Question Selection Filters
  let showBpRules = $state(false);
  let bpTitle = $state('Weekly Board Practice Test #14');
  let bpDurationMinutes = $state(30);
  let bpTargetMarks = $state(20);
  let bpReq1m = $state(4);
  let bpReq2m = $state(4);
  let bpReq4m = $state(2);
  let bpCoreMin = $state(35);
  let bpCoreMax = $state(45);

  let bpTypeFilter = $state('All'); // 'All' | 'MCQ' | 'SHORT' | 'LONG'
  let bpTopicFilter = $state('All');
  let bpSearch = $state('');
  let bpSelectedOnly = $state(false);
  let showStudentPreview = $state(false);
  let bpMarksOverrides = $state({});

  function effectiveMark(q) {
    const ov = bpMarksOverrides[q.id];
    if (ov !== undefined && ov !== null && ov !== '') {
      const n = Math.round(Number(ov));
      if (n >= 1 && n <= 20) return n;
    }
    return Number(q.marks) || 1;
  }

  function setPaperMarkOverride(q, rawVal) {
    const clamped = Math.max(1, Math.min(20, Math.round(Number(rawVal) || 1)));
    const prevTotal = validation.totalMarks;
    const prevSynced =
      Number(bpDurationMinutes) === Math.max(15, Math.round(prevTotal * 1.5)) ||
      Number(bpDurationMinutes) === Math.max(15, Math.round(Number(bpTargetMarks) * 1.5));
    const nextOverrides = { ...bpMarksOverrides, [q.id]: clamped };
    bpMarksOverrides = nextOverrides;
    if (selectedIds.includes(q.id)) {
      const nextTotal = $questionsStore
        .filter((item) => selectedIds.includes(item.id))
        .reduce((acc, item) => acc + Number(nextOverrides[item.id] ?? item.marks ?? 1), 0);
      if (prevSynced) {
        bpDurationMinutes = Math.max(15, Math.round(nextTotal * 1.5));
      }
    }
    paperPublishedMsg = '';
  }

  function clearPaperMarkOverride(qid) {
    const nextOverrides = { ...bpMarksOverrides };
    delete nextOverrides[qid];
    bpMarksOverrides = nextOverrides;
  }

  let selectedQuestions = $derived(
    $questionsStore
      .filter((q) => selectedIds.includes(q.id))
      .map((q) => ({ ...q, baseMarks: q.marks, marks: effectiveMark(q) }))
  );

  let bpTopicsForSubject = $derived(
    Array.from(
      new Set(
        $questionsStore
          .filter((q) => q.subject === blueprintSubject)
          .map((q) => q.topic)
      )
    )
  );

  let filteredBlueprintPool = $derived(
    blueprintPool.filter((q) => {
      if (bpSelectedOnly && !selectedIds.includes(q.id)) return false;
      if (bpTypeFilter === 'MCQ' && q.type !== 'MCQ') return false;
      if (bpTypeFilter === 'SHORT' && q.type !== 'SHORT') return false;
      if (bpTypeFilter === 'LONG' && q.type !== 'LONG') return false;
      if (bpTopicFilter !== 'All' && q.topic !== bpTopicFilter) return false;
      const term = bpSearch.trim().toLowerCase();
      if (term) {
        const hay = `${q.id} ${q.topic} ${q.prompt}`.toLowerCase();
        if (!hay.includes(term)) return false;
      }
      return true;
    })
  );

  let validation = $derived.by(() => {
    const errors = [];
    const warnings = [];
    const totalMarks = selectedQuestions.reduce((acc, q) => acc + (Number(q.marks) || 0), 0);
    const mcqQs = selectedQuestions.filter((q) => q.type === 'MCQ');
    const shortQs = selectedQuestions.filter((q) => q.type === 'SHORT');
    const longQs = selectedQuestions.filter((q) => q.type === 'LONG');
    const c1m = mcqQs.length;
    const c2m = shortQs.length;
    const c4m = longQs.length;
    const m1m = mcqQs.reduce((acc, q) => acc + Number(q.marks || 0), 0);
    const m2m = shortQs.reduce((acc, q) => acc + Number(q.marks || 0), 0);
    const m4m = longQs.reduce((acc, q) => acc + Number(q.marks || 0), 0);

    const unapproved = selectedQuestions.filter((q) => q.status !== 'APPROVED').map((q) => q.id);
    if (unapproved.length > 0) {
      errors.push(`Unapproved questions selected: ${unapproved.join(', ')}`);
    }
    if (totalMarks !== Number(bpTargetMarks)) {
      errors.push(`Total marks must be ${bpTargetMarks} (currently ${totalMarks}).`);
    }
    if (c1m !== Number(bpReq1m) || c2m !== Number(bpReq2m) || c4m !== Number(bpReq4m)) {
      warnings.push(
        `Custom section counts (${c1m}/${bpReq1m} MCQ, ${c2m}/${bpReq2m} SHORT, ${c4m}/${bpReq4m} LONG) — allowed when total equals ${bpTargetMarks}m.`
      );
    }

    const coreTopics = activeBlueprint.coreTopics || [];
    const coreMarks = selectedQuestions
      .filter((q) => coreTopics.includes(q.topic) || (q.chapter || '').includes('Algebra'))
      .reduce((acc, q) => acc + (Number(q.marks) || 0), 0);
    const corePercent = totalMarks > 0 ? Math.round((coreMarks / totalMarks) * 100) : 0;

    if (corePercent < Number(bpCoreMin) || corePercent > Number(bpCoreMax)) {
      errors.push(`Core weight must be ${bpCoreMin}%–${bpCoreMax}% (currently ${corePercent}%).`);
    }

    if (totalMarks > 0) {
      const chapMap = {};
      for (const q of selectedQuestions) {
        const ch = q.chapter || q.topic;
        chapMap[ch] = (chapMap[ch] || 0) + Number(q.marks || 0);
      }
      for (const [ch, m] of Object.entries(chapMap)) {
        if (m / totalMarks > 0.5) {
          warnings.push(`Single chapter "${ch}" accounts for ${Math.round((m / totalMarks) * 100)}% (>50%) of total marks.`);
        }
      }
      const easyCount = selectedQuestions.filter((q) => q.difficulty === 'Easy').length;
      const hardMarks = selectedQuestions.filter((q) => q.difficulty === 'Hard').reduce((a, q) => a + Number(q.marks || 0), 0);
      if (easyCount === 0) warnings.push('Difficulty imbalance: 0 Easy questions selected.');
      if (hardMarks / totalMarks > 0.6) warnings.push('Difficulty imbalance: Hard questions exceed 60% of total marks.');
    }

    return {
      valid: errors.length === 0,
      totalMarks,
      corePercent,
      counts: { c1m, c2m, c4m },
      marksByType: { m1m, m2m, m4m },
      errors,
      warnings
    };
  });

  let autoSelectNotice = $state('');

  function computeSectionTargets(total) {
    const t = Math.max(4, Math.round(Number(total) || 20));
    const reqLong = Math.floor((t * 0.4) / 4);
    const remAfterLong = t - reqLong * 4;
    let reqShort = Math.floor((t * 0.4) / 2);
    if (reqShort * 2 > remAfterLong) reqShort = Math.floor(remAfterLong / 2);
    const reqMcq = remAfterLong - reqShort * 2;
    return { reqMcq, reqShort, reqLong };
  }

  function onTargetMarksChange() {
    const t = Math.max(4, Math.round(Number(bpTargetMarks) || 20));
    const { reqMcq, reqShort, reqLong } = computeSectionTargets(t);
    bpReq1m = reqMcq;
    bpReq2m = reqShort;
    bpReq4m = reqLong;
    bpDurationMinutes = Math.max(15, Math.round(t * 1.5));
    autoSelectNotice = '';
    paperPublishedMsg = '';
  }

  function switchBlueprintSubject(subj) {
    blueprintSubject = subj;
    selectedIds = [];
    bpTopicFilter = 'All';
    paperPublishedMsg = '';
    autoSelectNotice = '';
  }

  function toggleQuestionSelection(id) {
    paperPublishedMsg = '';
    autoSelectNotice = '';
    if (selectedIds.includes(id)) {
      selectedIds = selectedIds.filter((item) => item !== id);
    } else {
      selectedIds = [...selectedIds, id];
    }
  }

  function roundRobinByChapter(list) {
    const byChap = new Map();
    for (const q of list) {
      const key = q.chapter || q.topic || 'General';
      if (!byChap.has(key)) byChap.set(key, []);
      byChap.get(key).push(q);
    }
    const queues = Array.from(byChap.values());
    const result = [];
    let added = true;
    while (added) {
      added = false;
      for (const queue of queues) {
        if (queue.length > 0) {
          result.push(queue.shift());
          added = true;
        }
      }
    }
    return result;
  }

  function autoSelectValidPaper() {
    paperPublishedMsg = '';
    autoSelectNotice = '';

    const target = Math.max(4, Math.round(Number(bpTargetMarks) || 20));
    const sectionSum = Number(bpReq1m) * 1 + Number(bpReq2m) * 2 + Number(bpReq4m) * 4;
    if (sectionSum !== target) {
      const synced = computeSectionTargets(target);
      bpReq1m = synced.reqMcq;
      bpReq2m = synced.reqShort;
      bpReq4m = synced.reqLong;
    }

    const bp = activeBlueprint;
    const approvedPool = $questionsStore.filter(
      (q) => q.status === 'APPROVED' && q.subject === bp.subject
    );
    const coreTopics = bp.coreTopics || [];
    const isCoreQ = (q) => coreTopics.includes(q.topic) || (q.chapter || '').includes('Algebra');

    const coreTarget = Math.round(target * 0.4);
    const chosen = [];
    const deficits = [];
    let currentCore = 0;

    const groups = [
      { label: 'LONG', type: 'LONG', count: Number(bpReq4m) },
      { label: 'SHORT', type: 'SHORT', count: Number(bpReq2m) },
      { label: 'MCQ', type: 'MCQ', count: Number(bpReq1m) }
    ];

    for (const g of groups) {
      const coreList = roundRobinByChapter(
        approvedPool.filter((q) => q.type === g.type && isCoreQ(q))
      );
      const nonCoreList = roundRobinByChapter(
        approvedPool.filter((q) => q.type === g.type && !isCoreQ(q))
      );

      let remaining = g.count;
      let cIdx = 0;
      let nIdx = 0;

      while (remaining > 0) {
        const nextCore = cIdx < coreList.length ? coreList[cIdx] : null;
        const nextCoreM = nextCore ? effectiveMark(nextCore) : 0;
        const canAddCore = nextCore && currentCore + nextCoreM <= coreTarget;
        if (canAddCore) {
          chosen.push(nextCore);
          currentCore += nextCoreM;
          cIdx++;
        } else if (nIdx < nonCoreList.length) {
          chosen.push(nonCoreList[nIdx++]);
        } else if (nextCore) {
          chosen.push(nextCore);
          currentCore += nextCoreM;
          cIdx++;
        } else {
          break;
        }
        remaining--;
      }

      if (remaining > 0) {
        deficits.push(`${remaining} more approved ${g.label}`);
      }
    }

    selectedIds = chosen.map((q) => q.id);

    if (deficits.length > 0) {
      const pickedMarks = chosen.reduce((sum, q) => sum + effectiveMark(q), 0);
      autoSelectNotice = `Selected maximum valid subset (${pickedMarks}/${target}m). Add ${deficits.join(', ')} question(s) in ${bp.subject} to reach ${target}m.`;
    }
  }

  async function publishPaper() {
    if (!validation.valid) return;
    const cleanQuestions = selectedQuestions.map((q, idx) => ({
      id: q.id,
      number: idx + 1,
      subject: q.subject,
      type: q.type,
      marks: effectiveMark(q),
      topic: q.topic,
      prompt: q.prompt,
      options: q.options || []
    }));

    const questionMarksOverrides = {};
    for (const qid of selectedIds) {
      if (bpMarksOverrides[qid] !== undefined) {
        questionMarksOverrides[qid] = Number(bpMarksOverrides[qid]);
      }
    }

    const durationSeconds = Number(bpDurationMinutes) * 60;
    const batchesToAssign = targetBatch === 'Both Batches' ? ['Batch A', 'Batch B'] : [targetBatch];
    let backendPaperIds = [];

    try {
      const res = await apiClient.post('/teacher/papers/publish', {
        title: bpTitle,
        subject: blueprintSubject,
        batch: targetBatch === 'Both Batches' ? 'Both' : targetBatch,
        duration_minutes: Number(bpDurationMinutes),
        question_ids: selectedIds,
        question_marks_overrides: questionMarksOverrides,
        rules: {
          title: bpTitle,
          subject: blueprintSubject,
          target_total_marks: Number(bpTargetMarks),
          req_1m_mcq: Number(bpReq1m),
          req_2m_short: Number(bpReq2m),
          req_4m_long: Number(bpReq4m),
          core_weight_min: Number(bpCoreMin),
          core_weight_max: Number(bpCoreMax),
          duration_minutes: Number(bpDurationMinutes),
          target_batch: targetBatch === 'Both Batches' ? 'Both' : targetBatch
        }
      });
      if (Array.isArray(res.data?.paper_ids) && res.data.paper_ids.length > 0) {
        backendPaperIds = res.data.paper_ids;
      } else if (res.data?.paper_id) {
        backendPaperIds = [res.data.paper_id];
      }
    } catch {
      // Graceful local state fallback if backend is offline
    }

    const fallbackId = `PV_${Date.now()}`;
    const primaryPaperId = backendPaperIds[0] || fallbackId;
    activePapersStore.update((current) => {
      const updated = { ...current };
      batchesToAssign.forEach((b, idx) => {
        updated[b] = {
          id: backendPaperIds[idx] || primaryPaperId,
          batch: b,
          title: bpTitle,
          subject: blueprintSubject,
          totalMarks: Number(bpTargetMarks),
          durationMinutes: Number(bpDurationMinutes),
          durationSeconds,
          questions: cleanQuestions
        };
      });
      return updated;
    });
    const newEntries = batchesToAssign.map((b, idx) => ({
      id: backendPaperIds[idx] || primaryPaperId,
      batch: b,
      title: bpTitle,
      subject: blueprintSubject,
      totalMarks: Number(bpTargetMarks),
      durationMinutes: Number(bpDurationMinutes),
      durationSeconds,
      questions: cleanQuestions
    }));
    publishedPapersStore.update((list) => [...newEntries, ...list]);
    paperPublishedMsg = `Published "${bpTitle}" (${bpTargetMarks}m, ${bpDurationMinutes}m) to ${targetBatch}.`;
    loadTeacherPapers();
  }

  // ----------------- TAB 3: PRACTICE REVIEW -----------------
  let studentOptions = $derived($usersStore.filter((u) => (u.role || '').toUpperCase() === 'STUDENT'));
  let reviewStudentId = $state('');
  let effectiveReviewStudentId = $derived(
    reviewStudentId || $selectedStudentId || studentOptions[0]?.id || ''
  );
  let selectedReviewStudent = $derived(
    studentOptions.find((s) => s.id === effectiveReviewStudentId) || studentOptions[0]
  );
  let reviewRecommendations = $derived(
    generatePracticeRecommendations(selectedReviewStudent?.topicHistory || [], $questionsStore, 8)
  );

  // ----------------- TAB 4: TEACHER TOPIC NOTES (42+) -----------------
  let noteSubjectFilter = $state('All');
  let noteTopicFilter = $state('All');

  let noteFilterTopics = $derived(
    noteSubjectFilter === 'All'
      ? ALL_TOPICS
      : ALL_TOPICS.filter((t) => t.subject === noteSubjectFilter)
  );

  let filteredNotes = $derived(
    $topicNotesStore.filter((n) => {
      if (noteSubjectFilter !== 'All' && n.subject !== noteSubjectFilter) return false;
      if (noteTopicFilter !== 'All' && n.topic !== noteTopicFilter) return false;
      return true;
    })
  );

  let noteAuthor = $state('Meera Nair');
  let noteSubject = $state('Mathematics');
  let noteTopic = $state('Factorisation');
  let noteTitle = $state('');
  let noteConcept = $state('');
  let noteFormula = $state('');
  let noteMistake = $state('');

  let noteFormTopics = $derived(ALL_TOPICS.filter((t) => t.subject === noteSubject));

  function onNoteSubjectChange() {
    const first = ALL_TOPICS.find((t) => t.subject === noteSubject);
    if (first) noteTopic = first.topic;
  }

  function addTopicNote(e) {
    e.preventDefault();
    if (!noteTitle.trim() || !noteConcept.trim()) return;
    const topicMeta = ALL_TOPICS.find((t) => t.topic === noteTopic) || { chapter: noteTopic };
    const nextIdx = $topicNotesStore.length + 1;
    const created = {
      id: `NOTE_${String(nextIdx).padStart(2, '0')}`,
      subject: noteSubject,
      chapter: topicMeta.chapter,
      topic: noteTopic,
      authorName: noteAuthor,
      title: noteTitle.trim(),
      keyConcept: noteConcept.trim(),
      formulaOrRule: noteFormula.trim() || 'Refer to NCERT Class 10 standard formula.',
      commonMistakeToAvoid: noteMistake.trim() || 'Double-check units and signs.'
    };
    topicNotesStore.update((list) => [created, ...list]);
    noteTitle = '';
    noteConcept = '';
    noteFormula = '';
    noteMistake = '';
  }
</script>

<div class="space-y-6">
  <!-- Authenticated Teacher Banner -->
  {#if $currentUser}
    <div class="rounded-xl border bg-[#003B5C] border-[#002B44] shadow-sm px-5 py-3.5 flex flex-wrap items-center justify-between gap-2">
      <div class="flex items-center gap-2.5">
        <span class="text-sm font-bold text-white">{$currentUser.name}</span>
        <span class="text-xs font-mono px-2.5 py-0.5 rounded-md font-semibold bg-white/15 text-white border border-white/25">{$currentUser.loginId}</span>
        <span class="text-xs text-slate-200">&bull; {$currentUser.subject || 'Mathematics & Science'}</span>
      </div>
      <span class="text-xs font-medium text-slate-200">Teacher Portal &bull; CBSE Class 10</span>
    </div>
  {/if}

  <!-- Tabs -->
  <div class="flex flex-wrap gap-2 bg-[#002B44] border border-[#003B5C] rounded-xl p-3 shadow-sm">
    <button
      type="button"
      onclick={() => (activeTab = 'bank')}
      class="px-4 py-2 rounded-lg text-sm font-medium transition-all cursor-pointer {activeTab === 'bank'
        ? 'bg-blue-600 text-white shadow-sm'
        : 'bg-white/10 text-slate-100 border border-white/20 hover:bg-white/20 hover:text-white'}"
    >
      1. Question Bank ({approvedCount} Approved / {pendingCount} Pending)
    </button>
    <button
      type="button"
      onclick={() => (activeTab = 'blueprint')}
      class="px-4 py-2 rounded-lg text-sm font-medium transition-all cursor-pointer {activeTab === 'blueprint'
        ? 'bg-blue-600 text-white shadow-sm'
        : 'bg-white/10 text-slate-100 border border-white/20 hover:bg-white/20 hover:text-white'}"
    >
      2. Blueprint &amp; Paper Check
    </button>
    <button
      type="button"
      onclick={() => (activeTab = 'practice')}
      class="px-4 py-2 rounded-lg text-sm font-medium transition-all cursor-pointer {activeTab === 'practice'
        ? 'bg-blue-600 text-white shadow-sm'
        : 'bg-white/10 text-slate-100 border border-white/20 hover:bg-white/20 hover:text-white'}"
    >
      3. Practice Review
    </button>
    <button
      type="button"
      onclick={() => (activeTab = 'notes')}
      class="px-4 py-2 rounded-lg text-sm font-medium transition-all cursor-pointer {activeTab === 'notes'
        ? 'bg-blue-600 text-white shadow-sm'
        : 'bg-white/10 text-slate-100 border border-white/20 hover:bg-white/20 hover:text-white'}"
    >
      4. Teacher Topic Notes ({$topicNotesStore.length})
    </button>
    <button
      type="button"
      onclick={() => (activeTab = 'ai_syllabus')}
      class="px-4 py-2 rounded-lg text-sm font-medium transition-all cursor-pointer {activeTab === 'ai_syllabus'
        ? 'bg-blue-600 text-white shadow-sm'
        : 'bg-white/10 text-slate-100 border border-white/20 hover:bg-white/20 hover:text-white'}"
    >
      5. AI Syllabus Generator
    </button>
    <button
      type="button"
      onclick={() => (activeTab = 'ai_paper')}
      class="px-4 py-2 rounded-lg text-sm font-medium transition-all cursor-pointer {activeTab === 'ai_paper'
        ? 'bg-blue-600 text-white shadow-sm'
        : 'bg-white/10 text-slate-100 border border-white/20 hover:bg-white/20 hover:text-white'}"
    >
      6. AI Smart Paper Generator
    </button>
    <button
      type="button"
      onclick={() => (activeTab = 'ai_insights')}
      class="px-4 py-2 rounded-lg text-sm font-medium transition-all cursor-pointer {activeTab === 'ai_insights'
        ? 'bg-blue-600 text-white shadow-sm'
        : 'bg-white/10 text-slate-100 border border-white/20 hover:bg-white/20 hover:text-white'}"
    >
      7. AI Teacher Insights
    </button>
    <button
      type="button"
      onclick={() => (activeTab = 'evaluation')}
      class="px-4 py-2 rounded-lg text-sm font-medium transition-all cursor-pointer {activeTab === 'evaluation'
        ? 'bg-blue-600 text-white shadow-sm'
        : 'bg-white/10 text-slate-100 border border-white/20 hover:bg-white/20 hover:text-white'}"
    >
      8. AI Evaluation &amp; Release
    </button>
  </div>

  <!-- TAB 1: QUESTION BANK & APPROVAL -->
  {#if activeTab === 'bank'}
    <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <!-- Import Question Form -->
      <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-5 h-fit">
        <div class="flex items-center gap-2 mb-4">
          <PlusCircle class="w-5 h-5 text-indigo-600" />
          <h2 class="text-base font-semibold text-slate-900">Import Class 10 Question</h2>
        </div>
        <form onsubmit={importQuestion} class="space-y-3">
          <div class="grid grid-cols-2 gap-2">
            <div>
              <label for="q-subj" class="block text-xs font-medium text-slate-700 mb-1">Subject</label>
              <select
                id="q-subj"
                bind:value={newSubject}
                onchange={onNewSubjectChange}
                class="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm bg-white"
              >
                <option value="Mathematics">Mathematics</option>
                <option value="Science">Science</option>
              </select>
            </div>
            <div>
              <label for="q-topic" class="block text-xs font-medium text-slate-700 mb-1">Topic</label>
              <select
                id="q-topic"
                bind:value={newTopic}
                class="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm bg-white"
              >
                {#each importTopics as t}
                  <option value={t.topic}>{t.topic}</option>
                {/each}
              </select>
            </div>
          </div>

          <div class="grid grid-cols-3 gap-2">
            <div>
              <label for="q-type" class="block text-xs font-medium text-slate-700 mb-1">Type</label>
              <select id="q-type" bind:value={newType} class="w-full rounded-lg border border-slate-300 px-2 py-2 text-sm bg-white">
                <option value="MCQ">MCQ</option>
                <option value="SHORT">SHORT</option>
                <option value="LONG">LONG</option>
              </select>
            </div>
            <div>
              <label for="q-marks" class="block text-xs font-medium text-slate-700 mb-1">Marks (1–20)</label>
              <input
                id="q-marks"
                type="number"
                min="1"
                max="20"
                step="1"
                bind:value={newMarks}
                class="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm bg-white"
              />
            </div>
            <div>
              <label for="q-diff" class="block text-xs font-medium text-slate-700 mb-1">Difficulty</label>
              <select id="q-diff" bind:value={newDifficulty} class="w-full rounded-lg border border-slate-300 px-2 py-2 text-sm bg-white">
                <option value="Easy">Easy</option>
                <option value="Medium">Medium</option>
                <option value="Hard">Hard</option>
              </select>
            </div>
          </div>
          <div class="flex flex-wrap items-center gap-1.5">
            <span class="text-[11px] font-medium text-slate-500">Quick marks:</span>
            {#each [1, 2, 3, 4, 5, 10] as preset}
              <button
                type="button"
                onclick={() => (newMarks = preset)}
                class="px-2 py-0.5 rounded text-[11px] font-semibold border cursor-pointer {Number(newMarks) === preset
                  ? 'bg-indigo-600 text-white border-indigo-600'
                  : 'bg-slate-50 text-slate-700 border-slate-200 hover:bg-indigo-50'}"
              >
                {preset}m
              </button>
            {/each}
          </div>

          <div>
            <label for="q-prompt" class="block text-xs font-medium text-slate-700 mb-1">Question Prompt</label>
            <textarea
              id="q-prompt"
              rows="3"
              bind:value={newPrompt}
              required
              placeholder="Enter CBSE Class 10 question..."
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            ></textarea>
          </div>
          <div>
            <label for="q-key" class="block text-xs font-medium text-slate-700 mb-1">Answer Key</label>
            <input
              id="q-key"
              type="text"
              bind:value={newAnswerKey}
              placeholder="Expected final answer"
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label for="q-rubric" class="block text-xs font-medium text-slate-700 mb-1">
              Step-by-Step Marking Scheme (1 step per line)
            </label>
            <textarea
              id="q-rubric"
              rows="2"
              bind:value={newRubricText}
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
            ></textarea>
          </div>
          <button
            type="submit"
            class="w-full bg-indigo-600 hover:bg-indigo-700 text-white font-medium text-sm py-2.5 rounded-lg cursor-pointer"
          >
            Save as PENDING
          </button>
        </form>
      </div>

      <!-- Filterable Question List -->
      <div class="lg:col-span-2 space-y-4">
        <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-4 grid grid-cols-1 sm:grid-cols-4 gap-2.5">
          <div class="relative sm:col-span-2">
            <Search class="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              bind:value={qbSearch}
              oninput={() => (qbPage = 1)}
              placeholder="Search question ID, prompt, topic..."
              class="w-full rounded-lg border border-slate-300 pl-9 pr-3 py-2 text-xs"
            />
          </div>
          <select
            bind:value={qbSubjectFilter}
            onchange={() => {
              qbTopicFilter = 'All';
              qbPage = 1;
            }}
            aria-label="Subject filter"
            class="rounded-lg border border-slate-300 px-2.5 py-2 text-xs bg-white"
          >
            <option value="All">All Subjects</option>
            <option value="Mathematics">Mathematics</option>
            <option value="Science">Science</option>
          </select>
          <select
            bind:value={qbStatusFilter}
            onchange={() => (qbPage = 1)}
            aria-label="Status filter"
            class="rounded-lg border border-slate-300 px-2.5 py-2 text-xs bg-white"
          >
            <option value="All">All Statuses</option>
            <option value="APPROVED">Approved ({approvedCount})</option>
            <option value="PENDING">Pending ({pendingCount})</option>
          </select>
          <div class="sm:col-span-4 flex flex-wrap items-center justify-between gap-2 pt-1">
            <select
              bind:value={qbTopicFilter}
              onchange={() => (qbPage = 1)}
              aria-label="Topic filter"
              class="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs bg-white"
            >
              <option value="All">All Topics ({availableTopicsForFilter.length})</option>
              {#each availableTopicsForFilter as t}
                <option value={t.topic}>{t.subject}: {t.topic}</option>
              {/each}
            </select>
            <span class="text-xs text-slate-500">
              Showing {pagedQuestions.length} of {filteredQuestions.length} questions (Page {safePage}/{totalPages})
            </span>
          </div>
        </div>

        <div class="space-y-3">
          {#each pagedQuestions as q (q.id)}
            <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-4 flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4">
              <div class="space-y-2 flex-1">
                <div class="flex flex-wrap items-center gap-2">
                  <span class="text-xs font-bold text-slate-700 bg-slate-100 px-2 py-0.5 rounded">{q.id}</span>
                  <span class="text-xs font-medium text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded">{q.subject} &bull; {q.topic}</span>
                  <span class="text-xs text-slate-600">{q.type} &bull; {q.marks}m &bull; {q.difficulty}</span>
                  {#if q.status === 'APPROVED'}
                    <span class="inline-flex items-center gap-1 text-xs font-medium text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded-full">
                      <CheckCircle2 class="w-3.5 h-3.5" /> APPROVED
                    </span>
                  {:else}
                    <span class="inline-flex items-center gap-1 text-xs font-medium text-amber-700 bg-amber-50 px-2 py-0.5 rounded-full">
                      <Clock class="w-3.5 h-3.5" /> PENDING
                    </span>
                  {/if}
                </div>
                <div class="flex flex-wrap items-center gap-1.5 text-[11px]">
                  <label for="qm-{q.id}" class="font-semibold text-slate-600">Marks:</label>
                  <input
                    id="qm-{q.id}"
                    type="number"
                    min="1"
                    max="20"
                    step="1"
                    value={q.marks}
                    onchange={(e) => updateQuestionMarks(q, e.currentTarget.value)}
                    class="w-14 rounded border border-slate-300 px-1.5 py-0.5 text-xs font-bold text-center bg-white"
                  />
                  {#each [1, 2, 3, 4, 5, 10] as preset}
                    <button
                      type="button"
                      onclick={() => updateQuestionMarks(q, preset)}
                      class="px-1.5 py-0.5 rounded font-semibold border cursor-pointer {Number(q.marks) === preset
                        ? 'bg-indigo-600 text-white border-indigo-600'
                        : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-indigo-50'}"
                    >
                      {preset}m
                    </button>
                  {/each}
                  {#if markSavedId === q.id}
                    <span class="text-emerald-600 font-semibold">Saved</span>
                  {/if}
                </div>
                <p class="text-sm text-slate-900 font-medium">{q.prompt}</p>
                <p class="text-xs text-slate-600"><span class="font-semibold">Answer Key:</span> {q.answerKey}</p>
                {#if q.markingScheme && q.markingScheme.length > 0}
                  <div class="bg-slate-50 border border-slate-200 rounded-lg p-2.5 text-xs space-y-1">
                    <div class="font-semibold text-slate-700 flex items-center gap-1">
                      <ListChecks class="w-3.5 h-3.5 text-indigo-600" />
                      Step-by-Step Marking Scheme:
                    </div>
                    {#each q.markingScheme as stepObj, sIdx}
                      <div class="text-slate-600 flex justify-between gap-2">
                        <span>{sIdx + 1}. {stepObj.step}</span>
                        <span class="font-mono font-semibold text-slate-800 shrink-0">{stepObj.marks}m</span>
                      </div>
                    {/each}
                  </div>
                {/if}
              </div>
              {#if q.status === 'PENDING'}
                <button
                  type="button"
                  onclick={() => approveQuestion(q.id)}
                  class="shrink-0 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-medium px-3 py-2 rounded-lg cursor-pointer"
                >
                  Approve Question
                </button>
              {/if}
            </div>
          {/each}
        </div>

        <!-- Pagination Controls -->
        <div class="flex items-center justify-between bg-white rounded-xl border border-slate-200 px-4 py-2.5 text-xs">
          <button
            type="button"
            disabled={safePage <= 1}
            onclick={() => (qbPage = safePage - 1)}
            class="px-3 py-1.5 rounded-lg border border-slate-200 disabled:opacity-40 cursor-pointer"
          >
            Previous
          </button>
          <span class="text-slate-600 font-medium">Page {safePage} of {totalPages}</span>
          <button
            type="button"
            disabled={safePage >= totalPages}
            onclick={() => (qbPage = safePage + 1)}
            class="px-3 py-1.5 rounded-lg border border-slate-200 disabled:opacity-40 cursor-pointer"
          >
            Next
          </button>
        </div>
      </div>
    </div>

  <!-- TAB 2: BLUEPRINT & PAPER CHECK -->
  {:else if activeTab === 'blueprint'}
    <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <div class="lg:col-span-2 bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 class="text-base font-semibold text-slate-900">{activeBlueprint.title}</h2>
            <p class="text-xs text-slate-500">
              Target {bpTargetMarks}m &bull; Custom marks per question allowed (1–20m), 100% APPROVED, and {bpCoreMin}%–{bpCoreMax}% {activeBlueprint.coreTopicLabel}.
            </p>
          </div>
          <div class="flex items-center gap-2">
            <button
              type="button"
              onclick={() => switchBlueprintSubject('Mathematics')}
              class="px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer {blueprintSubject === 'Mathematics'
                ? 'bg-indigo-600 text-white'
                : 'bg-slate-100 text-slate-700'}"
            >
              Class 10 Mathematics ({bpTargetMarks}m)
            </button>
            <button
              type="button"
              onclick={() => switchBlueprintSubject('Science')}
              class="px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer {blueprintSubject === 'Science'
                ? 'bg-indigo-600 text-white'
                : 'bg-slate-100 text-slate-700'}"
            >
              Class 10 Science ({bpTargetMarks}m)
            </button>
          </div>
        </div>

        <!-- Question Selection Filters -->
        <div class="flex flex-wrap items-center gap-2 bg-slate-50 p-3 rounded-lg border border-slate-200 text-xs">
          <div class="flex flex-wrap gap-1">
            {#each ['All', 'MCQ', 'SHORT', 'LONG'] as pill}
              <button
                type="button"
                onclick={() => (bpTypeFilter = pill)}
                class="px-2.5 py-1 rounded-md font-medium cursor-pointer {bpTypeFilter === pill
                  ? 'bg-indigo-600 text-white'
                  : 'bg-white border border-slate-200 text-slate-700'}"
              >
                {pill}
              </button>
            {/each}
          </div>

          <select bind:value={bpTopicFilter} class="rounded-md border border-slate-300 px-2 py-1 bg-white text-xs">
            <option value="All">All Topics</option>
            {#each bpTopicsForSubject as t}
              <option value={t}>{t}</option>
            {/each}
          </select>

          <input
            type="text"
            bind:value={bpSearch}
            placeholder="Search ID or keyword..."
            class="rounded-md border border-slate-300 px-2.5 py-1 bg-white text-xs flex-1 min-w-[140px]"
          />

          <button
            type="button"
            onclick={() => (bpSelectedOnly = !bpSelectedOnly)}
            class="px-2.5 py-1 rounded-md font-semibold cursor-pointer {bpSelectedOnly
              ? 'bg-purple-600 text-white'
              : 'bg-white border border-slate-200 text-slate-700'}"
          >
            Selected Only ({selectedIds.length})
          </button>

          <button
            type="button"
            onclick={autoSelectValidPaper}
            class="px-3 py-1 rounded-md bg-indigo-50 text-indigo-700 hover:bg-indigo-100 font-semibold cursor-pointer"
          >
            Auto-Select Valid Sample
          </button>
        </div>

        <div class="space-y-2 max-h-[480px] overflow-y-auto pr-1">
          {#each filteredBlueprintPool as q (q.id)}
            {@const checked = selectedIds.includes(q.id)}
            {@const effM = effectiveMark(q)}
            {@const hasOv = bpMarksOverrides[q.id] !== undefined && Number(bpMarksOverrides[q.id]) !== Number(q.marks)}
            <div class="flex items-start justify-between gap-3 p-3 rounded-lg border transition-colors {checked ? 'border-indigo-500 bg-indigo-50/40' : 'border-slate-200 hover:bg-slate-50'}">
              <label class="flex items-start gap-3 flex-1 cursor-pointer">
                <input
                  type="checkbox"
                  checked={checked}
                  onchange={() => toggleQuestionSelection(q.id)}
                  class="mt-1 rounded border-slate-300 text-indigo-600"
                />
                <div class="flex-1 text-sm">
                  <div class="flex flex-wrap items-center gap-2 mb-0.5">
                    <span class="font-semibold text-slate-800">{q.id}</span>
                    <span class="text-xs text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded">{q.topic}</span>
                    <span class="text-xs font-medium text-slate-700">{q.type} ({effM}m)</span>
                    {#if hasOv}
                      <span class="text-[10px] font-semibold bg-purple-100 text-purple-700 px-1.5 py-0.5 rounded">override (bank {q.marks}m)</span>
                    {/if}
                    <span class="text-xs font-medium {q.status === 'APPROVED' ? 'text-emerald-600' : 'text-amber-600'}">
                      {q.status}
                    </span>
                  </div>
                  <p class="text-slate-700 text-xs">{q.prompt}</p>
                </div>
              </label>
              <div class="shrink-0 flex flex-col items-end gap-1 text-[11px]">
                <div class="flex items-center gap-1">
                  <span class="text-slate-500">m:</span>
                  <input
                    type="number"
                    min="1"
                    max="20"
                    step="1"
                    aria-label="Paper marks for {q.id}"
                    value={effM}
                    onchange={(e) => setPaperMarkOverride(q, e.currentTarget.value)}
                    class="w-12 rounded border border-slate-300 px-1 py-0.5 text-xs font-bold text-center bg-white"
                  />
                </div>
                {#if q.type === 'LONG'}
                  <div class="flex items-center gap-1">
                    {#each [4, 5, 10] as preset}
                      <button
                        type="button"
                        onclick={() => setPaperMarkOverride(q, preset)}
                        class="px-1.5 py-0.5 rounded font-semibold border cursor-pointer {effM === preset
                          ? 'bg-indigo-600 text-white border-indigo-600'
                          : 'bg-white text-slate-600 border-slate-200 hover:bg-indigo-50'}"
                      >
                        {preset}m
                      </button>
                    {/each}
                  </div>
                {/if}
                {#if hasOv}
                  <button
                    type="button"
                    onclick={() => clearPaperMarkOverride(q.id)}
                    class="text-[10px] text-slate-500 hover:text-indigo-600 underline cursor-pointer"
                  >
                    reset
                  </button>
                {/if}
              </div>
            </div>
          {/each}
        </div>
      </div>

      <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-5 h-fit space-y-4">
        <div class="flex items-center justify-between gap-2">
          <div class="flex items-center gap-2">
            <FileCheck2 class="w-5 h-5 text-indigo-600" />
            <h3 class="text-base font-semibold text-slate-900">Blueprint Validation Gate</h3>
          </div>
          <button
            type="button"
            onclick={() => (showBpRules = !showBpRules)}
            class="text-xs font-semibold text-indigo-600 hover:underline cursor-pointer"
          >
            {showBpRules ? 'Hide Rules' : 'Edit Blueprint Rules'}
          </button>
        </div>

        {#if showBpRules}
          <div class="p-3 rounded-lg bg-slate-50 border border-slate-200 space-y-2.5 text-xs">
            <div>
              <label class="block font-semibold text-slate-600 mb-1" for="bp-title">Paper Title</label>
              <input id="bp-title" type="text" bind:value={bpTitle} class="w-full rounded border border-slate-300 px-2.5 py-1.5 bg-white" />
            </div>
            <div class="grid grid-cols-2 gap-2">
              <div>
                <label class="block font-semibold text-slate-600 mb-1" for="bp-dur">Duration (mins)</label>
                <input id="bp-dur" type="number" min="10" max="180" bind:value={bpDurationMinutes} class="w-full rounded border border-slate-300 px-2 py-1 bg-white" />
              </div>
              <div>
                <label class="block font-semibold text-slate-600 mb-1" for="bp-marks">Target Marks</label>
                <input id="bp-marks" type="number" min="4" max="100" bind:value={bpTargetMarks} oninput={onTargetMarksChange} class="w-full rounded border border-slate-300 px-2 py-1 bg-white" />
              </div>
            </div>
            <div class="grid grid-cols-3 gap-2">
              <div>
                <label class="block text-[11px] text-slate-500" for="bp-r1">MCQ Target</label>
                <input id="bp-r1" type="number" min="0" bind:value={bpReq1m} class="w-full rounded border border-slate-300 px-2 py-1 bg-white" />
              </div>
              <div>
                <label class="block text-[11px] text-slate-500" for="bp-r2">SHORT Target</label>
                <input id="bp-r2" type="number" min="0" bind:value={bpReq2m} class="w-full rounded border border-slate-300 px-2 py-1 bg-white" />
              </div>
              <div>
                <label class="block text-[11px] text-slate-500" for="bp-r4">LONG Target</label>
                <input id="bp-r4" type="number" min="0" bind:value={bpReq4m} class="w-full rounded border border-slate-300 px-2 py-1 bg-white" />
              </div>
            </div>
            <div class="grid grid-cols-2 gap-2">
              <div>
                <label class="block text-[11px] text-slate-500" for="bp-cmin">Core Min %</label>
                <input id="bp-cmin" type="number" min="0" max="100" bind:value={bpCoreMin} class="w-full rounded border border-slate-300 px-2 py-1 bg-white" />
              </div>
              <div>
                <label class="block text-[11px] text-slate-500" for="bp-cmax">Core Max %</label>
                <input id="bp-cmax" type="number" min="0" max="100" bind:value={bpCoreMax} class="w-full rounded border border-slate-300 px-2 py-1 bg-white" />
              </div>
            </div>
          </div>
        {/if}

        {#if autoSelectNotice}
          <div class="p-3 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-800 font-medium">
            {autoSelectNotice}
          </div>
        {/if}

        <div class="grid grid-cols-3 gap-2.5 text-center">
          <div class="p-3 rounded-lg bg-slate-50 border border-slate-200">
            <div class="text-[11px] text-slate-500">Total Marks</div>
            <div class="text-lg font-bold {validation.totalMarks === Number(bpTargetMarks) ? 'text-emerald-600' : 'text-slate-900'}">
              {validation.totalMarks} / {bpTargetMarks}
            </div>
          </div>
          <div class="p-3 rounded-lg bg-slate-50 border border-slate-200">
            <div class="text-[11px] text-slate-500">Duration</div>
            <div class="text-lg font-bold text-indigo-600">
              {bpDurationMinutes} Mins
            </div>
          </div>
          <div class="p-3 rounded-lg bg-slate-50 border border-slate-200">
            <div class="text-[11px] text-slate-500">Core Weight</div>
            <div class="text-lg font-bold {validation.corePercent >= Number(bpCoreMin) && validation.corePercent <= Number(bpCoreMax) ? 'text-emerald-600' : 'text-slate-900'}">
              {validation.corePercent}%
            </div>
          </div>
        </div>

        <!-- Section Breakdown Tracker -->
        <div class="space-y-1.5 text-xs">
          <div class="flex justify-between px-2.5 py-1.5 rounded {validation.counts.c1m === Number(bpReq1m) ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-800'} font-semibold">
            <span>Section A (MCQ)</span>
            <span>{validation.counts.c1m} / {bpReq1m} ({validation.marksByType.m1m}m)</span>
          </div>
          <div class="flex justify-between px-2.5 py-1.5 rounded {validation.counts.c2m === Number(bpReq2m) ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-800'} font-semibold">
            <span>Section B (SHORT)</span>
            <span>{validation.counts.c2m} / {bpReq2m} ({validation.marksByType.m2m}m)</span>
          </div>
          <div class="flex justify-between px-2.5 py-1.5 rounded {validation.counts.c4m === Number(bpReq4m) ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-800'} font-semibold">
            <span>Section C (LONG)</span>
            <span>{validation.counts.c4m} / {bpReq4m} ({validation.marksByType.m4m}m)</span>
          </div>
        </div>

        {#if validation.warnings.length > 0}
          <div class="p-3 rounded-lg bg-amber-50 border border-amber-200 space-y-1 text-xs text-amber-800">
            <p class="font-semibold">Quality Advisories (Non-blocking):</p>
            {#each validation.warnings as w}
              <p>• {w}</p>
            {/each}
          </div>
        {/if}

        <button
          type="button"
          onclick={() => (showStudentPreview = true)}
          disabled={selectedQuestions.length === 0}
          class="w-full py-2 rounded-lg border border-indigo-300 text-indigo-700 hover:bg-indigo-50 disabled:opacity-40 text-xs font-semibold cursor-pointer"
        >
          Preview Student Paper ({selectedQuestions.length} Qs)
        </button>

        <div>
          <label for="target-batch" class="block text-xs font-medium text-slate-700 mb-1">Assign Paper To</label>
          <select
            id="target-batch"
            bind:value={targetBatch}
            class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
          >
            <option value="Batch A">Batch A (30 students)</option>
            <option value="Batch B">Batch B (30 students)</option>
            <option value="Both Batches">Both Batches (60 students)</option>
          </select>
        </div>

        {#if validation.valid}
          <div class="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-medium flex items-center gap-2">
            <CheckCircle2 class="w-4 h-4 shrink-0" />
            All blueprint checks passed. Ready to publish.
          </div>
        {:else}
          <div class="p-3 rounded-lg bg-rose-50 border border-rose-200 space-y-1.5">
            <div class="flex items-center gap-1.5 text-xs font-semibold text-rose-800">
              <AlertTriangle class="w-4 h-4 shrink-0" />
              Publication Blocked
            </div>
            <ul class="list-disc list-inside text-xs text-rose-700 space-y-1">
              {#each validation.errors as err}
                <li>{err}</li>
              {/each}
            </ul>
          </div>
        {/if}

        <button
          type="button"
          disabled={!validation.valid}
          onclick={publishPaper}
          class="w-full py-2.5 rounded-lg text-sm font-medium transition-colors {validation.valid
            ? 'bg-indigo-600 hover:bg-indigo-700 text-white cursor-pointer'
            : 'bg-slate-200 text-slate-400 cursor-not-allowed'}"
        >
          Publish Paper to {targetBatch}
        </button>

        {#if paperPublishedMsg}
          <p class="text-xs font-medium text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-lg p-2.5">
            {paperPublishedMsg}
          </p>
        {/if}
      </div>
    </div>

    <!-- Published Assessments Attendance Tracker -->
    {#if displayedPublishedPapers.length > 0}
      <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-4 mt-6">
        <div class="flex items-center justify-between gap-2">
          <h3 class="text-base font-semibold text-slate-900">
            Published Assessments &amp; Attendance ({displayedPublishedPapers.length})
          </h3>
          <button
            type="button"
            onclick={loadTeacherPapers}
            class="text-xs font-semibold text-indigo-600 hover:underline cursor-pointer"
          >
            Refresh
          </button>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          {#each displayedPublishedPapers as pp (pp.id)}
            {@const isExp = expandedPendingPaperId === pp.id}
            <div class="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-2.5">
              <div class="flex items-start justify-between gap-2">
                <div>
                  <h4 class="text-sm font-bold text-slate-900">{pp.title}</h4>
                  <p class="text-[11px] text-slate-500">
                    {pp.subject} &bull; {pp.batch} &bull; {pp.total_marks}m &bull; {pp.duration_minutes} mins
                  </p>
                </div>
                <span class="text-[11px] font-mono text-slate-500">{pp.id}</span>
              </div>

              <div class="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-200 text-xs">
                <span class="font-semibold text-slate-700">
                  <span class="text-emerald-700">Attended: {pp.attended_count}</span>
                  &bull;
                  <span class="text-amber-700">Not Attended: {pp.pending_count}</span>
                </span>
                {#if pp.pending_count > 0}
                  <button
                    type="button"
                    onclick={() => (expandedPendingPaperId = isExp ? null : pp.id)}
                    class="text-indigo-600 font-semibold hover:underline cursor-pointer"
                  >
                    {isExp ? 'Hide List' : 'View Non-Attending'}
                  </button>
                {/if}
              </div>

              {#if isExp && pp.pending_students?.length > 0}
                <div class="max-h-36 overflow-y-auto bg-white border border-slate-200 rounded-lg p-2.5 space-y-1 text-xs">
                  {#each pp.pending_students as stu (stu.id)}
                    <button
                      type="button"
                      onclick={() => jumpToStudentEvaluation(stu.id)}
                      class="w-full text-left flex items-center justify-between hover:bg-indigo-50 px-1.5 py-0.5 rounded cursor-pointer"
                    >
                      <span class="font-medium text-slate-800">{stu.name}</span>
                      <span class="font-mono text-slate-500 text-[11px]">{stu.login_id} &bull; {stu.batch}</span>
                    </button>
                  {/each}
                </div>
              {/if}
            </div>
          {/each}
        </div>
      </div>
    {/if}

  <!-- TAB 3: PRACTICE REVIEW -->
  {:else if activeTab === 'practice'}
    <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-4">
      <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div class="flex items-center gap-2">
          <Sparkles class="w-5 h-5 text-indigo-600" />
          <h2 class="text-base font-semibold text-slate-900">
            Practice Recommendation Audit &mdash; {selectedReviewStudent?.name}
          </h2>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <select
            value={effectiveReviewStudentId}
            onchange={(e) => {
              reviewStudentId = e.currentTarget.value;
              selectedStudentId.set(e.currentTarget.value);
            }}
            aria-label="Select student to audit practice recommendations"
            class="rounded-lg border border-slate-300 px-3 py-2 text-xs bg-white"
          >
            {#each studentOptions as s}
              <option value={s.id}>{s.id} &bull; {s.name} ({s.batch})</option>
            {/each}
          </select>
          <button
            type="button"
            onclick={() => jumpToStudentEvaluation(effectiveReviewStudentId)}
            class="px-3 py-2 rounded-lg bg-purple-600 hover:bg-purple-700 text-white text-xs font-semibold cursor-pointer"
          >
            Evaluate Student &rarr;
          </button>
        </div>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
        {#each reviewRecommendations as rec, idx (rec.question.id)}
          <div class="p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-2">
            <div class="flex items-center justify-between">
              <span class="text-xs font-bold text-indigo-700">#{idx + 1} &bull; {rec.question.id} ({rec.question.subject} &bull; {rec.topic})</span>
              <span class="text-xs font-medium text-slate-600">{rec.question.difficulty} &bull; {rec.question.marks}m</span>
            </div>
            <p class="text-sm font-medium text-slate-900">{rec.question.prompt}</p>
            <p class="text-xs text-slate-600 bg-white p-2.5 rounded-lg border border-slate-200">
              {rec.reason}
            </p>
          </div>
        {/each}
      </div>
    </div>

  <!-- TAB 4: TEACHER TOPIC NOTES (42+) -->
  {:else if activeTab === 'notes'}
    <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-5 h-fit">
        <div class="flex items-center gap-2 mb-4">
          <StickyNote class="w-5 h-5 text-indigo-600" />
          <h2 class="text-base font-semibold text-slate-900">Publish Topic Revision Note</h2>
        </div>
        <form onsubmit={addTopicNote} class="space-y-3">
          <div>
            <label for="n-author" class="block text-xs font-medium text-slate-700 mb-1">Teacher Author</label>
            <select id="n-author" bind:value={noteAuthor} class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white">
              {#each TEACHERS as t}
                <option value={t.name}>{t.name} ({t.subject})</option>
              {/each}
            </select>
          </div>
          <div class="grid grid-cols-2 gap-2">
            <div>
              <label for="n-subj" class="block text-xs font-medium text-slate-700 mb-1">Subject</label>
              <select
                id="n-subj"
                bind:value={noteSubject}
                onchange={onNoteSubjectChange}
                class="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm bg-white"
              >
                <option value="Mathematics">Mathematics</option>
                <option value="Science">Science</option>
              </select>
            </div>
            <div>
              <label for="n-topic" class="block text-xs font-medium text-slate-700 mb-1">Topic</label>
              <select id="n-topic" bind:value={noteTopic} class="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-sm bg-white">
                {#each noteFormTopics as t}
                  <option value={t.topic}>{t.topic}</option>
                {/each}
              </select>
            </div>
          </div>
          <div>
            <label for="n-title" class="block text-xs font-medium text-slate-700 mb-1">Note Title</label>
            <input
              id="n-title"
              type="text"
              bind:value={noteTitle}
              required
              placeholder="e.g. Quick Sign Check for Lens Formula"
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label for="n-concept" class="block text-xs font-medium text-slate-700 mb-1">Key Concept (2–3 crisp sentences)</label>
            <textarea
              id="n-concept"
              rows="3"
              bind:value={noteConcept}
              required
              placeholder="Summarise the core rule clearly..."
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            ></textarea>
          </div>
          <div>
            <label for="n-formula" class="block text-xs font-medium text-slate-700 mb-1">Formula / Rule</label>
            <input
              id="n-formula"
              type="text"
              bind:value={noteFormula}
              placeholder="e.g. 1/f = 1/v - 1/u"
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label for="n-mistake" class="block text-xs font-medium text-slate-700 mb-1">Common Mistake to Avoid</label>
            <input
              id="n-mistake"
              type="text"
              bind:value={noteMistake}
              placeholder="e.g. Dropping the negative sign for object distance u"
              class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <button
            type="submit"
            class="w-full bg-indigo-600 hover:bg-indigo-700 text-white font-medium text-sm py-2.5 rounded-lg cursor-pointer"
          >
            Publish Revision Note
          </button>
        </form>
      </div>

      <div class="lg:col-span-2 space-y-4">
        <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-4 flex flex-wrap items-center justify-between gap-3">
          <div class="flex flex-wrap items-center gap-2">
            <select
              bind:value={noteSubjectFilter}
              onchange={() => (noteTopicFilter = 'All')}
              aria-label="Filter notes by subject"
              class="rounded-lg border border-slate-300 px-3 py-2 text-xs bg-white"
            >
              <option value="All">All Subjects ({$topicNotesStore.length})</option>
              <option value="Mathematics">Mathematics</option>
              <option value="Science">Science</option>
            </select>
            <select
              bind:value={noteTopicFilter}
              aria-label="Filter notes by topic"
              class="rounded-lg border border-slate-300 px-3 py-2 text-xs bg-white"
            >
              <option value="All">All Topics</option>
              {#each noteFilterTopics as t}
                <option value={t.topic}>{t.topic}</option>
              {/each}
            </select>
          </div>
          <span class="text-xs text-slate-500">Showing {filteredNotes.length} teacher notes</span>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
          {#each filteredNotes as note (note.id)}
            <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-4 space-y-2.5">
              <div class="flex items-center justify-between gap-2">
                <span class="text-[11px] font-bold text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded">
                  {note.id} &bull; {note.subject}
                </span>
                <span class="text-[11px] text-slate-500">By {note.authorName}</span>
              </div>
              <div>
                <h3 class="text-sm font-semibold text-slate-900">{note.title}</h3>
                <p class="text-xs text-slate-500">{note.chapter} &bull; {note.topic}</p>
              </div>
              <p class="text-xs text-slate-700 leading-relaxed">{note.keyConcept}</p>
              <div class="bg-slate-50 border border-slate-200 rounded-lg p-2 text-xs">
                <span class="font-semibold text-slate-800">Formula/Rule:</span> {note.formulaOrRule}
              </div>
              <div class="bg-amber-50 border border-amber-200 rounded-lg p-2 text-xs text-amber-900">
                <span class="font-semibold">Avoid Mistake:</span> {note.commonMistakeToAvoid}
              </div>
            </div>
          {/each}
        </div>
      </div>
    </div>
  {:else if activeTab === 'ai_syllabus'}
    <div class="space-y-6">
      <div class="flex flex-wrap gap-2">
        <button
          type="button"
          onclick={() => (showQuestionGen = false)}
          class="px-4 py-2 rounded-lg text-xs font-semibold cursor-pointer {!showQuestionGen
            ? 'bg-purple-600 text-white'
            : 'bg-white border border-slate-200 text-slate-700'}"
        >
          Step 1: AI Syllabus Upload
        </button>
        <button
          type="button"
          onclick={() => (showQuestionGen = true)}
          class="px-4 py-2 rounded-lg text-xs font-semibold cursor-pointer {showQuestionGen
            ? 'bg-purple-600 text-white'
            : 'bg-white border border-slate-200 text-slate-700'}"
        >
          Step 2: AI Question Generator
        </button>
      </div>

      {#if !showQuestionGen}
        <SyllabusGenerator onContinueToQuestions={() => (showQuestionGen = true)} />
      {:else}
        <AIQuestionGenerator />
      {/if}
    </div>
  {:else if activeTab === 'ai_paper'}
    <SmartPaperGenerator
      syncedSubject={blueprintSubject}
      syncedMarks={Number(bpTargetMarks)}
      syncedMcq={Number(bpReq1m)}
      syncedShort={Number(bpReq2m)}
      syncedLong={Number(bpReq4m)}
      syncedDuration={Number(bpDurationMinutes)}
      syncedBatch={targetBatch === 'Batch B' ? 'Batch B' : 'Batch A'}
    />
  {:else if activeTab === 'ai_insights'}
    <TeacherInsightsDashboard onSelectStudent={(sid) => jumpToStudentEvaluation(sid)} />
  <!-- TAB 8: AI EVALUATION & RELEASE (LAST TAB) -->
  {:else if activeTab === 'evaluation'}
    <EvaluationPanel />
  {/if}

  {#if showStudentPreview}
    {@const previewPaper = {
      title: bpTitle,
      subject: blueprintSubject,
      batch: targetBatch,
      totalMarks: validation.totalMarks,
      durationMinutes: Number(bpDurationMinutes),
      questions: selectedQuestions
    }}
    <div class="fixed inset-0 z-50 bg-slate-900/60 flex items-center justify-center p-4">
      <div class="bg-white rounded-2xl max-w-2xl w-full max-h-[85vh] overflow-y-auto shadow-xl border border-slate-200 p-6 space-y-4">
        <div class="flex flex-wrap items-start justify-between gap-2 border-b border-slate-200 pb-3">
          <div>
            <h3 class="text-base font-bold text-slate-900">{bpTitle}</h3>
            <p class="text-xs text-slate-500">
              CBSE Class 10 {blueprintSubject} &bull; Total Marks: {validation.totalMarks} &bull; Duration: {bpDurationMinutes} mins
            </p>
          </div>
          <div class="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onclick={() => downloadQuestionPaperPdf(previewPaper)}
              class="px-3 py-1.5 rounded-lg bg-purple-600 hover:bg-purple-700 text-white text-xs font-semibold cursor-pointer"
            >
              Download Question Paper PDF
            </button>
            <button
              type="button"
              onclick={() => downloadAnswerKeyPdf(previewPaper)}
              class="px-3 py-1.5 rounded-lg border border-purple-300 bg-purple-50 hover:bg-purple-100 text-purple-700 text-xs font-semibold cursor-pointer"
            >
              Download Answer Key PDF
            </button>
            <button
              type="button"
              onclick={() => (showStudentPreview = false)}
              class="px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-xs font-semibold text-slate-700 cursor-pointer"
            >
              Close
            </button>
          </div>
        </div>

        <div class="space-y-4 text-xs">
          {#each [
            { label: 'Section A (MCQ)', items: selectedQuestions.filter((q) => q.type === 'MCQ') },
            { label: 'Section B (Short Answer)', items: selectedQuestions.filter((q) => q.type === 'SHORT') },
            { label: 'Section C (Long Answer)', items: selectedQuestions.filter((q) => q.type === 'LONG') }
          ] as sec}
            {#if sec.items.length > 0}
              <div class="space-y-2">
                <h4 class="font-bold text-indigo-700 uppercase tracking-wide">{sec.label}</h4>
                {#each sec.items as q, idx}
                  <div class="p-3 rounded-lg bg-slate-50 border border-slate-200">
                    <p class="font-semibold text-slate-800">Q{idx + 1}. {q.prompt} <span class="text-slate-500">({q.marks}m)</span></p>
                  </div>
                {/each}
              </div>
            {/if}
          {/each}
        </div>
      </div>
    </div>
  {/if}
</div>
