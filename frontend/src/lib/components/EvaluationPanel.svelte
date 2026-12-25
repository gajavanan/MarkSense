<script>
  import { onMount } from 'svelte';
  import {
    apiClient,
    getTeacherStudents,
    getTeacherEvaluations,
    finalizeSubmittedEvaluationLocal
  } from '$lib/api/client';
  import {
    evaluationStore,
    selectedStudentId,
    mergeEvaluationsIntoStore,
    normalizeEvaluation,
    deriveEvalStage,
    sortEvaluationsNewestFirst,
    runLocalAiEvaluation,
    roundHalf
  } from '$lib/stores/evaluationStore';
  import {
    completedTestsStore,
    usersStore,
    mergeStudentsIntoUsers,
    submittedEvaluationsStore,
    publishedPapersStore
  } from '$lib/stores/centerData';
  import {
    Sparkles,
    CheckCircle2,
    XCircle,
    Search,
    Check,
    ClipboardCheck,
    Loader2,
    AlertCircle
  } from 'lucide-svelte';

  let batchFilter = $state('All');
  let paperFilter = $state('All');
  let statusFilter = $state('All');
  let searchQuery = $state('');

  let selectedAttemptId = $state(null);
  let draftMarks = $state({});
  let draftFeedback = $state({});
  let isEvaluatingSheet = $state(false);
  let isUpdatingMarks = $state(false);
  let bannerMsg = $state('');
  let bannerType = $state('success'); // 'success' | 'error'

  onMount(async () => {
    if ($submittedEvaluationsStore.length > 0) {
      mergeEvaluationsIntoStore($submittedEvaluationsStore);
    }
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
      // Offline / local fallback already loaded from localStorage & centerData
    }
  });

  // Deduplicated student roster combining evaluation submissions and centerData users
  let unifiedStudents = $derived.by(() => {
    const byId = new Map();
    for (const u of $usersStore) {
      if ((u.role || '').toUpperCase() !== 'STUDENT') continue;
      const sid = u.student_id || u.id;
      byId.set(sid, {
        student_id: sid,
        student_name: u.full_name || u.name || sid,
        student_login_id: u.login_id || u.loginId || sid,
        batch: u.batch || 'Batch A'
      });
    }
    for (const s of $evaluationStore) {
      if (!s?.student_id) continue;
      if (!byId.has(s.student_id)) {
        byId.set(s.student_id, {
          student_id: s.student_id,
          student_name: s.student_name || s.student_id,
          student_login_id: s.student_login_id || s.student_id,
          batch: s.batch || 'Batch A'
        });
      }
    }
    return Array.from(byId.values()).sort((a, b) => {
      const ba = a.batch === 'Batch A' ? 0 : 1;
      const bb = b.batch === 'Batch A' ? 0 : 1;
      if (ba !== bb) return ba - bb;
      return String(a.student_id).localeCompare(String(b.student_id));
    });
  });

  let paperOptions = $derived.by(() => {
    const map = new Map();
    for (const s of $evaluationStore) {
      if (s?.paper_id) map.set(s.paper_id, s.paper_title || s.paper_id);
    }
    for (const p of $publishedPapersStore) {
      if (p?.id && !map.has(p.id)) map.set(p.id, p.title || p.id);
    }
    return Array.from(map.entries());
  });

  let filteredSubmissions = $derived.by(() => {
    const filtered = $evaluationStore.filter((s) => {
      if (batchFilter !== 'All' && s.batch !== batchFilter) return false;
      if (paperFilter !== 'All' && s.paper_id !== paperFilter) return false;
      if (statusFilter !== 'All') {
        const stage = deriveEvalStage(s.status, s.eval_status);
        const matchesPending =
          (statusFilter === 'PENDING_AI_EVAL' || statusFilter === 'SUBMITTED' || statusFilter === 'PENDING') &&
          stage === 'PENDING';
        const matchesAi = statusFilter === 'AI_EVALUATED' && stage === 'AI_EVALUATED';
        const matchesFinal =
          (statusFilter === 'UPDATED_FINALIZED' || statusFilter === 'FINALIZED') && stage === 'FINALIZED';
        if (!matchesPending && !matchesAi && !matchesFinal && s.status !== statusFilter) return false;
      }
      const q = searchQuery.trim().toLowerCase();
      if (q) {
        const hay = `${s.student_name} ${s.student_id} ${s.student_login_id} ${s.paper_title} ${s.paper_id} ${s.subject}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
    return sortEvaluationsNewestFirst(filtered);
  });

  let selectedRosterStudent = $derived(
    $selectedStudentId
      ? unifiedStudents.find((st) => st.student_id === $selectedStudentId) || null
      : null
  );

  let activeSubmission = $derived.by(() => {
    if (selectedAttemptId) {
      const byAtt = $evaluationStore.find((s) => s.attempt_id === selectedAttemptId);
      if (byAtt && (!$selectedStudentId || byAtt.student_id === $selectedStudentId)) {
        return normalizeEvaluation(byAtt);
      }
    }
    if ($selectedStudentId) {
      const byStu = $evaluationStore.find((s) => s.student_id === $selectedStudentId);
      return byStu ? normalizeEvaluation(byStu) : null;
    }
    const fallback = filteredSubmissions[0] || $evaluationStore[0] || null;
    return fallback ? normalizeEvaluation(fallback) : null;
  });

  let activePrimaryQuestion = $derived.by(() => {
    if (!activeSubmission) return null;
    const qs = activeSubmission.questions || [];
    return qs.find((q) => q.type === 'SHORT' || q.type === 'LONG') || qs[0] || null;
  });

  let activeDropdownStudentId = $derived(
    $selectedStudentId || activeSubmission?.student_id || ''
  );

  // Hydrate draft inputs whenever activeSubmission changes
  $effect(() => {
    if (!activeSubmission) return;
    if (selectedAttemptId !== activeSubmission.attempt_id) {
      selectedAttemptId = activeSubmission.attempt_id;
    }
    const nextMarks = {};
    const nextFeedback = {};
    for (const q of activeSubmission.questions) {
      nextMarks[q.question_id] =
        q.awarded_marks !== null && q.awarded_marks !== undefined ? q.awarded_marks : '';
      nextFeedback[q.question_id] = q.teacher_feedback || '';
    }
    draftMarks = nextMarks;
    draftFeedback = nextFeedback;
  });

  let liveTotalAwarded = $derived.by(() => {
    if (!activeSubmission) return 0;
    return roundHalf(
      activeSubmission.questions.reduce((sum, q) => {
        const raw = draftMarks[q.question_id];
        if (raw === '' || raw === null || raw === undefined) return sum;
        const num = Number(raw);
        return sum + (Number.isFinite(num) ? num : 0);
      }, 0)
    );
  });

  let evalCounters = $derived.by(() => {
    let pending = 0;
    let aiEvaluated = 0;
    let finalized = 0;
    for (const s of $evaluationStore) {
      const stage = deriveEvalStage(s.status, s.eval_status);
      if (stage === 'FINALIZED') finalized++;
      else if (stage === 'AI_EVALUATED') aiEvaluated++;
      else pending++;
    }
    return { pending, aiEvaluated, finalized, total: $evaluationStore.length };
  });

  // Order questions: MCQ first -> SHORT -> LONG (regardless of custom mark weights)
  let orderedQuestions = $derived.by(() => {
    if (!activeSubmission?.questions) return [];
    const rank = (q) => {
      if (q.type === 'MCQ') return 0;
      if (q.type === 'SHORT') return 1;
      return 2;
    };
    return [...activeSubmission.questions].sort((a, b) => rank(a) - rank(b));
  });

  function stepDraftMark(q, delta) {
    if (!q) return;
    const raw = draftMarks[q.question_id];
    const current = raw === '' || raw === null || raw === undefined ? 0 : Number(raw);
    const next = roundHalf(Math.max(0, Math.min(Number(q.max_marks), current + delta)));
    draftMarks = { ...draftMarks, [q.question_id]: next };
  }

  function handleSubmissionDropdownChange(e) {
    const attId = e.currentTarget.value;
    if (!attId) return;
    selectSubmission(attId);
  }

  function statusBadgeMeta(status, evalStatus = null) {
    const stage = deriveEvalStage(status, evalStatus);
    if (stage === 'FINALIZED') {
      return { label: 'Finalized & Released', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' };
    }
    if (stage === 'AI_EVALUATED') {
      return { label: 'AI Evaluated', cls: 'bg-purple-50 text-purple-700 border-purple-200' };
    }
    return { label: 'Needs Evaluation', cls: 'bg-amber-50 text-amber-800 border-amber-300' };
  }

  function confidenceBadgeClass(label) {
    if (label === 'High') return 'bg-emerald-100 text-emerald-800 border-emerald-200';
    if (label === 'Medium') return 'bg-amber-100 text-amber-800 border-amber-200';
    return 'bg-rose-100 text-rose-800 border-rose-200';
  }

  function selectSubmission(attemptId) {
    const found = $evaluationStore.find((s) => s.attempt_id === attemptId);
    selectedAttemptId = attemptId;
    if (found?.student_id) {
      selectedStudentId.set(found.student_id);
    }
    bannerMsg = '';
  }

  function handleStudentDropdownChange(e) {
    const sid = e.currentTarget.value;
    selectedStudentId.set(sid || null);
    const matchingAttempt = $evaluationStore.find((s) => s.student_id === sid);
    selectedAttemptId = matchingAttempt ? matchingAttempt.attempt_id : null;
    bannerMsg = '';
  }

  async function aiEvaluateFullSheet() {
    if (!activeSubmission) return;
    isEvaluatingSheet = true;
    bannerMsg = '';
    const attId = activeSubmission.attempt_id;

    try {
      const res = await apiClient.post(`/teacher/evaluations/${attId}/ai-evaluate`, {});
      evaluationStore.update((list) =>
        list.map((s) => (s.attempt_id === attId ? res.data : s))
      );
    } catch {
      // Deterministic local rubric evaluator fallback
      evaluationStore.update((list) =>
        list.map((s) => {
          if (s.attempt_id !== attId) return s;
          return {
            ...s,
            status: s.status === 'UPDATED_FINALIZED' ? 'UPDATED_FINALIZED' : 'AI_EVALUATED',
            questions: s.questions.map((q) => {
              const ai = runLocalAiEvaluation(q);
              return { ...q, ...ai };
            })
          };
        })
      );
    } finally {
      isEvaluatingSheet = false;
      bannerType = 'success';
      bannerMsg =
        'AI step-wise evaluation complete. Draft suggestions are ready — review and click "Update & Release Marks" to finalize.';
    }
  }

  function acceptSingleAiMark(q) {
    if (q.ai_suggested_marks === null || q.ai_suggested_marks === undefined) return;
    draftMarks = { ...draftMarks, [q.question_id]: roundHalf(q.ai_suggested_marks) };
    if (q.ai_feedback && !draftFeedback[q.question_id]) {
      draftFeedback = { ...draftFeedback, [q.question_id]: q.ai_feedback };
    }
  }

  function acceptAllAiMarks() {
    if (!activeSubmission) return;
    const nextMarks = { ...draftMarks };
    const nextFb = { ...draftFeedback };
    let copied = 0;
    for (const q of activeSubmission.questions) {
      if (q.ai_suggested_marks !== null && q.ai_suggested_marks !== undefined) {
        nextMarks[q.question_id] = roundHalf(q.ai_suggested_marks);
        if (q.ai_feedback && !nextFb[q.question_id]) {
          nextFb[q.question_id] = q.ai_feedback;
        }
        copied++;
      }
    }
    draftMarks = nextMarks;
    draftFeedback = nextFb;
    bannerType = 'success';
    bannerMsg = copied > 0
      ? `Copied ${copied} AI suggested mark(s) into the draft inputs. Click "Update & Release Marks" to finalize.`
      : 'Run "AI Evaluate Full Sheet" first to generate draft suggestions.';
  }

  function syncFinalizedToStudentPortal(sub, updatesMap) {
    const testId = sub.paper_id;
    const totalScore = roundHalf(
      sub.questions.reduce((acc, q) => acc + (updatesMap[q.question_id]?.awarded_marks ?? 0), 0)
    );
    const maxMarks = roundHalf(sub.total_possible);

    // 1. Update completedTestsStore so Student Result & Mistake Review updates live
    const items = sub.questions.map((q) => {
      const upd = updatesMap[q.question_id];
      const schemeLines = Array.isArray(q.marking_scheme) ? q.marking_scheme : [];
      const modelSol = [
        ...schemeLines.map((s, i) => `Step ${i + 1}: ${s}`),
        q.answer_key ? `Final Answer: ${q.answer_key}` : ''
      ]
        .filter(Boolean)
        .join('\n');
      return {
        qId: q.question_id,
        questionId: q.question_id,
        question_id: q.question_id,
        topic: q.topic,
        subject: sub.subject,
        type: q.type,
        question_type: q.type,
        maxMarks: q.max_marks,
        max_marks: q.max_marks,
        awardedMarks: upd.awarded_marks,
        awarded_marks: upd.awarded_marks,
        is_correct: upd.awarded_marks >= q.max_marks && q.max_marks > 0,
        prompt: q.prompt,
        question_text: q.prompt,
        typedAnswer: q.student_answer,
        studentAnswer: q.student_answer,
        student_answer: q.student_answer,
        correct_answer: q.answer_key || '',
        answer_key: q.answer_key || '',
        model_solution: modelSol,
        marking_scheme: schemeLines,
        stepFeedback: upd.teacher_feedback || q.ai_feedback || 'Confirmed by teacher.',
        step_feedback: upd.teacher_feedback || q.ai_feedback || 'Confirmed by teacher.',
        teacherFeedback: upd.teacher_feedback || '',
        improvement_suggestion: q.improvement_suggestion || ''
      };
    });

    completedTestsStore.update((tests) => {
      const idx = tests.findIndex((t) => t.id === testId && t.batch === sub.batch);
      if (idx >= 0) {
        const copy = [...tests];
        copy[idx] = {
          ...copy[idx],
          attemptsByStudent: {
            ...copy[idx].attemptsByStudent,
            [sub.student_id]: {
              attemptId: sub.attempt_id,
              totalScore,
              maxMarks,
              items
            }
          }
        };
        return copy;
      }
      return [
        {
          id: testId,
          title: sub.paper_title,
          subject: sub.subject,
          batch: sub.batch,
          date: new Date().toISOString().slice(0, 10),
          maxMarks,
          attemptsByStudent: {
            [sub.student_id]: {
              attemptId: sub.attempt_id,
              totalScore,
              maxMarks,
              items
            }
          }
        },
        ...tests
      ];
    });

    // 2. Recalculate smoothed topic mastery (earned + 2) / (possible + 4) inside usersStore
    usersStore.update((users) =>
      users.map((u) => {
        if (u.id !== sub.student_id) return u;
        const history = structuredClone(u.topicHistory || []);
        for (const q of sub.questions) {
          const upd = updatesMap[q.question_id];
          const existing = history.find((h) => h.topic === q.topic);
          if (existing) {
            existing.earned = roundHalf((Number(existing.earned) || 0) + upd.awarded_marks);
            existing.possible = roundHalf((Number(existing.possible) || 0) + Number(q.max_marks));
            existing.gradedQuestions = (Number(existing.gradedQuestions) || 0) + 1;
          } else {
            history.push({
              subject: sub.subject,
              topic: q.topic,
              earned: upd.awarded_marks,
              possible: Number(q.max_marks),
              gradedQuestions: 1
            });
          }
        }
        return { ...u, isNewStudent: false, topicHistory: history };
      })
    );
  }

  async function updateStudentMarks() {
    if (!activeSubmission) return;
    bannerMsg = '';

    const updates = [];
    const updatesMap = {};
    for (const q of activeSubmission.questions) {
      const raw = draftMarks[q.question_id];
      const val = raw === '' || raw === null || raw === undefined ? 0 : Number(raw);
      if (!Number.isFinite(val) || val < 0 || val > q.max_marks) {
        bannerType = 'error';
        bannerMsg = `Invalid mark for ${q.question_id}: must be between 0 and ${q.max_marks}.`;
        return;
      }
      if (Math.abs(val * 2 - Math.round(val * 2)) > 1e-6) {
        bannerType = 'error';
        bannerMsg = `Invalid mark for ${q.question_id}: must use 0.5-mark CBSE increments.`;
        return;
      }
      const rounded = roundHalf(val);
      const fb = (draftFeedback[q.question_id] || '').trim();
      updates.push({
        question_id: q.question_id,
        awarded_marks: rounded,
        teacher_feedback: fb
      });
      updatesMap[q.question_id] = { awarded_marks: rounded, teacher_feedback: fb };
    }

    isUpdatingMarks = true;
    const attId = activeSubmission.attempt_id;
    let updatedSub = null;

    try {
      const res = await apiClient.patch(`/teacher/evaluations/${attId}/marks`, { updates });
      updatedSub = res.data?.submission;
      if (updatedSub) {
        evaluationStore.update((list) =>
          list.map((s) => (s.attempt_id === attId ? updatedSub : s))
        );
      }
    } catch {
      // Local persistence fallback
      evaluationStore.update((list) =>
        list.map((s) => {
          if (s.attempt_id !== attId) return s;
          const nextQs = s.questions.map((q) => ({
            ...q,
            awarded_marks: updatesMap[q.question_id].awarded_marks,
            teacher_feedback: updatesMap[q.question_id].teacher_feedback
          }));
          const totalAwarded = roundHalf(
            nextQs.reduce((sum, q) => sum + (q.awarded_marks ?? 0), 0)
          );
          updatedSub = {
            ...s,
            status: 'UPDATED_FINALIZED',
            total_awarded: totalAwarded,
            questions: nextQs
          };
          return updatedSub;
        })
      );
    } finally {
      isUpdatingMarks = false;
    }

    if (updatedSub) {
      finalizeSubmittedEvaluationLocal(updatedSub, updatesMap);
      submittedEvaluationsStore.update((list) => {
        const idx = list.findIndex(
          (s) =>
            s.attempt_id === updatedSub.attempt_id ||
            (s.student_id === updatedSub.student_id && s.paper_id === updatedSub.paper_id)
        );
        const entry = {
          ...(idx >= 0 ? list[idx] : {}),
          ...updatedSub,
          status: 'FINALIZED',
          eval_status: 'FINALIZED'
        };
        if (idx >= 0) {
          const copy = [...list];
          copy[idx] = entry;
          return copy;
        }
        return [entry, ...list];
      });
      syncFinalizedToStudentPortal(updatedSub, updatesMap);
    }

    bannerType = 'success';
    bannerMsg = `Final marks (${liveTotalAwarded} / ${activeSubmission.total_possible}) updated & released for ${activeSubmission.student_name}. Live student mastery & result review recalculated.`;
  }
</script>

<div class="space-y-4">
  <!-- Unified Tab 8 Header: Filters, Submission Selector & Progress Counter -->
  <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-4 space-y-3">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex items-center gap-2">
        <ClipboardCheck class="w-5 h-5 text-purple-600" />
        <div>
          <h2 class="text-base font-bold text-slate-900">8. AI Evaluation &amp; Release</h2>
          <p class="text-[11px] text-slate-500">
            Review auto-scored MCQs, run AI step evaluation, adjust marks in 0.5 increments, and release results to the Student Portal.
          </p>
        </div>
      </div>

      <!-- Compact Progress Counter -->
      <div class="flex flex-wrap items-center gap-2 text-[11px] font-semibold">
        <span class="px-2.5 py-1 rounded-full bg-amber-50 text-amber-800 border border-amber-200">
          Pending: {evalCounters.pending}
        </span>
        <span class="px-2.5 py-1 rounded-full bg-purple-50 text-purple-700 border border-purple-200">
          AI Evaluated: {evalCounters.aiEvaluated}
        </span>
        <span class="px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
          Finalized: {evalCounters.finalized} / {evalCounters.total}
        </span>
      </div>
    </div>

    <div class="grid grid-cols-1 md:grid-cols-12 gap-2.5 text-xs pt-2 border-t border-slate-100">
      <div class="md:col-span-4">
        <label for="eval-paper-top" class="block text-[11px] font-semibold text-slate-600 mb-1">
          Assessment / Paper Filter
        </label>
        <select
          id="eval-paper-top"
          bind:value={paperFilter}
          class="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 bg-white font-medium"
        >
          <option value="All">All Assessments</option>
          {#each paperOptions as [pid, ptitle]}
            <option value={pid}>{ptitle}</option>
          {/each}
        </select>
      </div>

      <div class="md:col-span-5">
        <label for="eval-submission-top" class="block text-[11px] font-semibold text-slate-600 mb-1">
          Student Submission Selector ({filteredSubmissions.length} shown)
        </label>
        <select
          id="eval-submission-top"
          value={activeSubmission?.attempt_id || ''}
          onchange={handleSubmissionDropdownChange}
          class="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 bg-white font-medium"
        >
          {#each filteredSubmissions as sub (sub.attempt_id)}
            {@const meta = statusBadgeMeta(sub.status, sub.eval_status)}
            <option value={sub.attempt_id}>
              {sub.student_name} ({sub.student_id} &bull; {sub.batch}) — {sub.total_awarded}/{sub.total_possible} — {meta.label}
            </option>
          {/each}
          {#if filteredSubmissions.length === 0}
            <option value="">No matching submissions</option>
          {/if}
        </select>
      </div>

      <div class="md:col-span-3">
        <label for="eval-status-top" class="block text-[11px] font-semibold text-slate-600 mb-1">
          Status Filter
        </label>
        <select
          id="eval-status-top"
          bind:value={statusFilter}
          class="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 bg-white"
        >
          <option value="All">All Statuses</option>
          <option value="SUBMITTED">Needs Evaluation</option>
          <option value="AI_EVALUATED">AI Evaluated</option>
          <option value="FINALIZED">Finalized &amp; Released</option>
        </select>
      </div>
    </div>
  </div>

<div class="grid grid-cols-1 lg:grid-cols-12 gap-6">
  <!-- LEFT PANEL: Student Submissions List -->
  <div class="lg:col-span-4 bg-white rounded-xl border border-slate-200 shadow-sm p-4 space-y-4 h-fit">
    <div class="flex items-center justify-between gap-2">
      <h3 class="text-sm font-bold text-slate-900">Submission Queue</h3>
      <span class="text-[11px] font-semibold text-slate-500">{filteredSubmissions.length} shown</span>
    </div>

    <!-- Roster Jump & Batch/Search Filters -->
    <div class="space-y-2 text-xs">
      <div>
        <label for="eval-roster-dropdown" class="block text-[11px] font-semibold text-slate-600 mb-1">
          Jump to Any Student ({unifiedStudents.length} total)
        </label>
        <select
          id="eval-roster-dropdown"
          value={activeDropdownStudentId}
          onchange={handleStudentDropdownChange}
          class="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 bg-white font-medium"
        >
          {#each unifiedStudents as st (st.student_id)}
            <option value={st.student_id}>
              {st.student_name} ({st.student_id} &bull; {st.student_login_id} &bull; {st.batch})
            </option>
          {/each}
        </select>
      </div>

      <select bind:value={batchFilter} aria-label="Filter by Batch" class="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 bg-white">
        <option value="All">All Batches</option>
        <option value="Batch A">Batch A</option>
        <option value="Batch B">Batch B</option>
      </select>

      <div class="relative">
        <Search class="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2" />
        <input
          type="text"
          bind:value={searchQuery}
          placeholder="Search student, ID, or paper..."
          class="w-full rounded-lg border border-slate-300 pl-8 pr-3 py-1.5 bg-white"
        />
      </div>
    </div>

    <!-- Submissions List -->
    <div class="space-y-2 max-h-[600px] overflow-y-auto pr-1">
      {#each filteredSubmissions as sub (sub.attempt_id)}
        {@const badge = statusBadgeMeta(sub.status, sub.eval_status)}
        {@const isSelected = activeSubmission?.attempt_id === sub.attempt_id}
        <button
          type="button"
          onclick={() => selectSubmission(sub.attempt_id)}
          class="w-full text-left p-3 rounded-xl border transition-colors cursor-pointer {isSelected
            ? 'border-purple-500 bg-purple-50/50 shadow-xs'
            : 'border-slate-200 hover:bg-slate-50'}"
        >
          <div class="flex items-start justify-between gap-2">
            <div>
              <p class="text-sm font-bold text-slate-900">{sub.student_name}</p>
              <p class="text-[11px] font-mono text-slate-500">{sub.student_id} &bull; {sub.student_login_id} &bull; {sub.batch}</p>
            </div>
            <span class="text-xs font-bold text-slate-800 shrink-0">
              {sub.total_awarded} / {sub.total_possible}
            </span>
          </div>
          <p class="text-[11px] text-slate-600 mt-1 truncate">
            {sub.paper_title} &bull; {sub.subject} &bull; {sub.total_possible} Marks
          </p>
          <div class="mt-2 flex items-center justify-between gap-2">
            <span class="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-semibold border {badge.cls}">
              {badge.label}
            </span>
            <span class="text-[10px] font-mono text-slate-400 truncate">{sub.paper_id}</span>
          </div>
        </button>
      {/each}

      {#if filteredSubmissions.length === 0}
        <p class="text-xs text-slate-500 text-center py-6">No submissions match your filters.</p>
      {/if}
    </div>
  </div>

  <!-- RIGHT PANEL: Active Submission Evaluation -->
  <div class="lg:col-span-8 space-y-4">
    {#if activeSubmission}
      {@const activeBadge = statusBadgeMeta(activeSubmission.status, activeSubmission.eval_status)}
      <!-- Top Action Bar / Dynamic AI-Assisted Written Answer Evaluation Summary Card -->
      <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-4">
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div class="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wide text-purple-700 mb-1">
              <Sparkles class="w-3.5 h-3.5" /> AI-Assisted Written Answer Evaluation
            </div>
            <div class="flex flex-wrap items-center gap-2">
              <h2 class="text-lg font-bold text-slate-900">{activeSubmission.student_name}</h2>
              <span class="text-xs font-mono px-2 py-0.5 rounded bg-slate-200 text-slate-800 font-semibold">{activeSubmission.student_id}</span>
              <span class="text-xs font-mono px-2 py-0.5 rounded bg-slate-100 text-slate-700">{activeSubmission.student_login_id}</span>
              <span class="text-xs px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 font-semibold">{activeSubmission.batch}</span>
              <span class="text-xs px-2 py-0.5 rounded bg-purple-50 text-purple-700 font-medium">{activeSubmission.subject} &bull; {activeSubmission.topic}</span>
              <span class="text-[11px] px-2.5 py-0.5 rounded-full border font-semibold {activeBadge.cls}">{activeBadge.label}</span>
            </div>
            <p class="text-xs text-slate-500 mt-1">{activeSubmission.paper_title} &bull; {activeSubmission.attempt_id}</p>
          </div>
          <div class="text-right">
            <p class="text-[11px] text-slate-500 uppercase font-semibold">Teacher Awarded</p>
            <p class="text-2xl font-bold text-slate-900">
              {liveTotalAwarded} <span class="text-sm font-medium text-slate-500">/ {activeSubmission.total_possible}</span>
            </p>
          </div>
        </div>

        {#if activePrimaryQuestion}
          <div class="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs pt-2 border-t border-slate-100">
            <div class="p-3 rounded-lg bg-slate-50 border border-slate-200">
              <p class="font-bold text-slate-700 mb-1">Student Typed Answer</p>
              <pre class="whitespace-pre-wrap font-sans text-slate-800">{activePrimaryQuestion.student_answer || activeSubmission.typed_answer || '(No typed answer submitted)'}</pre>
            </div>
            <div class="p-3 rounded-lg bg-slate-50 border border-slate-200 space-y-1">
              <p class="font-bold text-slate-700">Expected Answer</p>
              <p class="text-emerald-800 font-medium">{activePrimaryQuestion.answer_key || activeSubmission.expected_answer || '—'}</p>
              <p class="font-bold text-slate-700 pt-1">AI Evaluation Breakdown</p>
              {#if (activePrimaryQuestion.ai_step_breakdown || activeSubmission.ai_breakdown || []).length > 0}
                <ul class="space-y-0.5 text-slate-700">
                  {#each (activePrimaryQuestion.ai_step_breakdown || activeSubmission.ai_breakdown) as step}
                    <li>&bull; {step.step_label || step.criterion}: <strong>{step.awarded_step_marks ?? step.awarded}/{step.max_step_marks ?? step.max}m</strong></li>
                  {/each}
                </ul>
              {:else}
                <p class="text-slate-500">Click "AI Evaluate Full Sheet" to generate breakdown.</p>
              {/if}
            </div>
          </div>
        {/if}

        <div class="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-100">
          <button
            type="button"
            onclick={aiEvaluateFullSheet}
            disabled={isEvaluatingSheet}
            class="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-purple-600 hover:bg-purple-700 disabled:opacity-60 text-white text-xs font-semibold cursor-pointer"
          >
            {#if isEvaluatingSheet}
              <Loader2 class="w-4 h-4 animate-spin" /> Evaluating...
            {:else}
              <Sparkles class="w-4 h-4" /> AI Evaluate Full Sheet
            {/if}
          </button>

          <button
            type="button"
            onclick={acceptAllAiMarks}
            class="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-purple-300 bg-purple-50 hover:bg-purple-100 text-purple-700 text-xs font-semibold cursor-pointer"
          >
            <Check class="w-4 h-4" /> Accept All AI Marks
          </button>

          <button
            type="button"
            onclick={updateStudentMarks}
            disabled={isUpdatingMarks}
            class="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 disabled:opacity-60 text-white text-xs font-semibold cursor-pointer"
          >
            <CheckCircle2 class="w-4 h-4" />
            {isUpdatingMarks ? 'Updating & Releasing...' : 'Update & Release Marks'}
          </button>
        </div>

        {#if bannerMsg}
          <div class="text-xs font-medium px-3 py-2 rounded-lg border {bannerType === 'error'
            ? 'bg-rose-50 border-rose-200 text-rose-800'
            : 'bg-emerald-50 border-emerald-200 text-emerald-800'}">
            {bannerMsg}
          </div>
        {/if}
      </div>

      <!-- Per-Question Evaluation Cards (MCQs first, then Short, then Long with dynamic max_marks) -->
      <div class="space-y-4">
        {#each orderedQuestions as q, idx (q.question_id)}
          <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-5 space-y-4">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <div class="flex flex-wrap items-center gap-2">
                <span class="text-xs font-mono font-bold bg-slate-100 text-slate-700 px-2 py-0.5 rounded">{q.question_id}</span>
                <span class="text-xs font-semibold text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded">{q.section}</span>
                <span class="text-xs text-slate-600">{q.topic}</span>
                {#if q.type === 'MCQ'}
                  <span class="text-[11px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200 px-2 py-0.5 rounded-full">
                    Auto-Scored MCQ{q.auto_score !== null && q.auto_score !== undefined ? `: ${q.auto_score}/${q.max_marks}` : ''}
                  </span>
                {/if}
              </div>
              <span class="text-xs font-bold bg-slate-900 text-white px-2.5 py-0.5 rounded-full">
                Max {q.max_marks}m
              </span>
            </div>

            <p class="text-sm font-semibold text-slate-900">Q{idx + 1}. {q.prompt}</p>

            <div class="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
              <div class="p-3 rounded-lg bg-slate-50 border border-slate-200">
                <p class="font-bold text-slate-700 mb-1">Student's Submitted Answer</p>
                <pre class="whitespace-pre-wrap font-sans text-slate-800">{q.student_answer || '(No answer submitted)'}</pre>
              </div>
              <div class="p-3 rounded-lg bg-slate-50 border border-slate-200 space-y-1.5">
                <p class="font-bold text-slate-700">Answer Key</p>
                <p class="text-emerald-800 font-medium">{q.answer_key}</p>
                <p class="font-bold text-slate-700 pt-1">CBSE Marking Scheme</p>
                <ul class="list-disc list-inside text-slate-600 space-y-0.5">
                  {#each q.marking_scheme as step}
                    <li>{step}</li>
                  {/each}
                </ul>
              </div>
            </div>

            <!-- AI Evaluation Panel -->
            {#if q.ai_suggested_marks !== null && q.ai_suggested_marks !== undefined}
              <div class="p-4 rounded-xl bg-purple-50/70 border border-purple-200 space-y-3 text-xs">
                <div class="flex flex-wrap items-center justify-between gap-2">
                  <div class="flex items-center gap-2">
                    <Sparkles class="w-4 h-4 text-purple-600" />
                    <span class="font-bold text-purple-900">
                      AI Suggested Marks: {q.ai_suggested_marks} / {q.max_marks}
                    </span>
                    {#if q.ai_confidence !== null}
                      <span class="px-2 py-0.5 rounded-full text-[11px] font-semibold border {confidenceBadgeClass(q.ai_confidence_label)}">
                        {q.ai_confidence}% {q.ai_confidence_label}
                      </span>
                    {/if}
                  </div>
                  <button
                    type="button"
                    onclick={() => acceptSingleAiMark(q)}
                    class="inline-flex items-center gap-1 px-3 py-1 rounded-lg bg-purple-600 hover:bg-purple-700 text-white text-[11px] font-semibold cursor-pointer"
                  >
                    <Check class="w-3 h-3" /> Accept AI Mark ({q.ai_suggested_marks}m)
                  </button>
                </div>

                {#if Array.isArray(q.ai_step_breakdown) && q.ai_step_breakdown.length > 0}
                  <div class="space-y-1.5">
                    {#each q.ai_step_breakdown as st}
                      <div class="flex items-start justify-between gap-2 p-2 rounded-lg bg-white border border-slate-200">
                        <div class="flex items-start gap-2">
                          {#if st.earned}
                            <CheckCircle2 class="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
                          {:else}
                            <XCircle class="w-4 h-4 text-rose-500 shrink-0 mt-0.5" />
                          {/if}
                          <div>
                            <p class="font-semibold text-slate-800">{st.step_label}</p>
                            <p class="text-[11px] text-slate-500">{st.note}</p>
                          </div>
                        </div>
                        <span class="font-mono font-bold shrink-0 {st.earned ? 'text-emerald-700' : 'text-rose-600'}">
                          +{st.awarded_step_marks}m / {st.max_step_marks}m
                        </span>
                      </div>
                    {/each}
                  </div>
                {/if}

                {#if q.ai_feedback}
                  <p class="text-slate-700"><strong>AI Feedback:</strong> {q.ai_feedback}</p>
                {/if}
                {#if q.type !== 'MCQ' && q.improvement_suggestion}
                  <p class="text-indigo-900 bg-indigo-50/70 border border-indigo-200 rounded-lg p-2">
                    <strong>Written Answer Suggestion:</strong> {q.improvement_suggestion}
                  </p>
                {/if}
              </div>
            {/if}

            <!-- Teacher Confirmation Controls -->
            <div class="grid grid-cols-1 sm:grid-cols-12 gap-3 pt-2 border-t border-slate-100 items-end">
              <div class="sm:col-span-4">
                <label class="block text-[11px] font-semibold text-slate-600 mb-1" for="mark-{q.question_id}">
                  Final Mark (0.5 step)
                </label>
                <div class="flex items-center gap-1.5">
                  <button
                    type="button"
                    onclick={() => stepDraftMark(q, -0.5)}
                    aria-label="Decrease mark by 0.5"
                    class="px-2.5 py-2 rounded-lg border border-slate-300 bg-slate-50 hover:bg-slate-100 text-xs font-bold text-slate-700 cursor-pointer shrink-0"
                  >
                    -0.5
                  </button>
                  <input
                    id="mark-{q.question_id}"
                    type="number"
                    step="0.5"
                    min="0"
                    max={q.max_marks}
                    bind:value={draftMarks[q.question_id]}
                    class="w-full min-w-[60px] rounded-lg border border-slate-300 px-2.5 py-2 text-sm font-bold text-center text-slate-900 bg-white"
                  />
                  <button
                    type="button"
                    onclick={() => stepDraftMark(q, 0.5)}
                    aria-label="Increase mark by 0.5"
                    class="px-2.5 py-2 rounded-lg border border-slate-300 bg-slate-50 hover:bg-slate-100 text-xs font-bold text-slate-700 cursor-pointer shrink-0"
                  >
                    +0.5
                  </button>
                </div>
              </div>
              <div class="sm:col-span-8">
                <label class="block text-[11px] font-semibold text-slate-600 mb-1" for="fb-{q.question_id}">
                  Teacher Remarks
                </label>
                <input
                  id="fb-{q.question_id}"
                  type="text"
                  bind:value={draftFeedback[q.question_id]}
                  placeholder="Optional step remarks shown to student after release..."
                  class="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs bg-white"
                />
              </div>
            </div>
          </div>
        {/each}
      </div>
    {:else}
      <div class="bg-white rounded-xl border border-slate-200 p-8 text-center text-sm text-slate-500 space-y-2">
        <AlertCircle class="w-8 h-8 text-slate-400 mx-auto" />
        {#if selectedRosterStudent}
          <p class="font-semibold text-slate-700">
            No submitted written evaluation yet for {selectedRosterStudent.student_name} ({selectedRosterStudent.student_id}).
          </p>
          <p class="text-xs text-slate-500">
            {selectedRosterStudent.student_login_id} &bull; {selectedRosterStudent.batch}
          </p>
        {:else}
          <p>Select a student submission on the left to begin evaluation.</p>
        {/if}
      </div>
    {/if}
  </div>
</div>
</div>
