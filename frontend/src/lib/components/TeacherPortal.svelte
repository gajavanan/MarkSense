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
    mergeQuestionsIntoStore,
    normalizeQuestionRecord,
    scaleMarkingScheme
  } from '$lib/stores/centerData';
  import { syllabusStore } from '$lib/stores/aiStores';
  import { MOCK_SYLLABUS_DATA } from '$lib/data/aiMockData';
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
    getTeacherQuestions,
    createTeacherQuestion,
    updateTeacherQuestion,
    approveTeacherQuestion,
    approveAllTeacherQuestions,
    deleteTeacherQuestion,
    extractSyllabusAi,
    generateQuestionsAi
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
    ListChecks,
    UploadCloud,
    Trash2,
    Loader2
  } from 'lucide-svelte';
  import SmartPaperGenerator from '$lib/components/ai/SmartPaperGenerator.svelte';
  import TeacherInsightsDashboard from '$lib/components/ai/TeacherInsightsDashboard.svelte';
  import EvaluationPanel from '$lib/components/EvaluationPanel.svelte';

  let activeTab = $state('bank'); // 'bank' | 'blueprint' | 'practice' | 'notes' | 'ai_paper' | 'ai_insights' | 'evaluation'
  let creationMode = $state('manual'); // 'manual' | 'ai_syllabus'
  let teacherPapers = $state([]);
  let expandedPendingPaperId = $state(null);
  let bpErrorMsg = $state('');

  let safeQuestions = $derived.by(() => {
    const raw = Array.isArray($questionsStore) ? $questionsStore : [];
    const seen = new Set();
    const out = [];
    for (const item of raw) {
      if (!item || !item.id || seen.has(item.id)) continue;
      seen.add(item.id);
      const norm = normalizeQuestionRecord(item);
      if (norm) out.push(norm);
    }
    return out;
  });

  function pruneStaleSelections(validIds) {
    if (!(validIds instanceof Set)) return 0;
    const prevCount = selectedIds.length;
    const nextSelected = selectedIds.filter((id) => validIds.has(String(id)));
    const removed = prevCount - nextSelected.length;
    if (removed > 0) {
      selectedIds = nextSelected;
      const nextOv = {};
      for (const [k, v] of Object.entries(bpMarksOverrides || {})) {
        if (validIds.has(String(k))) nextOv[k] = v;
      }
      bpMarksOverrides = nextOv;
    }
    return removed;
  }

  function applyLiveBackendQuestions(list) {
    if (!Array.isArray(list)) return;
    mergeQuestionsIntoStore(list, { authoritative: true });
    const liveIds = new Set(list.filter((q) => q && q.id !== undefined && q.id !== null).map((q) => String(q.id)));
    const removed = pruneStaleSelections(liveIds);
    if (removed > 0) {
      bpErrorMsg = `Removed ${removed} stale question selection(s) no longer present in the database.`;
    }
  }

  onMount(async () => {
    try {
      const [stuRes, evalRes, qRes, paperRes] = await Promise.allSettled([
        getTeacherStudents(),
        getTeacherEvaluations(),
        getTeacherQuestions(),
        getTeacherPapers()
      ]);
      if (stuRes.status === 'fulfilled' && Array.isArray(stuRes.value)) {
        mergeStudentsIntoUsers(stuRes.value);
      }
      if (evalRes.status === 'fulfilled' && Array.isArray(evalRes.value)) {
        mergeEvaluationsIntoStore(evalRes.value);
      }
      if (qRes.status === 'fulfilled' && Array.isArray(qRes.value)) {
        applyLiveBackendQuestions(qRes.value);
      }
      if (paperRes.status === 'fulfilled' && Array.isArray(paperRes.value)) {
        teacherPapers = paperRes.value.filter((p) => p && p.id);
      }
    } catch {
      bpErrorMsg = 'Using local fallback data because the backend API could not be reached.';
    }
  });

  $effect(() => {
    if ($requestedTeacherTab) {
      if ($requestedTeacherTab === 'marking') {
        activeTab = 'evaluation';
      } else if ($requestedTeacherTab === 'ai_syllabus') {
        activeTab = 'bank';
        creationMode = 'ai_syllabus';
      } else {
        activeTab = $requestedTeacherTab;
      }
      requestedTeacherTab.set(null);
    }
  });

  function jumpToStudentEvaluation(studentId) {
    openStudentEvaluation(studentId, 'evaluation');
    activeTab = 'evaluation';
  }

  async function loadTeacherPapers() {
    try {
      bpErrorMsg = '';
      const data = await getTeacherPapers();
      if (Array.isArray(data)) {
        const seen = new Set();
        teacherPapers = data.filter((p) => {
          if (!p || !p.id || seen.has(p.id)) return false;
          seen.add(p.id);
          return true;
        });
      }
    } catch (err) {
      bpErrorMsg =
        err?.response?.data?.detail ||
        'Could not refresh published papers from server — showing locally cached papers.';
    }
  }

  let displayedPublishedPapers = $derived.by(() => {
    const sourceList = teacherPapers.length > 0 ? teacherPapers : null;
    const seen = new Set();
    if (sourceList) {
      return sourceList
        .filter((p) => {
          if (!p || !p.id || seen.has(p.id)) return false;
          seen.add(p.id);
          return true;
        })
        .map((p) => ({
          id: p.id,
          title: p.title || p.id,
          subject: p.subject || 'Mathematics',
          batch: p.batch || 'Both Batches',
          total_marks: Number(p.total_marks) || 20,
          duration_minutes: Number(p.duration_minutes) || 30,
          attended_count: Number(p.attended_count) || 0,
          pending_count: Number(p.pending_count) || 0,
          pending_students: Array.isArray(p.pending_students) ? p.pending_students : []
        }));
    }
    const allStu = (Array.isArray($usersStore) ? $usersStore : []).filter(
      (u) => u && String(u.role || '').toUpperCase() === 'STUDENT'
    );
    const localPapers = Array.isArray($publishedPapersStore) ? $publishedPapersStore : [];
    const out = [];
    for (let i = 0; i < localPapers.length; i++) {
      const p = localPapers[i];
      if (!p) continue;
      const baseId = p.id || `LOCAL_PV_${i}`;
      const uniqueKey = seen.has(baseId) ? `${baseId}_${p.batch || i}_${i}` : baseId;
      seen.add(uniqueKey);
      const target =
        p.batch === 'Both' || p.batch === 'Both Batches'
          ? allStu
          : allStu.filter((s) => s.batch === p.batch);
      out.push({
        id: uniqueKey,
        title: p.title || uniqueKey,
        subject: p.subject || 'Mathematics',
        batch: p.batch || 'Both Batches',
        total_marks: Number(p.totalMarks ?? p.total_marks) || 20,
        duration_minutes: Number(p.durationMinutes ?? p.duration_minutes) || 30,
        attended_count: 0,
        pending_count: target.length,
        pending_students: target.map((s) => ({
          id: s.id,
          login_id: s.loginId || s.login_id || s.id,
          name: s.name || s.id,
          batch: s.batch || 'Batch A'
        }))
      });
    }
    return out;
  });

  $effect(() => {
    if (activeTab === 'blueprint') {
      loadTeacherPapers();
      getTeacherQuestions()
        .then((qs) => {
          if (Array.isArray(qs)) applyLiveBackendQuestions(qs);
        })
        .catch(() => {});
    }
  });

  // ----------------- TAB 1: UNIFIED QUESTION BANK & AI SYLLABUS -----------------
  let qbSubjectFilter = $state('All'); // 'All' | 'Mathematics' | 'Science'
  let qbTopicFilter = $state('All');
  let qbListFilter = $state('All'); // 'All' | 'PENDING' | 'APPROVED' | 'manual' | 'ai_syllabus'
  let qbSearch = $state('');
  let qbPage = $state(1);
  let qbNotice = $state('');
  let qbNoticeType = $state('success'); // 'success' | 'error'
  const PAGE_SIZE = 15;

  function showQbNotice(msg, type = 'success') {
    qbNotice = msg;
    qbNoticeType = type;
  }

  let extractedTopicsList = $derived.by(() => {
    const subj = $syllabusStore?.subject || 'Mathematics';
    const items = [];
    for (const ch of $syllabusStore?.chapters || []) {
      for (const t of ch.topics || []) {
        items.push({ subject: subj, chapter: ch.name, topic: t, isCore: Boolean(ch.is_core) });
      }
    }
    return items;
  });

  let mergedAllTopics = $derived.by(() => {
    const seen = new Set();
    const out = [];
    for (const t of [...extractedTopicsList, ...ALL_TOPICS]) {
      const k = `${t.subject}::${t.topic}`;
      if (seen.has(k)) continue;
      seen.add(k);
      out.push(t);
    }
    return out;
  });

  let availableTopicsForFilter = $derived(
    qbSubjectFilter === 'All'
      ? mergedAllTopics
      : mergedAllTopics.filter((t) => t.subject === qbSubjectFilter)
  );

  let filteredQuestions = $derived(
    $questionsStore.filter((q) => {
      if (qbSubjectFilter !== 'All' && q.subject !== qbSubjectFilter) return false;
      if (qbTopicFilter !== 'All' && q.topic !== qbTopicFilter) return false;
      const src = q.source || 'manual';
      if (qbListFilter === 'PENDING' && q.status !== 'PENDING') return false;
      if (qbListFilter === 'APPROVED' && q.status !== 'APPROVED') return false;
      if (qbListFilter === 'manual' && src !== 'manual') return false;
      if (qbListFilter === 'ai_syllabus' && src !== 'ai_syllabus') return false;
      const term = qbSearch.trim().toLowerCase();
      if (term) {
        const hay = `${q.id} ${q.topic} ${q.chapter} ${q.prompt} ${q.subject} ${src}`.toLowerCase();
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
  let manualCount = $derived($questionsStore.filter((q) => (q.source || 'manual') === 'manual').length);
  let aiSyllabusCount = $derived($questionsStore.filter((q) => q.source === 'ai_syllabus').length);

  // Mode A: Manual Question Form
  let newSubject = $state('Mathematics');
  let newTopic = $state('Factorisation');
  let newIsCoreTopic = $state(false);
  let newType = $state('SHORT');
  let newMarks = $state(2);
  let newDifficulty = $state('Medium');
  let newStatus = $state('APPROVED');
  let newPrompt = $state('');
  let newAnswerKey = $state('');
  let newOptA = $state('');
  let newOptB = $state('');
  let newOptC = $state('');
  let newOptD = $state('');
  let newRubricText = $state('Formula / setup identified (1m)\nFinal calculation & unit (1m)');

  let importTopics = $derived(mergedAllTopics.filter((t) => t.subject === newSubject));

  function onNewSubjectChange() {
    const first = mergedAllTopics.find((t) => t.subject === newSubject);
    if (first) newTopic = first.topic;
  }

  async function importQuestion(e) {
    e.preventDefault();
    if (!newPrompt.trim()) return;
    const topicMeta = mergedAllTopics.find((t) => t.topic === newTopic && t.subject === newSubject) || {
      chapter: newTopic,
      subject: newSubject
    };
    const clampedMarks = Math.max(1, Math.min(20, Math.round(Number(newMarks) || 1)));
    const rawSteps = newRubricText
      .split('\n')
      .map((line) => line.trim())
      .filter(Boolean)
      .map((line) => ({
        step: line,
        marks: clampedMarks
      }));
    const parsedSteps = scaleMarkingScheme(rawSteps, clampedMarks);
    const ansKey = newAnswerKey.trim() || 'Marking guide provided in rubric.';
    const options =
      newType === 'MCQ'
        ? [
            newOptA.trim() || `(A) ${newAnswerKey.trim() || 'Option A'}`,
            newOptB.trim() || '(B) Option B',
            newOptC.trim() || '(C) Option C',
            newOptD.trim() || '(D) None of the above'
          ]
        : [];

    try {
      const apiRes = await createTeacherQuestion({
        subject: newSubject,
        chapter: topicMeta.chapter,
        topic: newTopic,
        type: newType,
        marks: clampedMarks,
        difficulty: newDifficulty,
        prompt: newPrompt.trim(),
        options: newType === 'MCQ' ? options : null,
        answer_key: ansKey,
        marking_scheme: parsedSteps,
        status: newStatus,
        source: 'manual',
        is_core_topic: newIsCoreTopic
      });
      if (!apiRes?.id) {
        showQbNotice('Backend did not return a database question ID. Question was not added to the selectable pool.', 'error');
        return;
      }
      const savedQ = normalizeQuestionRecord({ ...apiRes, id: String(apiRes.id) });
      questionsStore.update((list) => [savedQ, ...list.filter((item) => String(item.id) !== savedQ.id)]);
      newPrompt = '';
      newAnswerKey = '';
      newOptA = '';
      newOptB = '';
      newOptC = '';
      newOptD = '';
      qbPage = 1;
      showQbNotice(`Saved manual question ${savedQ.id} to database as ${savedQ.status} (${savedQ.marks}m).`);
    } catch (err) {
      const detail = err?.response?.data?.detail;
      showQbNotice(
        (typeof detail === 'string' && detail) ||
          'Failed to save question to backend database. Ensure the FastAPI server is running on port 8000.',
        'error'
      );
    }
  }

  // Mode B: AI Syllabus PDF Analyzer & Question Generator
  let sylSubject = $state($syllabusStore.subject || 'Mathematics');
  let sylFile = $state(null);
  let sylFileName = $state('');
  let sylPasteText = $state('');
  let sylAnalyzing = $state(false);
  let sylError = $state('');
  let selectedAiTopicKeys = $state({});
  let aiGenType = $state('SHORT');
  let aiGenMarks = $state(2);
  let aiGenDifficulty = $state('Medium');
  let aiGenCountPerTopic = $state(1);
  let aiGenIsCore = $state(false);
  let aiGenerating = $state(false);

  function onSylFileChange(e) {
    sylError = '';
    const f = e.target.files?.[0];
    if (!f) return;
    sylFile = f;
    sylFileName = f.name;
  }

  function clearSylFile() {
    sylFile = null;
    sylFileName = '';
  }

  async function analyzeSyllabusInline() {
    sylError = '';
    if (!sylFile && !sylPasteText.trim()) {
      sylError = 'Upload a syllabus PDF/document OR paste syllabus text before analyzing.';
      return;
    }
    sylAnalyzing = true;
    try {
      const formData = new FormData();
      if (sylFile) formData.append('file', sylFile);
      if (sylPasteText.trim()) formData.append('syllabus_text', sylPasteText.trim());
      formData.append('board', 'CBSE');
      formData.append('class_name', 'Class 10');
      formData.append('subject', sylSubject);
      formData.append('academic_year', '2026-27');
      formData.append('language', 'English');

      const res = await extractSyllabusAi(formData);
      const chapters =
        Array.isArray(res?.chapters) && res.chapters.length > 0
          ? res.chapters
          : structuredClone(MOCK_SYLLABUS_DATA[sylSubject] || MOCK_SYLLABUS_DATA.Mathematics);

      syllabusStore.set({
        board: 'CBSE',
        className: 'Class 10',
        subject: sylSubject,
        academicYear: '2026-27',
        language: 'English',
        approved: true,
        chapters
      });

      const autoSel = {};
      let added = 0;
      for (const ch of chapters) {
        for (const t of ch.topics || []) {
          if (added < 3) {
            autoSel[`${ch.name}::${t}`] = true;
            added++;
          }
        }
      }
      selectedAiTopicKeys = autoSel;
      showQbNotice(`Extracted ${chapters.length} chapter(s) from syllabus. Click topic pills below to generate questions.`);
    } catch {
      const chapters = structuredClone(MOCK_SYLLABUS_DATA[sylSubject] || MOCK_SYLLABUS_DATA.Mathematics);
      syllabusStore.set({
        board: 'CBSE',
        className: 'Class 10',
        subject: sylSubject,
        academicYear: '2026-27',
        language: 'English',
        approved: true,
        chapters
      });
      showQbNotice('Backend unreachable — loaded structured CBSE Class 10 syllabus fallback.', 'success');
    } finally {
      sylAnalyzing = false;
    }
  }

  function toggleAiTopicPill(chapterName, topicName) {
    const k = `${chapterName}::${topicName}`;
    selectedAiTopicKeys = { ...selectedAiTopicKeys, [k]: !selectedAiTopicKeys[k] };
  }

  function selectAllAiTopics() {
    const next = {};
    for (const ch of $syllabusStore?.chapters || []) {
      for (const t of ch.topics || []) {
        next[`${ch.name}::${t}`] = true;
      }
    }
    selectedAiTopicKeys = next;
  }

  function clearAiTopics() {
    selectedAiTopicKeys = {};
  }

  let selectedAiTopicsList = $derived.by(() => {
    const out = [];
    for (const ch of $syllabusStore?.chapters || []) {
      for (const t of ch.topics || []) {
        const k = `${ch.name}::${t}`;
        if (selectedAiTopicKeys[k]) {
          out.push({ chapter: ch.name, topic: t, isCore: Boolean(ch.is_core) });
        }
      }
    }
    return out;
  });

  function onAiGenTypeChange() {
    if (aiGenType === 'MCQ') aiGenMarks = 1;
    else if (aiGenType === 'SHORT') aiGenMarks = 2;
    else if (aiGenType === 'LONG') aiGenMarks = Math.max(4, Number(aiGenMarks) || 4);
  }

  async function generateQuestionsForSelectedTopics() {
    sylError = '';
    if (selectedAiTopicsList.length === 0) {
      sylError = 'Select at least one extracted topic pill first.';
      return;
    }
    const effMarks = Math.max(1, Math.min(20, Math.round(Number(aiGenMarks) || 2)));
    const perTopic = Math.max(1, Math.min(5, Math.round(Number(aiGenCountPerTopic) || 1)));
    const subjectForGen = $syllabusStore?.subject || sylSubject;
    aiGenerating = true;
    const createdBatch = [];

    try {
      const failedTopics = [];
      for (const item of selectedAiTopicsList) {
        try {
          const res = await generateQuestionsAi({
            subject: subjectForGen,
            chapter: item.chapter,
            topic: item.topic,
            count: perTopic,
            marks: effMarks,
            difficulty: aiGenDifficulty,
            question_types: [aiGenType],
            source: 'ai_syllabus',
            is_core_topic: aiGenIsCore || item.isCore,
            save_to_bank: true
          });
          if (res?.saved_to_bank === false) {
            failedTopics.push(item.topic);
            continue;
          }
          for (const gq of res?.questions || []) {
            if (!gq?.id) continue;
            createdBatch.push(
              normalizeQuestionRecord({
                ...gq,
                id: String(gq.id),
                status: 'PENDING',
                source: 'ai_syllabus',
                isCoreTopic: aiGenIsCore || item.isCore
              })
            );
          }
        } catch {
          failedTopics.push(item.topic);
        }
      }

      if (createdBatch.length > 0) {
        questionsStore.update((list) => {
          const existingIds = new Set(createdBatch.map((x) => String(x.id)));
          return [...createdBatch, ...list.filter((q) => !existingIds.has(String(q.id)))];
        });
        qbListFilter = 'PENDING';
        qbPage = 1;
        showQbNotice(`Generated and saved ${createdBatch.length} AI Syllabus question(s) to database as PENDING for review & approval below.`);
      }
      if (failedTopics.length > 0) {
        sylError = `Could not save AI questions to database for: ${failedTopics.join(', ')}. Ensure the FastAPI backend is running.`;
      }
    } finally {
      aiGenerating = false;
    }
  }

  function approveQuestion(id) {
    questionsStore.update((list) =>
      list.map((q) => (q.id === id ? { ...q, status: 'APPROVED' } : q))
    );
    approveTeacherQuestion(id).catch(() => {
      // Updated locally when backend is offline
    });
    showQbNotice(`Approved ${id}. It is now available in 2. Blueprint & Paper Check.`);
  }

  async function approveAllPending() {
    const pendingItems = $questionsStore.filter((q) => q.status === 'PENDING');
    if (pendingItems.length === 0) return;
    const pendingIds = pendingItems.map((q) => q.id);
    questionsStore.update((list) =>
      list.map((q) => (q.status === 'PENDING' ? { ...q, status: 'APPROVED' } : q))
    );
    try {
      await approveAllTeacherQuestions({ question_ids: pendingIds });
    } catch {
      // Fallback: keep local store approved when offline
    }
    showQbNotice(`Approved all ${pendingItems.length} pending question(s). Ready for 2. Blueprint & Paper Check.`);
  }

  async function deleteQuestion(q) {
    const snapshot = $questionsStore;
    questionsStore.update((list) => list.filter((item) => item.id !== q.id));
    selectedIds = selectedIds.filter((id) => id !== q.id);
    try {
      await deleteTeacherQuestion(q.id);
      showQbNotice(`Removed question ${q.id}.`);
    } catch (err) {
      if (err?.response?.status === 409) {
        questionsStore.set(snapshot);
        showQbNotice(err.response?.data?.detail || `Cannot delete ${q.id}: already used in a published paper.`, 'error');
      } else {
        showQbNotice(`Removed ${q.id} locally.`);
      }
    }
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

  // Include ALL approved questions (manual & ai_syllabus) immediately with no 60-item cap
  let blueprintPool = $derived(
    safeQuestions
      .filter((q) => q && q.subject === blueprintSubject && q.status === 'APPROVED')
      .sort((a, b) => {
        const aiRank = (q) => (q.source === 'ai_syllabus' ? 0 : 1);
        return aiRank(a) - aiRank(b);
      })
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
    if (!q || !q.id) return 1;
    const ov = bpMarksOverrides?.[q.id];
    if (ov !== undefined && ov !== null && ov !== '') {
      const n = Math.round(Number(ov));
      if (Number.isFinite(n) && n >= 1 && n <= 20) return n;
    }
    const base = Number(q.marks);
    return Number.isFinite(base) && base >= 1 ? Math.round(base) : 1;
  }

  function setPaperMarkOverride(q, rawVal) {
    if (!q || !q.id) return;
    const clamped = Math.max(1, Math.min(20, Math.round(Number(rawVal) || 1)));
    const prevTotal = Number(validation?.totalMarks) || 0;
    const prevSynced =
      Number(bpDurationMinutes) === Math.max(15, Math.round(prevTotal * 1.5)) ||
      Number(bpDurationMinutes) === Math.max(15, Math.round((Number(bpTargetMarks) || 20) * 1.5));
    const nextOverrides = { ...(bpMarksOverrides || {}), [q.id]: clamped };
    bpMarksOverrides = nextOverrides;
    if (selectedIds.includes(q.id)) {
      const nextTotal = safeQuestions
        .filter((item) => item && selectedIds.includes(item.id))
        .reduce((acc, item) => acc + Number(nextOverrides[item.id] ?? item.marks ?? 1), 0);
      if (prevSynced) {
        bpDurationMinutes = Math.max(15, Math.round(nextTotal * 1.5));
      }
    }
    paperPublishedMsg = '';
  }

  function clearPaperMarkOverride(qid) {
    const nextOverrides = { ...(bpMarksOverrides || {}) };
    delete nextOverrides[qid];
    bpMarksOverrides = nextOverrides;
  }

  let selectedQuestions = $derived(
    safeQuestions
      .filter((q) => q && selectedIds.includes(q.id))
      .map((q) => ({ ...q, baseMarks: Number(q.marks) || 1, marks: effectiveMark(q) }))
  );

  let bpTopicsForSubject = $derived(
    Array.from(
      new Set(
        safeQuestions
          .filter((q) => q && q.subject === blueprintSubject && q.topic)
          .map((q) => q.topic)
      )
    )
  );

  let filteredBlueprintPool = $derived(
    blueprintPool.filter((q) => {
      if (!q || !q.id) return false;
      if (bpSelectedOnly && !selectedIds.includes(q.id)) return false;
      if (bpTypeFilter === 'MCQ' && q.type !== 'MCQ') return false;
      if (bpTypeFilter === 'SHORT' && q.type !== 'SHORT') return false;
      if (bpTypeFilter === 'LONG' && q.type !== 'LONG') return false;
      if (bpTopicFilter !== 'All' && q.topic !== bpTopicFilter) return false;
      const term = (bpSearch || '').trim().toLowerCase();
      if (term) {
        const hay = `${q.id || ''} ${q.topic || ''} ${q.prompt || ''}`.toLowerCase();
        if (!hay.includes(term)) return false;
      }
      return true;
    })
  );

  let validation = $derived.by(() => {
    const errors = [];
    const warnings = [];
    const sel = Array.isArray(selectedQuestions) ? selectedQuestions : [];
    const targetM = Number(bpTargetMarks) || 20;
    const req1 = Number(bpReq1m) || 0;
    const req2 = Number(bpReq2m) || 0;
    const req4 = Number(bpReq4m) || 0;
    const cMin = Number(bpCoreMin) || 0;
    const cMax = Number(bpCoreMax) || 100;

    const totalMarks = sel.reduce((acc, q) => acc + (Number(q?.marks) || 0), 0);
    const mcqQs = sel.filter((q) => q?.type === 'MCQ');
    const shortQs = sel.filter((q) => q?.type === 'SHORT');
    const longQs = sel.filter((q) => q?.type === 'LONG');
    const c1m = mcqQs.length;
    const c2m = shortQs.length;
    const c4m = longQs.length;
    const m1m = mcqQs.reduce((acc, q) => acc + (Number(q?.marks) || 0), 0);
    const m2m = shortQs.reduce((acc, q) => acc + (Number(q?.marks) || 0), 0);
    const m4m = longQs.reduce((acc, q) => acc + (Number(q?.marks) || 0), 0);

    const unapproved = sel.filter((q) => q?.status !== 'APPROVED').map((q) => q?.id || '?');
    if (unapproved.length > 0) {
      errors.push(`Unapproved questions selected: ${unapproved.join(', ')}`);
    }
    if (totalMarks !== targetM) {
      errors.push(`Total marks must be ${targetM} (currently ${totalMarks}).`);
    }
    if (c1m !== req1 || c2m !== req2 || c4m !== req4) {
      warnings.push(
        `Custom section counts (${c1m}/${req1} MCQ, ${c2m}/${req2} SHORT, ${c4m}/${req4} LONG) — allowed when total equals ${targetM}m.`
      );
    }

    const coreTopics = Array.isArray(activeBlueprint?.coreTopics) ? activeBlueprint.coreTopics : [];
    const coreMarks = sel
      .filter(
        (q) =>
          Boolean(q?.isCoreTopic || q?.is_core_topic) ||
          coreTopics.includes(q?.topic) ||
          String(q?.chapter || '').includes('Algebra')
      )
      .reduce((acc, q) => acc + (Number(q?.marks) || 0), 0);
    const corePercent = totalMarks > 0 ? Math.round((coreMarks / totalMarks) * 100) : 0;

    if (corePercent < cMin || corePercent > cMax) {
      errors.push(`Core weight must be ${cMin}%–${cMax}% (currently ${corePercent}%).`);
    }

    if (totalMarks > 0) {
      const chapMap = {};
      for (const q of sel) {
        const ch = q?.chapter || q?.topic || 'General';
        chapMap[ch] = (chapMap[ch] || 0) + (Number(q?.marks) || 0);
      }
      for (const [ch, m] of Object.entries(chapMap)) {
        if (m / totalMarks > 0.5) {
          warnings.push(`Single chapter "${ch}" accounts for ${Math.round((m / totalMarks) * 100)}% (>50%) of total marks.`);
        }
      }
      const easyCount = sel.filter((q) => q?.difficulty === 'Easy').length;
      const hardMarks = sel
        .filter((q) => q?.difficulty === 'Hard')
        .reduce((a, q) => a + (Number(q?.marks) || 0), 0);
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

  function clearBlueprintSelection() {
    selectedIds = [];
    bpMarksOverrides = {};
    bpSelectedOnly = false;
    paperPublishedMsg = '';
    autoSelectNotice = '';
    bpErrorMsg = '';
  }

  function switchBlueprintSubject(subj) {
    blueprintSubject = subj;
    clearBlueprintSelection();
    bpTopicFilter = 'All';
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

    const bp = activeBlueprint || BP_CBSE_10_MATH_20;
    const approvedPool = safeQuestions.filter(
      (q) => q && q.status === 'APPROVED' && q.subject === bp.subject
    );
    const coreTopics = Array.isArray(bp?.coreTopics) ? bp.coreTopics : [];
    const isCoreQ = (q) =>
      Boolean(q?.isCoreTopic || q?.is_core_topic) ||
      coreTopics.includes(q?.topic) ||
      String(q?.chapter || '').includes('Algebra');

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
    } catch (err) {
      if (err?.response) {
        const detail = err.response?.data?.detail;
        bpErrorMsg =
          (typeof detail === 'string' && detail) ||
          (Array.isArray(detail?.errors) && detail.errors.join(' ')) ||
          `Server returned HTTP ${err.response.status} while publishing paper.`;
        return;
      }
      bpErrorMsg = 'Backend unreachable — paper saved locally in browser cache.';
    }

    const fallbackId = `PV_${Date.now()}`;
    activePapersStore.update((current) => {
      const updated = { ...(current || {}) };
      batchesToAssign.forEach((b, idx) => {
        updated[b] = {
          id: backendPaperIds[idx] || `${fallbackId}_${idx}`,
          batch: b,
          title: bpTitle,
          subject: blueprintSubject,
          totalMarks: Number(validation.totalMarks) || Number(bpTargetMarks),
          durationMinutes: Number(bpDurationMinutes) || 30,
          durationSeconds,
          questions: cleanQuestions
        };
      });
      return updated;
    });
    const newEntries = batchesToAssign.map((b, idx) => ({
      id: backendPaperIds[idx] || `${fallbackId}_${idx}`,
      batch: b,
      title: bpTitle,
      subject: blueprintSubject,
      totalMarks: Number(validation.totalMarks) || Number(bpTargetMarks),
      durationMinutes: Number(bpDurationMinutes) || 30,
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

  <!-- Tabs (7 tabs, AI Evaluation & Release last) -->
  <div class="flex flex-wrap gap-2 bg-[#002B44] border border-[#003B5C] rounded-xl p-3 shadow-sm">
    <button
      type="button"
      onclick={() => (activeTab = 'bank')}
      class="px-4 py-2 rounded-lg text-sm font-medium transition-all cursor-pointer {activeTab === 'bank'
        ? 'bg-blue-600 text-white shadow-sm'
        : 'bg-white/10 text-slate-100 border border-white/20 hover:bg-white/20 hover:text-white'}"
    >
      1. Question Bank &amp; AI Syllabus ({approvedCount} Approved / {pendingCount} Pending)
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
      onclick={() => (activeTab = 'ai_paper')}
      class="px-4 py-2 rounded-lg text-sm font-medium transition-all cursor-pointer {activeTab === 'ai_paper'
        ? 'bg-blue-600 text-white shadow-sm'
        : 'bg-white/10 text-slate-100 border border-white/20 hover:bg-white/20 hover:text-white'}"
    >
      5. AI Smart Paper Generator
    </button>
    <button
      type="button"
      onclick={() => (activeTab = 'ai_insights')}
      class="px-4 py-2 rounded-lg text-sm font-medium transition-all cursor-pointer {activeTab === 'ai_insights'
        ? 'bg-blue-600 text-white shadow-sm'
        : 'bg-white/10 text-slate-100 border border-white/20 hover:bg-white/20 hover:text-white'}"
    >
      6. AI Teacher Insights
    </button>
    <button
      type="button"
      onclick={() => (activeTab = 'evaluation')}
      class="px-4 py-2 rounded-lg text-sm font-medium transition-all cursor-pointer {activeTab === 'evaluation'
        ? 'bg-blue-600 text-white shadow-sm'
        : 'bg-white/10 text-slate-100 border border-white/20 hover:bg-white/20 hover:text-white'}"
    >
      7. AI Evaluation &amp; Release
    </button>
  </div>

  <!-- TAB 1: UNIFIED QUESTION BANK & AI SYLLABUS -->
  {#if activeTab === 'bank'}
    <div class="space-y-5">
      <!-- Top Creation Bar (Mode A Manual vs Mode B AI Syllabus PDF Analyzer & Generator) -->
      <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-slate-100">
          <div>
            <h2 class="text-base font-bold text-slate-900">Create Questions &amp; Extract AI Syllabus</h2>
            <p class="text-xs text-slate-500">
              Add manual questions or upload a syllabus PDF / paste text to extract topics and generate AI questions. Approved questions flow immediately into 2. Blueprint &amp; Paper Check.
            </p>
          </div>
          <div class="flex flex-wrap gap-2">
            <button
              type="button"
              onclick={() => (creationMode = 'manual')}
              class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold border cursor-pointer transition-colors {creationMode === 'manual'
                ? 'bg-indigo-600 text-white border-indigo-600 shadow-sm'
                : 'bg-slate-50 text-slate-700 border-slate-200 hover:bg-indigo-50'}"
            >
              <PlusCircle class="w-4 h-4" /> Mode A: Add Manual Question
            </button>
            <button
              type="button"
              onclick={() => (creationMode = 'ai_syllabus')}
              class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold border cursor-pointer transition-colors {creationMode === 'ai_syllabus'
                ? 'bg-purple-600 text-white border-purple-600 shadow-sm'
                : 'bg-slate-50 text-slate-700 border-slate-200 hover:bg-purple-50'}"
            >
              <Sparkles class="w-4 h-4" /> Mode B: AI Syllabus PDF &amp; Generator
            </button>
          </div>
        </div>

        {#if qbNotice}
          <div class="px-3.5 py-2.5 rounded-lg border text-xs font-medium flex items-center justify-between gap-2 {qbNoticeType === 'error'
            ? 'bg-rose-50 border-rose-200 text-rose-800'
            : 'bg-emerald-50 border-emerald-200 text-emerald-800'}">
            <span>{qbNotice}</span>
            <button type="button" onclick={() => (qbNotice = '')} class="font-bold opacity-70 hover:opacity-100 cursor-pointer">×</button>
          </div>
        {/if}

        {#if creationMode === 'manual'}
          <!-- MODE A: MANUAL QUESTION -->
          <form onsubmit={importQuestion} class="grid grid-cols-1 lg:grid-cols-12 gap-4">
            <div class="lg:col-span-5 space-y-3">
              <div class="grid grid-cols-2 gap-2.5">
                <div>
                  <label for="q-subj" class="block text-xs font-medium text-slate-700 mb-1">Subject</label>
                  <select
                    id="q-subj"
                    bind:value={newSubject}
                    onchange={onNewSubjectChange}
                    class="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-xs bg-white"
                  >
                    <option value="Mathematics">Mathematics</option>
                    <option value="Science">Science</option>
                  </select>
                </div>
                <div>
                  <label for="q-topic" class="block text-xs font-medium text-slate-700 mb-1">Topic (incl. AI Syllabus)</label>
                  <select
                    id="q-topic"
                    bind:value={newTopic}
                    class="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-xs bg-white"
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
                  <select id="q-type" bind:value={newType} class="w-full rounded-lg border border-slate-300 px-2 py-2 text-xs bg-white">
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
                    class="w-full rounded-lg border border-slate-300 px-2 py-2 text-xs bg-white font-semibold"
                  />
                </div>
                <div>
                  <label for="q-diff" class="block text-xs font-medium text-slate-700 mb-1">Difficulty</label>
                  <select id="q-diff" bind:value={newDifficulty} class="w-full rounded-lg border border-slate-300 px-2 py-2 text-xs bg-white">
                    <option value="Easy">Easy</option>
                    <option value="Medium">Medium</option>
                    <option value="Hard">Hard</option>
                  </select>
                </div>
              </div>

              <div class="flex flex-wrap items-center justify-between gap-2">
                <div class="flex flex-wrap items-center gap-1">
                  <span class="text-[11px] font-medium text-slate-500">Quick:</span>
                  {#each [1, 2, 4, 5, 10] as preset}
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
                <label class="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-700 cursor-pointer">
                  <input type="checkbox" bind:checked={newIsCoreTopic} class="rounded border-slate-300 text-indigo-600" />
                  Core Topic
                </label>
              </div>

              <div class="flex items-center gap-3 text-xs">
                <span class="font-medium text-slate-600">Save Status:</span>
                <label class="inline-flex items-center gap-1 cursor-pointer">
                  <input type="radio" bind:group={newStatus} value="APPROVED" class="text-emerald-600" />
                  <span class="font-semibold text-emerald-700">Approved</span>
                </label>
                <label class="inline-flex items-center gap-1 cursor-pointer">
                  <input type="radio" bind:group={newStatus} value="PENDING" class="text-amber-600" />
                  <span class="font-semibold text-amber-700">Pending</span>
                </label>
              </div>
            </div>

            <div class="lg:col-span-7 space-y-3">
              <div>
                <label for="q-prompt" class="block text-xs font-medium text-slate-700 mb-1">Question Text</label>
                <textarea
                  id="q-prompt"
                  rows="2"
                  bind:value={newPrompt}
                  required
                  placeholder="Enter CBSE Class 10 question..."
                  class="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
                ></textarea>
              </div>
              <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                <div>
                  <label for="q-key" class="block text-xs font-medium text-slate-700 mb-1">Correct Answer</label>
                  <input
                    id="q-key"
                    type="text"
                    bind:value={newAnswerKey}
                    placeholder="Expected final answer"
                    class="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
                  />
                </div>
                <div>
                  <label for="q-rubric" class="block text-xs font-medium text-slate-700 mb-1">CBSE Marking Scheme (1 step/line)</label>
                  <textarea
                    id="q-rubric"
                    rows="2"
                    bind:value={newRubricText}
                    class="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                  ></textarea>
                </div>
              </div>
              {#if newType === 'MCQ'}
                <div class="grid grid-cols-1 sm:grid-cols-2 gap-2 p-3 rounded-lg bg-indigo-50/50 border border-indigo-200">
                  <div class="sm:col-span-2 text-[11px] font-semibold text-indigo-800">MCQ Options (A, B, C, D)</div>
                  <input type="text" bind:value={newOptA} placeholder="Option A (e.g. (A) 60)" aria-label="Option A" class="rounded border border-slate-300 px-2.5 py-1.5 text-xs bg-white" />
                  <input type="text" bind:value={newOptB} placeholder="Option B (e.g. (B) 30)" aria-label="Option B" class="rounded border border-slate-300 px-2.5 py-1.5 text-xs bg-white" />
                  <input type="text" bind:value={newOptC} placeholder="Option C (e.g. (C) 90)" aria-label="Option C" class="rounded border border-slate-300 px-2.5 py-1.5 text-xs bg-white" />
                  <input type="text" bind:value={newOptD} placeholder="Option D (e.g. (D) 120)" aria-label="Option D" class="rounded border border-slate-300 px-2.5 py-1.5 text-xs bg-white" />
                </div>
              {/if}
              <div class="flex justify-end">
                <button
                  type="submit"
                  class="px-5 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-xs shadow-sm cursor-pointer"
                >
                  Save Manual Question ({newStatus})
                </button>
              </div>
            </div>
          </form>
        {:else}
          <!-- MODE B: AI SYLLABUS PDF ANALYZER & QUESTION GENERATOR -->
          <div class="space-y-4">
            <div class="grid grid-cols-1 lg:grid-cols-12 gap-4">
              <div class="lg:col-span-5 space-y-3 bg-slate-50 border border-slate-200 rounded-xl p-4">
                <div class="flex items-center justify-between gap-2">
                  <label for="syl-subj-inline" class="text-xs font-semibold text-slate-700">Syllabus Subject</label>
                  <select id="syl-subj-inline" bind:value={sylSubject} class="rounded-lg border border-slate-300 px-2.5 py-1 text-xs bg-white">
                    <option value="Mathematics">Mathematics</option>
                    <option value="Science">Science</option>
                  </select>
                </div>

                <label class="flex flex-col items-center justify-center border-2 border-dashed border-purple-300 rounded-lg p-3 bg-white hover:bg-purple-50/40 cursor-pointer text-center">
                  <UploadCloud class="w-6 h-6 text-purple-600 mb-1" />
                  <span class="text-xs font-semibold text-slate-700">
                    {sylFileName ? sylFileName : 'Upload Syllabus PDF / DOCX / Image'}
                  </span>
                  <span class="text-[11px] text-slate-400">PDF, DOCX, JPG, or PNG</span>
                  <input type="file" accept=".pdf,.docx,.jpg,.jpeg,.png" class="hidden" onchange={onSylFileChange} />
                </label>

                {#if sylFileName}
                  <button type="button" onclick={clearSylFile} class="text-[11px] text-rose-600 hover:underline cursor-pointer">
                    Remove uploaded file
                  </button>
                {/if}

                <div>
                  <label for="syl-paste" class="block text-[11px] font-semibold text-slate-600 mb-1">Or paste syllabus text</label>
                  <textarea
                    id="syl-paste"
                    rows="3"
                    bind:value={sylPasteText}
                    placeholder="e.g. 1. Trigonometry: Sine Ratio, Identities&#10;2. Circles: Tangents to a Circle"
                    class="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs bg-white"
                  ></textarea>
                </div>

                <button
                  type="button"
                  onclick={analyzeSyllabusInline}
                  disabled={sylAnalyzing}
                  class="w-full inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-lg bg-purple-600 hover:bg-purple-700 disabled:opacity-60 text-white text-xs font-semibold cursor-pointer"
                >
                  {#if sylAnalyzing}
                    <Loader2 class="w-4 h-4 animate-spin" /> Analyzing Syllabus...
                  {:else}
                    <Sparkles class="w-4 h-4" /> Analyze Syllabus &amp; Extract Topics
                  {/if}
                </button>

                {#if sylError}
                  <p class="text-xs text-rose-600 font-medium">{sylError}</p>
                {/if}
              </div>

              <div class="lg:col-span-7 flex flex-col justify-between gap-3 bg-white border border-slate-200 rounded-xl p-4">
                <div class="space-y-3">
                  <div class="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h3 class="text-xs font-bold text-slate-900">
                        Extracted Chapters &amp; Topics — {$syllabusStore.subject} ({selectedAiTopicsList.length} selected)
                      </h3>
                      <p class="text-[11px] text-slate-500">Click topic pills to select them for AI question generation.</p>
                    </div>
                    <div class="flex gap-1.5 text-[11px]">
                      <button type="button" onclick={selectAllAiTopics} class="px-2 py-1 rounded border border-slate-200 hover:bg-slate-50 font-semibold cursor-pointer">
                        Select All
                      </button>
                      <button type="button" onclick={clearAiTopics} class="px-2 py-1 rounded border border-slate-200 hover:bg-slate-50 font-semibold cursor-pointer">
                        Clear
                      </button>
                    </div>
                  </div>

                  <div class="max-h-52 overflow-y-auto space-y-2.5 pr-1">
                    {#each $syllabusStore.chapters || [] as ch (ch.id)}
                      <div class="space-y-1">
                        <div class="flex items-center gap-1.5 text-[11px] font-bold text-slate-700">
                          <span>{ch.name}</span>
                          {#if ch.is_core}
                            <span class="px-1.5 py-0.2 rounded bg-indigo-50 text-indigo-700 text-[10px]">Core</span>
                          {/if}
                        </div>
                        <div class="flex flex-wrap gap-1.5">
                          {#each ch.topics || [] as t}
                            {@const active = !!selectedAiTopicKeys[`${ch.name}::${t}`]}
                            <button
                              type="button"
                              onclick={() => toggleAiTopicPill(ch.name, t)}
                              class="px-2.5 py-1 rounded-full text-[11px] font-medium border cursor-pointer transition-colors {active
                                ? 'bg-purple-600 text-white border-purple-600'
                                : 'bg-slate-50 text-slate-700 border-slate-200 hover:border-purple-400'}"
                            >
                              {t}
                            </button>
                          {/each}
                        </div>
                      </div>
                    {/each}
                  </div>
                </div>

                <!-- Generator Action Strip -->
                <div class="pt-3 border-t border-slate-100 space-y-2.5">
                  <div class="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                    <div>
                      <label for="aig-type" class="block text-[11px] font-semibold text-slate-600 mb-0.5">Type</label>
                      <select id="aig-type" bind:value={aiGenType} onchange={onAiGenTypeChange} class="w-full rounded border border-slate-300 px-2 py-1.5 bg-white">
                        <option value="MCQ">MCQ</option>
                        <option value="SHORT">SHORT</option>
                        <option value="LONG">LONG</option>
                      </select>
                    </div>
                    <div>
                      <label for="aig-marks" class="block text-[11px] font-semibold text-slate-600 mb-0.5">Marks (1–20)</label>
                      <input id="aig-marks" type="number" min="1" max="20" step="1" bind:value={aiGenMarks} class="w-full rounded border border-slate-300 px-2 py-1.5 bg-white font-semibold" />
                    </div>
                    <div>
                      <label for="aig-diff" class="block text-[11px] font-semibold text-slate-600 mb-0.5">Difficulty</label>
                      <select id="aig-diff" bind:value={aiGenDifficulty} class="w-full rounded border border-slate-300 px-2 py-1.5 bg-white">
                        <option value="Easy">Easy</option>
                        <option value="Medium">Medium</option>
                        <option value="Hard">Hard</option>
                      </select>
                    </div>
                    <div>
                      <label for="aig-cnt" class="block text-[11px] font-semibold text-slate-600 mb-0.5">Qs / Topic</label>
                      <input id="aig-cnt" type="number" min="1" max="5" step="1" bind:value={aiGenCountPerTopic} class="w-full rounded border border-slate-300 px-2 py-1.5 bg-white" />
                    </div>
                  </div>
                  <div class="flex flex-wrap items-center justify-between gap-2">
                    <div class="flex flex-wrap items-center gap-1.5">
                      {#each [1, 2, 4, 5, 10] as preset}
                        <button
                          type="button"
                          onclick={() => (aiGenMarks = preset)}
                          class="px-2 py-0.5 rounded text-[11px] font-semibold border cursor-pointer {Number(aiGenMarks) === preset
                            ? 'bg-purple-600 text-white border-purple-600'
                            : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-purple-50'}"
                        >
                          {preset}m
                        </button>
                      {/each}
                      <label class="inline-flex items-center gap-1 text-[11px] font-semibold text-slate-700 ml-1 cursor-pointer">
                        <input type="checkbox" bind:checked={aiGenIsCore} class="rounded border-slate-300 text-purple-600" />
                        Core
                      </label>
                    </div>
                    <button
                      type="button"
                      onclick={generateQuestionsForSelectedTopics}
                      disabled={aiGenerating || selectedAiTopicsList.length === 0}
                      class="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-purple-600 hover:bg-purple-700 disabled:opacity-50 text-white text-xs font-semibold cursor-pointer"
                    >
                      {#if aiGenerating}
                        <Loader2 class="w-3.5 h-3.5 animate-spin" /> Generating...
                      {:else}
                        <Sparkles class="w-3.5 h-3.5" /> Generate Questions for Selected Topics ({selectedAiTopicsList.length})
                      {/if}
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        {/if}
      </div>

      <!-- Unified Filter Bar & Approval List Directly Below -->
      <div class="space-y-3">
        <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-4 space-y-3">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div class="flex flex-wrap gap-1.5 text-xs">
              {#each [
                { key: 'All', label: `All (${$questionsStore.length})` },
                { key: 'PENDING', label: `Pending Approval (${pendingCount})` },
                { key: 'APPROVED', label: `Approved (${approvedCount})` },
                { key: 'manual', label: `Manual (${manualCount})` },
                { key: 'ai_syllabus', label: `AI Syllabus (${aiSyllabusCount})` }
              ] as pill}
                <button
                  type="button"
                  onclick={() => { qbListFilter = pill.key; qbPage = 1; }}
                  class="px-3 py-1.5 rounded-lg font-semibold border cursor-pointer transition-colors {qbListFilter === pill.key
                    ? pill.key === 'PENDING'
                      ? 'bg-amber-500 text-white border-amber-500'
                      : pill.key === 'ai_syllabus'
                        ? 'bg-purple-600 text-white border-purple-600'
                        : 'bg-indigo-600 text-white border-indigo-600'
                    : 'bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100'}"
                >
                  {pill.label}
                </button>
              {/each}
            </div>

            {#if pendingCount > 0}
              <button
                type="button"
                onclick={approveAllPending}
                class="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold shadow-sm cursor-pointer"
              >
                <CheckCircle2 class="w-4 h-4" /> Approve All Pending ({pendingCount})
              </button>
            {/if}
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-4 gap-2.5">
            <div class="relative sm:col-span-2">
              <Search class="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="text"
                bind:value={qbSearch}
                oninput={() => (qbPage = 1)}
                placeholder="Search question ID, prompt, topic, source..."
                class="w-full rounded-lg border border-slate-300 pl-9 pr-3 py-2 text-xs"
              />
            </div>
            <select
              bind:value={qbSubjectFilter}
              onchange={() => { qbTopicFilter = 'All'; qbPage = 1; }}
              aria-label="Subject filter"
              class="rounded-lg border border-slate-300 px-2.5 py-2 text-xs bg-white"
            >
              <option value="All">All Subjects</option>
              <option value="Mathematics">Mathematics</option>
              <option value="Science">Science</option>
            </select>
            <select
              bind:value={qbTopicFilter}
              onchange={() => (qbPage = 1)}
              aria-label="Topic filter"
              class="rounded-lg border border-slate-300 px-2.5 py-2 text-xs bg-white"
            >
              <option value="All">All Topics ({availableTopicsForFilter.length})</option>
              {#each availableTopicsForFilter as t}
                <option value={t.topic}>{t.subject}: {t.topic}</option>
              {/each}
            </select>
          </div>
          <div class="text-right text-[11px] text-slate-500">
            Showing {pagedQuestions.length} of {filteredQuestions.length} questions (Page {safePage}/{totalPages})
          </div>
        </div>

        <div class="space-y-3">
          {#each pagedQuestions as q (q.id)}
            {@const isAiSrc = q.source === 'ai_syllabus'}
            <div class="bg-white rounded-xl border {q.status === 'PENDING' ? 'border-amber-300' : 'border-slate-200'} shadow-sm p-4 flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4">
              <div class="space-y-2 flex-1">
                <div class="flex flex-wrap items-center gap-2">
                  <span class="text-xs font-bold text-slate-700 bg-slate-100 px-2 py-0.5 rounded">{q.id}</span>
                  <span class="text-[11px] font-semibold px-2 py-0.5 rounded-full {isAiSrc ? 'bg-purple-100 text-purple-700 border border-purple-200' : 'bg-sky-50 text-sky-700 border border-sky-200'}">
                    {isAiSrc ? 'AI Syllabus' : 'Manual'}
                  </span>
                  {#if q.isCoreTopic}
                    <span class="text-[10px] font-bold px-1.5 py-0.5 rounded bg-indigo-100 text-indigo-700">Core</span>
                  {/if}
                  <span class="text-xs font-medium text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded">{q.subject} &bull; {q.topic}</span>
                  <span class="text-xs text-slate-600">{q.type} &bull; {q.marks}m &bull; {q.difficulty}</span>
                  {#if q.status === 'APPROVED'}
                    <span class="inline-flex items-center gap-1 text-xs font-medium text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded-full">
                      <CheckCircle2 class="w-3.5 h-3.5" /> Approved
                    </span>
                  {:else}
                    <span class="inline-flex items-center gap-1 text-xs font-medium text-amber-700 bg-amber-50 px-2 py-0.5 rounded-full">
                      <Clock class="w-3.5 h-3.5" /> Pending
                    </span>
                  {/if}
                </div>
                <div class="flex flex-wrap items-center gap-1.5 text-[11px]">
                  <label for="qm-{q.id}" class="font-semibold text-slate-600">Edit Marks:</label>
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
              <div class="shrink-0 flex sm:flex-col gap-2">
                {#if q.status === 'PENDING'}
                  <button
                    type="button"
                    onclick={() => approveQuestion(q.id)}
                    class="inline-flex items-center justify-center gap-1 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold px-3 py-2 rounded-lg cursor-pointer"
                  >
                    <CheckCircle2 class="w-3.5 h-3.5" /> Approve
                  </button>
                {/if}
                <button
                  type="button"
                  onclick={() => deleteQuestion(q)}
                  class="inline-flex items-center justify-center gap-1 border border-rose-200 text-rose-600 hover:bg-rose-50 text-xs font-semibold px-3 py-2 rounded-lg cursor-pointer"
                >
                  <Trash2 class="w-3.5 h-3.5" /> {q.status === 'PENDING' ? 'Reject' : 'Delete'}
                </button>
              </div>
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
    {#if bpErrorMsg}
      <div class="mb-4 px-4 py-2.5 rounded-lg bg-amber-50 border border-amber-200 text-amber-800 text-xs font-medium flex items-center justify-between gap-2">
        <span>{bpErrorMsg}</span>
        <button type="button" onclick={() => (bpErrorMsg = '')} class="font-bold opacity-70 hover:opacity-100 cursor-pointer">×</button>
      </div>
    {/if}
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

          {#if selectedIds.length > 0}
            <button
              type="button"
              onclick={clearBlueprintSelection}
              class="px-2.5 py-1 rounded-md bg-rose-50 text-rose-700 border border-rose-200 hover:bg-rose-100 font-semibold cursor-pointer"
            >
              Clear Selection
            </button>
          {/if}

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
                    <span class="text-[10px] font-semibold px-1.5 py-0.5 rounded-full {q.source === 'ai_syllabus' ? 'bg-purple-100 text-purple-700' : 'bg-sky-50 text-sky-700'}">
                      {q.source === 'ai_syllabus' ? 'AI Syllabus' : 'Manual'}
                    </span>
                    {#if q.isCoreTopic}
                      <span class="text-[10px] font-bold px-1.5 py-0.5 rounded bg-indigo-100 text-indigo-700">Core</span>
                    {/if}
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
  <!-- TAB 7: AI EVALUATION & RELEASE (LAST TAB) -->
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
