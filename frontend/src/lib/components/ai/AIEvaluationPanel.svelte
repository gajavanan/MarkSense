<script>
  import { onMount } from 'svelte';
  import {
    getTeacherStudents,
    getTeacherEvaluations,
    finalizeSubmittedEvaluationLocal,
    apiClient
  } from '$lib/api/client';
  import {
    usersStore,
    mergeStudentsIntoUsers,
    submittedEvaluationsStore
  } from '$lib/stores/centerData';
  import {
    evaluationStore,
    selectedStudentId,
    mergeEvaluationsIntoStore,
    normalizeEvaluation,
    roundHalf,
    runLocalAiEvaluation
  } from '$lib/stores/evaluationStore';
  import {
    Sparkles,
    CheckCircle2,
    Pencil,
    Send,
    AlertCircle,
    UserCheck,
    Loader2
  } from 'lucide-svelte';

  let { onSelectStudent = null } = $props();

  let editing = $state(false);
  let draftMarks = $state(0);
  let isEvaluating = $state(false);
  let isSaving = $state(false);
  let statusMessage = $state('');
  let statusTone = $state('success');

  onMount(async () => {
    try {
      const [stuData, evalData] = await Promise.allSettled([
        getTeacherStudents(),
        getTeacherEvaluations()
      ]);
      if (stuData.status === 'fulfilled' && Array.isArray(stuData.value)) {
        mergeStudentsIntoUsers(stuData.value);
      }
      if (evalData.status === 'fulfilled' && Array.isArray(evalData.value)) {
        mergeEvaluationsIntoStore(evalData.value);
      }
    } catch {
      // Offline fallback stores are already initialized
    }
  });

  // Deduplicated student options combining evaluation queue & unified roster
  let studentOptions = $derived.by(() => {
    const byId = new Map();
    for (const u of $usersStore) {
      if ((u.role || '').toUpperCase() !== 'STUDENT') continue;
      const sid = u.student_id || u.id;
      byId.set(sid, {
        student_id: sid,
        student_name: u.full_name || u.name || sid,
        login_id: u.login_id || u.loginId || sid,
        batch: u.batch || 'Batch A',
        hasEval: false,
        eval_status: 'NONE'
      });
    }
    for (const raw of $evaluationStore) {
      const ev = normalizeEvaluation(raw);
      if (!ev?.student_id) continue;
      const existing = byId.get(ev.student_id);
      byId.set(ev.student_id, {
        student_id: ev.student_id,
        student_name: ev.student_name || existing?.student_name || ev.student_id,
        login_id: ev.student_login_id || existing?.login_id || ev.student_id,
        batch: ev.batch || existing?.batch || 'Batch A',
        hasEval: true,
        eval_status: ev.eval_status
      });
    }
    return Array.from(byId.values()).sort((a, b) => {
      if (a.hasEval !== b.hasEval) return a.hasEval ? -1 : 1;
      const ba = a.batch === 'Batch A' ? 0 : 1;
      const bb = b.batch === 'Batch A' ? 0 : 1;
      if (ba !== bb) return ba - bb;
      return String(a.student_id).localeCompare(String(b.student_id));
    });
  });

  // Keep a valid student selected when store initializes
  let effectiveStudentId = $derived(
    $selectedStudentId ||
      studentOptions.find((o) => o.hasEval)?.student_id ||
      studentOptions[0]?.student_id ||
      ''
  );

  let selectedStudentMeta = $derived(
    studentOptions.find((o) => o.student_id === effectiveStudentId) || null
  );

  let activeEval = $derived.by(() => {
    const match = $evaluationStore.find(
      (s) => s.student_id === effectiveStudentId
    );
    return match ? normalizeEvaluation(match) : null;
  });

  let primaryQuestion = $derived.by(() => {
    if (!activeEval) return null;
    const qs = activeEval.questions || [];
    return qs.find((q) => q.type === 'SHORT' || q.type === 'LONG') || qs[0] || null;
  });

  let displayStatus = $derived(activeEval?.eval_status || 'PENDING');
  let isFinalized = $derived(displayStatus === 'FINALIZED');
  let currentTeacherAwarded = $derived(
    primaryQuestion?.awarded_marks ?? activeEval?.teacher_awarded ?? null
  );
  let currentSuggestedMarks = $derived(
    primaryQuestion?.ai_suggested_marks ?? activeEval?.ai_suggested_marks ?? null
  );
  let currentMaxMarks = $derived(
    Number(primaryQuestion?.max_marks || activeEval?.max_marks || activeEval?.total_possible || 0)
  );
  let currentBreakdown = $derived(
    Array.isArray(primaryQuestion?.ai_step_breakdown) && primaryQuestion.ai_step_breakdown.length > 0
      ? primaryQuestion.ai_step_breakdown
      : Array.isArray(activeEval?.ai_breakdown)
        ? activeEval.ai_breakdown
        : []
  );
  let currentMissingSteps = $derived(
    Array.isArray(activeEval?.missing_steps) && activeEval.missing_steps.length > 0
      ? activeEval.missing_steps
      : currentBreakdown.filter((b) => !b.earned).map((b) => b.step_label || b.criterion || '')
  );
  let currentMistakes = $derived(
    Array.isArray(activeEval?.mistakes) && activeEval.mistakes.length > 0
      ? activeEval.mistakes
      : currentBreakdown.filter((b) => !b.earned && b.note).map((b) => b.note)
  );

  function handleSelectStudent(e) {
    const nextId = e.currentTarget.value;
    selectedStudentId.set(nextId);
    editing = false;
    statusMessage = '';
    onSelectStudent?.(nextId);
  }

  function updatePrimaryQuestionInStore(updater) {
    if (!activeEval) return;
    evaluationStore.update((list) =>
      list.map((raw) => {
        if (raw.attempt_id !== activeEval.attempt_id) return raw;
        const ev = normalizeEvaluation(raw);
        const qs = [...(ev.questions || [])];
        const idx = Math.max(
          0,
          qs.findIndex((q) => q.type === 'SHORT' || q.type === 'LONG')
        );
        const updated = updater(ev, qs[idx], qs);
        return normalizeEvaluation(updated);
      })
    );
  }

  async function runAiEvalForActive() {
    if (!activeEval) return;
    isEvaluating = true;
    statusMessage = '';
    const attId = activeEval.attempt_id;
    try {
      const res = await apiClient.post(`/teacher/evaluations/${attId}/ai-evaluate`, {});
      if (res.data) {
        mergeEvaluationsIntoStore([res.data]);
      }
      statusTone = 'success';
      statusMessage = `AI evaluation refreshed for ${activeEval.student_name}.`;
    } catch {
      updatePrimaryQuestionInStore((ev, pq, qs) => {
        if (pq) {
          const ai = runLocalAiEvaluation(pq);
          qs[qs.indexOf(pq)] = { ...pq, ...ai };
          return {
            ...ev,
            status: ev.eval_status === 'FINALIZED' ? 'UPDATED_FINALIZED' : 'AI_EVALUATED',
            eval_status: ev.eval_status === 'FINALIZED' ? 'FINALIZED' : 'AI_EVALUATED',
            ai_suggested_marks: ai.ai_suggested_marks,
            ai_breakdown: ai.ai_step_breakdown,
            ai_feedback: ai.ai_feedback,
            questions: qs
          };
        }
        return ev;
      });
      statusTone = 'success';
      statusMessage = `AI evaluation generated locally for ${activeEval.student_name}.`;
    } finally {
      isEvaluating = false;
    }
  }

  function acceptSuggestion() {
    if (!activeEval || currentSuggestedMarks === null) return;
    const suggested = roundHalf(currentSuggestedMarks);
    updatePrimaryQuestionInStore((ev, pq, qs) => {
      if (pq) {
        qs[qs.indexOf(pq)] = { ...pq, awarded_marks: suggested };
      }
      return {
        ...ev,
        teacher_awarded: suggested,
        questions: qs
      };
    });
    statusTone = 'success';
    statusMessage = `Accepted AI suggestion (${suggested}/${currentMaxMarks}) as draft for ${activeEval.student_name}.`;
  }

  function startEditMarks() {
    if (!activeEval) return;
    editing = true;
    draftMarks = currentTeacherAwarded ?? currentSuggestedMarks ?? 0;
  }

  function saveEditedMarks() {
    if (!activeEval) return;
    const clamped = roundHalf(Math.max(0, Math.min(currentMaxMarks, Number(draftMarks) || 0)));
    updatePrimaryQuestionInStore((ev, pq, qs) => {
      if (pq) {
        qs[qs.indexOf(pq)] = { ...pq, awarded_marks: clamped };
      }
      return {
        ...ev,
        teacher_awarded: clamped,
        questions: qs
      };
    });
    editing = false;
    statusTone = 'success';
    statusMessage = `Draft mark set to ${clamped}/${currentMaxMarks}. Click "Submit Final Marks" to finalize.`;
  }

  async function submitFinalMarks() {
    if (!activeEval) return;
    const marksToFinalize = roundHalf(
      Math.max(0, Math.min(currentMaxMarks, Number(currentTeacherAwarded ?? currentSuggestedMarks ?? 0)))
    );
    isSaving = true;
    statusMessage = '';
    const attId = activeEval.attempt_id;
    const targetQid = primaryQuestion?.question_id;
    const updatesMap = targetQid
      ? {
          [targetQid]: {
            awarded_marks: marksToFinalize,
            teacher_feedback: primaryQuestion?.teacher_feedback || activeEval.ai_feedback || ''
          }
        }
      : {};

    let finalizedRecord = null;
    try {
      if (targetQid) {
        const res = await apiClient.patch(`/teacher/evaluations/${attId}/marks`, {
          updates: [
            {
              question_id: targetQid,
              awarded_marks: marksToFinalize,
              teacher_feedback: primaryQuestion?.teacher_feedback || activeEval.ai_feedback || ''
            }
          ]
        });
        if (res.data?.submission) {
          finalizedRecord = res.data.submission;
          mergeEvaluationsIntoStore([res.data.submission]);
        }
      }
    } catch {
      // Persist locally if backend unavailable
      updatePrimaryQuestionInStore((ev, pq, qs) => {
        if (pq) {
          qs[qs.indexOf(pq)] = { ...pq, awarded_marks: marksToFinalize };
        }
        const totalAwarded = roundHalf(qs.reduce((acc, q) => acc + (Number(q.awarded_marks) || 0), 0));
        finalizedRecord = {
          ...ev,
          status: 'UPDATED_FINALIZED',
          eval_status: 'FINALIZED',
          teacher_awarded: marksToFinalize,
          total_awarded: totalAwarded,
          questions: qs
        };
        return finalizedRecord;
      });
    } finally {
      isSaving = false;
      const toSync = finalizedRecord || activeEval;
      finalizeSubmittedEvaluationLocal(toSync, updatesMap);
      submittedEvaluationsStore.update((list) =>
        list.map((s) =>
          s.attempt_id === attId || (s.student_id === activeEval.student_id && s.paper_id === activeEval.paper_id)
            ? { ...s, status: 'FINALIZED', eval_status: 'FINALIZED' }
            : s
        )
      );
      statusTone = 'success';
      statusMessage = `Final marks (${marksToFinalize}/${currentMaxMarks}) saved for ${activeEval.student_name}.`;
    }
  }
</script>

<div class="bg-white rounded-xl border border-slate-200 shadow-sm p-6 mt-6">
  <div class="flex flex-wrap items-center justify-between gap-3 mb-5">
    <div>
      <h3 class="text-base font-bold text-slate-900 flex items-center gap-2">
        <Sparkles class="w-5 h-5 text-purple-600" />
        AI-Assisted Written Answer Evaluation
      </h3>
      <p class="text-xs text-slate-500">
        AI suggestions never finalize marks automatically. Select a student, review their answer, and click Submit Final Marks.
      </p>
    </div>

    <div class="flex items-center gap-2">
      <label for="ai-eval-student-select" class="text-xs font-semibold text-slate-600 flex items-center gap-1">
        <UserCheck class="w-3.5 h-3.5 text-purple-600" /> Student:
      </label>
      <select
        id="ai-eval-student-select"
        value={effectiveStudentId}
        onchange={handleSelectStudent}
        class="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium bg-white min-w-[230px]"
      >
        {#each studentOptions as opt (opt.student_id)}
          <option value={opt.student_id}>
            {opt.student_name} ({opt.student_id} &bull; {opt.batch}){opt.hasEval ? ` — ${opt.eval_status}` : ' — No submission'}
          </option>
        {/each}
      </select>
    </div>
  </div>

  {#if statusMessage}
    <div class="mb-4 text-xs font-medium px-3 py-2 rounded-lg border {statusTone === 'error'
      ? 'bg-rose-50 border-rose-200 text-rose-800'
      : 'bg-emerald-50 border-emerald-200 text-emerald-800'}">
      {statusMessage}
    </div>
  {/if}

  {#if activeEval}
    <div class="border border-slate-200 rounded-xl p-5 bg-slate-50/60">
      <div class="flex flex-wrap items-center justify-between gap-2 mb-3">
        <div class="flex flex-wrap items-center gap-2">
          <span class="text-sm font-bold text-slate-900">{activeEval.student_name}</span>
          <span class="text-xs font-mono px-2 py-0.5 rounded bg-slate-200 text-slate-700">{activeEval.student_id}</span>
          <span class="text-xs font-mono px-2 py-0.5 rounded bg-white border border-slate-200 text-slate-600">{activeEval.student_login_id}</span>
          <span class="text-xs px-2 py-0.5 rounded bg-indigo-50 text-indigo-700 font-medium">{activeEval.batch}</span>
          <span class="text-xs px-2 py-0.5 rounded bg-purple-50 text-purple-700 font-medium">{activeEval.subject} • {activeEval.topic}</span>
        </div>

        {#if isFinalized}
          <span class="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
            <CheckCircle2 class="w-3.5 h-3.5" /> Finalized: {currentTeacherAwarded ?? activeEval.total_awarded}/{currentMaxMarks}
          </span>
        {:else if displayStatus === 'AI_EVALUATED'}
          <span class="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-purple-50 text-purple-700 border border-purple-200">
            AI Evaluated &bull; Pending Approval
          </span>
        {:else}
          <span class="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-50 text-amber-700 border border-amber-200">
            Pending Teacher Approval
          </span>
        {/if}
      </div>

      <p class="text-sm font-semibold text-slate-800 mb-3">
        Question ({currentMaxMarks} marks): {primaryQuestion?.prompt || activeEval.question_prompt || activeEval.paper_title}
      </p>

      <div class="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-4">
        <div class="bg-white p-3.5 rounded-lg border border-slate-200">
          <p class="text-xs font-bold text-slate-600 mb-1">Student Typed Answer</p>
          <pre class="text-xs text-slate-800 whitespace-pre-wrap font-sans">{primaryQuestion?.student_answer || activeEval.typed_answer || '(No typed answer submitted)'}</pre>
        </div>
        <div class="bg-white p-3.5 rounded-lg border border-slate-200 space-y-2">
          <div>
            <p class="text-xs font-bold text-slate-600">Expected Answer</p>
            <p class="text-xs text-slate-800">{primaryQuestion?.answer_key || activeEval.expected_answer || '—'}</p>
          </div>
          <div>
            <p class="text-xs font-bold text-slate-600">Teacher Marking Scheme</p>
            {#if Array.isArray(primaryQuestion?.marking_scheme || activeEval.marking_scheme) && (primaryQuestion?.marking_scheme || activeEval.marking_scheme).length > 0}
              <ul class="text-xs text-slate-700 list-disc list-inside space-y-0.5">
                {#each (primaryQuestion?.marking_scheme || activeEval.marking_scheme) as step}
                  <li>{step}</li>
                {/each}
              </ul>
            {:else}
              <p class="text-xs text-slate-500">Standard CBSE step-by-step rubric.</p>
            {/if}
          </div>
        </div>
      </div>

      <!-- AI Evaluation Breakdown -->
      <div class="bg-purple-50/70 border border-purple-200 rounded-lg p-4 mb-4">
        <div class="flex flex-wrap items-center justify-between gap-2 mb-2">
          <p class="text-xs font-bold text-purple-900 flex items-center gap-1.5">
            <Sparkles class="w-4 h-4 text-purple-600" />
            AI Evaluation Breakdown — Suggested Score: {currentSuggestedMarks !== null ? `${currentSuggestedMarks}/${currentMaxMarks}` : 'Not run yet'}
          </p>
          <span class="text-xs font-semibold text-slate-700">
            Teacher Awarded: <strong>{currentTeacherAwarded !== null ? `${currentTeacherAwarded}/${currentMaxMarks}` : 'Not set'}</strong>
          </span>
        </div>

        {#if currentBreakdown.length > 0}
          <ul class="text-xs text-slate-700 space-y-1 mb-2">
            {#each currentBreakdown as b}
              <li>
                • {b.step_label || b.criterion}:
                <strong>{b.awarded_step_marks ?? b.awarded}/{b.max_step_marks ?? b.max} mark</strong>
                {#if b.note}<span class="text-slate-500"> — {b.note}</span>{/if}
              </li>
            {/each}
          </ul>
        {:else}
          <p class="text-xs text-slate-600 mb-2">No AI breakdown generated yet. Click "Run AI Evaluation" below.</p>
        {/if}

        {#if primaryQuestion?.ai_feedback || activeEval.ai_feedback}
          <p class="text-xs text-slate-700 mb-2"><strong>AI Feedback:</strong> {primaryQuestion?.ai_feedback || activeEval.ai_feedback}</p>
        {/if}

        {#if currentMissingSteps.length > 0 || currentMistakes.length > 0}
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
            {#if currentMissingSteps.length > 0}
              <div class="text-amber-800 flex items-start gap-1">
                <AlertCircle class="w-3.5 h-3.5 shrink-0 mt-0.5" />
                <span><strong>Missing Steps:</strong> {currentMissingSteps.join(', ')}</span>
              </div>
            {/if}
            {#if currentMistakes.length > 0}
              <div class="text-red-700 flex items-start gap-1">
                <AlertCircle class="w-3.5 h-3.5 shrink-0 mt-0.5" />
                <span><strong>Mistakes:</strong> {currentMistakes.join(', ')}</span>
              </div>
            {/if}
          </div>
        {/if}
      </div>

      <!-- Actions -->
      <div class="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onclick={runAiEvalForActive}
          disabled={isEvaluating}
          class="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg border border-purple-300 bg-purple-50 hover:bg-purple-100 disabled:opacity-50 text-purple-800 text-xs font-semibold cursor-pointer"
        >
          {#if isEvaluating}
            <Loader2 class="w-3.5 h-3.5 animate-spin" /> Evaluating...
          {:else}
            <Sparkles class="w-3.5 h-3.5" /> Run AI Evaluation
          {/if}
        </button>

        <button
          type="button"
          onclick={acceptSuggestion}
          disabled={isFinalized || currentSuggestedMarks === null}
          class="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-purple-600 hover:bg-purple-700 disabled:opacity-50 text-white text-xs font-semibold cursor-pointer"
        >
          <CheckCircle2 class="w-3.5 h-3.5" />
          Accept AI Suggestion ({currentSuggestedMarks !== null ? `${currentSuggestedMarks}/${currentMaxMarks}` : '—'})
        </button>

        {#if editing}
          <div class="inline-flex items-center gap-1.5">
            <input
              type="number"
              step="0.5"
              min="0"
              max={currentMaxMarks}
              bind:value={draftMarks}
              class="w-20 rounded-lg border border-purple-400 px-2 py-1 text-xs bg-white"
            />
            <button
              type="button"
              onclick={saveEditedMarks}
              class="px-3 py-1.5 rounded-lg bg-slate-800 text-white text-xs font-semibold cursor-pointer"
            >
              Save
            </button>
          </div>
        {:else}
          <button
            type="button"
            onclick={startEditMarks}
            disabled={isFinalized}
            class="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 disabled:opacity-50 text-slate-700 text-xs font-semibold cursor-pointer"
          >
            <Pencil class="w-3.5 h-3.5" /> Edit Marks
          </button>
        {/if}

        <button
          type="button"
          onclick={submitFinalMarks}
          disabled={isFinalized || isSaving}
          class="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-white text-xs font-semibold cursor-pointer"
        >
          <Send class="w-3.5 h-3.5" /> {isFinalized ? 'Marks Finalized' : isSaving ? 'Saving...' : 'Submit Final Marks'}
        </button>
      </div>
    </div>
  {:else}
    <div class="border border-dashed border-slate-300 rounded-xl p-8 text-center text-xs text-slate-500">
      {#if selectedStudentMeta}
        No written evaluation record found yet for <strong>{selectedStudentMeta.student_name}</strong> ({selectedStudentMeta.student_id} &bull; {selectedStudentMeta.batch}).
      {:else}
        Select a student from the dropdown to inspect their evaluation.
      {/if}
    </div>
  {/if}
</div>
