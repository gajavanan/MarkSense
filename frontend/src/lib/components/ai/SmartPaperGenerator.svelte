<script>
  import { MOCK_SYLLABUS_DATA, AI_QUESTION_TEMPLATES } from '$lib/data/aiMockData';
  import { activePapersStore, publishedPapersStore } from '$lib/stores/centerData';
  import { generateSmartPaperAi, publishSmartPaperAi, formatApiError } from '$lib/api/client';
  import { downloadQuestionPaperPdf, downloadAnswerKeyPdf } from '$lib/utils/pdfExport';
  import {
    Sparkles,
    CheckCircle2,
    AlertTriangle,
    Download,
    RefreshCw,
    Pencil,
    Send,
    FileKey2
  } from 'lucide-svelte';

  let {
    syncedSubject = 'Mathematics',
    syncedMarks = 20,
    syncedMcq = null,
    syncedShort = null,
    syncedLong = null,
    syncedDuration = null,
    syncedBatch = 'Batch A'
  } = $props();

  function computeDistribution(total, lMarks = 4) {
    const t = Math.max(4, Math.round(Number(total) || 20));
    const lm = Math.max(1, Math.min(20, Math.round(Number(lMarks) || 4)));
    const long = Math.floor((t * 0.4) / lm);
    const remAfterLong = t - long * lm;
    let short = Math.floor((t * 0.4) / 2);
    if (short * 2 > remAfterLong) short = Math.floor(remAfterLong / 2);
    const mcq = remAfterLong - short * 2;
    return { mcq, short, long };
  }

  let subject = $state('Mathematics');
  let selectedChapters = $state(['4. Quadratic Equations', '5. Arithmetic Progressions', '6. Triangles']);
  let targetMarks = $state(20);
  let durationMinutes = $state(30);
  let batch = $state('Batch A');

  // Question distribution
  let longMarks = $state(4);
  let mcqCount = $state(4);
  let shortCount = $state(4);
  let longCount = $state(2);

  // Sync from Blueprint & Paper Check whenever parent props change
  $effect(() => {
    const nextSubject = syncedSubject || 'Mathematics';
    const nextMarks = Math.max(4, Math.round(Number(syncedMarks) || 20));
    const dist = computeDistribution(nextMarks, longMarks);
    const useMcq = syncedMcq !== null && syncedMcq !== undefined ? Number(syncedMcq) : dist.mcq;
    const useShort = syncedShort !== null && syncedShort !== undefined ? Number(syncedShort) : dist.short;
    const useLong = syncedLong !== null && syncedLong !== undefined ? Number(syncedLong) : dist.long;
    const validPropDist = useMcq * 1 + useShort * 2 + useLong * Number(longMarks) === nextMarks;

    if (subject !== nextSubject) {
      subject = nextSubject;
      selectedChapters = (MOCK_SYLLABUS_DATA[nextSubject] || []).slice(0, 3).map((c) => c.name);
    }
    targetMarks = nextMarks;
    mcqCount = validPropDist ? useMcq : dist.mcq;
    shortCount = validPropDist ? useShort : dist.short;
    longCount = validPropDist ? useLong : dist.long;
    durationMinutes =
      syncedDuration !== null && syncedDuration !== undefined && Number(syncedDuration) > 0
        ? Number(syncedDuration)
        : Math.max(15, Math.round(nextMarks * 1.5));
    batch = syncedBatch === 'Batch B' ? 'Batch B' : 'Batch A';
  });

  function onTargetMarksChange() {
    const t = Math.max(4, Math.round(Number(targetMarks) || 20));
    const { mcq, short, long } = computeDistribution(t, longMarks);
    mcqCount = mcq;
    shortCount = short;
    longCount = long;
    durationMinutes = Math.max(15, Math.round(t * 1.5));
  }

  function setLongMarksPreset(val) {
    const lm = Math.max(1, Math.min(20, Math.round(Number(val) || 4)));
    longMarks = lm;
    const nextTotal = Number(mcqCount) * 1 + Number(shortCount) * 2 + Number(longCount) * lm;
    if (nextTotal > 0) {
      durationMinutes = Math.max(15, Math.round(nextTotal * 1.5));
    }
  }

  // Difficulty distribution (%)
  let easyPct = $state(30);
  let mediumPct = $state(50);
  let hardPct = $state(20);

  let generatedPaper = $state(null);
  let isEditingPaper = $state(false);
  let isGeneratingPaper = $state(false);
  let isPublishing = $state(false);
  let statusMessage = $state('');
  let statusType = $state('success'); // 'success' | 'error'

  let chaptersList = $derived(MOCK_SYLLABUS_DATA[subject] || MOCK_SYLLABUS_DATA.Mathematics);

  function onSubjectChange() {
    selectedChapters = (MOCK_SYLLABUS_DATA[subject] || []).slice(0, 3).map((c) => c.name);
  }

  function toggleChapter(name) {
    if (selectedChapters.includes(name)) {
      selectedChapters = selectedChapters.filter((c) => c !== name);
    } else {
      selectedChapters = [...selectedChapters, name];
    }
  }

  let computedTotalMarks = $derived(
    Number(mcqCount) * 1 + Number(shortCount) * 2 + Number(longCount) * Number(longMarks)
  );
  let blueprintValid = $derived(
    computedTotalMarks === Number(targetMarks) && selectedChapters.length > 0
  );

  async function generatePaper() {
    statusMessage = '';
    isGeneratingPaper = true;

    try {
      const res = await generateSmartPaperAi({
        subject,
        total_marks: Number(targetMarks),
        req_1m: Number(mcqCount),
        req_2m: Number(shortCount),
        req_4m: Number(longCount),
        long_marks: Math.max(1, Math.min(20, Math.round(Number(longMarks) || 4))),
        mcq_count: Number(mcqCount),
        short_count: Number(shortCount),
        long_count: Number(longCount),
        core_weight_percent: 40,
        focus_chapters: selectedChapters
      });

      if (res && Array.isArray(res.questions) && res.questions.length > 0) {
        generatedPaper = {
          id: `PAPER_${Date.now().toString().slice(-4)}`,
          title: res.title || `CBSE Class 10 ${subject} — Smart Assessment`,
          subject,
          durationMinutes: Number(durationMinutes),
          totalMarks: res.total_marks || computedTotalMarks,
          targetMarks: Number(targetMarks),
          batch,
          questions: res.questions
        };
        statusMessage = res.provider === 'gemini'
          ? 'Generated blueprint-aligned paper via Google Gemini.'
          : 'Generated blueprint-aligned paper via backend.';
        isGeneratingPaper = false;
        return;
      }
    } catch (err) {
      const info = formatApiError(err);
      if (!info.isNetworkError) {
        statusMessage = `Error (${info.status || 'API'}): ${info.message}`;
        isGeneratingPaper = false;
        return;
      }
      // Genuine network offline fallback below
    }

    const pool = AI_QUESTION_TEMPLATES[subject] || AI_QUESTION_TEMPLATES.Mathematics;
    const questions = [];

    for (let i = 0; i < Number(mcqCount); i++) {
      const tpl = pool[i % pool.length];
      const fallbackOpts =
        Array.isArray(tpl.options) && tpl.options.length >= 4
          ? tpl.options.slice(0, 4)
          : [
              `(A) ${tpl.answer || 'Correct value'}`,
              '(B) Half of the correct value',
              '(C) Twice the correct value',
              '(D) None of the above'
            ];
      questions.push({
        id: `SP-MCQ-${i + 1}`,
        type: 'MCQ',
        section: 'Section A (MCQ)',
        marks: 1,
        chapter: selectedChapters[i % Math.max(1, selectedChapters.length)] || tpl.chapter,
        difficulty: i % 2 === 0 ? 'Easy' : 'Medium',
        prompt: `[MCQ] ${tpl.prompt}`,
        options: fallbackOpts,
        answerKey: fallbackOpts[0],
        explanation: tpl.explanation,
        markingScheme: tpl.markingScheme
      });
    }
    for (let i = 0; i < Number(shortCount); i++) {
      const tpl = pool[(i + 1) % pool.length];
      questions.push({
        id: `SP-SA-${i + 1}`,
        type: 'SHORT',
        section: 'Section B (Short Answer)',
        marks: 2,
        chapter: selectedChapters[i % Math.max(1, selectedChapters.length)] || tpl.chapter,
        difficulty: 'Medium',
        prompt: tpl.prompt,
        answerKey: tpl.answer,
        explanation: tpl.explanation,
        markingScheme: tpl.markingScheme
      });
    }
    for (let i = 0; i < Number(longCount); i++) {
      const tpl = pool[(i + 2) % pool.length];
      questions.push({
        id: `SP-LA-${i + 1}`,
        type: 'LONG',
        section: 'Section C (Long Answer)',
        marks: Math.max(1, Math.min(20, Math.round(Number(longMarks) || 4))),
        chapter: selectedChapters[i % Math.max(1, selectedChapters.length)] || tpl.chapter,
        difficulty: 'Hard',
        prompt: tpl.prompt,
        answerKey: tpl.answer,
        explanation: tpl.explanation,
        markingScheme: tpl.markingScheme
      });
    }

    generatedPaper = {
      id: `PAPER_${Date.now().toString().slice(-4)}`,
      title: `CBSE Class 10 ${subject} — Smart Assessment`,
      subject,
      durationMinutes: Number(durationMinutes),
      totalMarks: computedTotalMarks,
      targetMarks: Number(targetMarks),
      batch,
      questions
    };
    isGeneratingPaper = false;
  }

  function assignToBatch(targetBatch) {
    if (!generatedPaper) return;
    batch = targetBatch;
    generatedPaper = { ...generatedPaper, batch: targetBatch };
    statusMessage = `Paper assigned to ${targetBatch}.`;
  }

  async function publishPaper() {
    if (!generatedPaper || !blueprintValid || isPublishing) return;
    isPublishing = true;
    statusMessage = '';
    statusType = 'success';
    try {
      const res = await publishSmartPaperAi({
        title: generatedPaper.title,
        subject: generatedPaper.subject,
        batch,
        duration_minutes: Number(generatedPaper.durationMinutes || durationMinutes) || 30,
        total_marks: Number(generatedPaper.totalMarks || computedTotalMarks),
        status: 'PUBLISHED',
        questions: (generatedPaper.questions || []).map((q) => ({
          id: q.id,
          subject: q.subject || generatedPaper.subject,
          chapter: q.chapter || selectedChapters[0] || 'General',
          topic: q.topic || q.chapter || 'General',
          type: q.type || 'SHORT',
          marks: Number(q.marks) || 1,
          difficulty: q.difficulty || 'Medium',
          prompt: q.prompt || '',
          options: Array.isArray(q.options) ? q.options : null,
          answer_key: q.answerKey || q.answer_key || 'Refer to marking scheme.',
          marking_scheme: Array.isArray(q.markingScheme || q.marking_scheme)
            ? q.markingScheme || q.marking_scheme
            : []
        }))
      });

      if (!res?.paper_id) {
        statusType = 'error';
        statusMessage = 'Backend did not return a persisted paper ID. Paper was not published.';
        return;
      }

      const persistedQuestions = Array.isArray(res.questions) && res.questions.length > 0
        ? res.questions
        : generatedPaper.questions;
      const targetBatches = Array.isArray(res.batches) && res.batches.length > 0 ? res.batches : [batch];
      const paperIds = Array.isArray(res.paper_ids) && res.paper_ids.length > 0 ? res.paper_ids : [res.paper_id];

      const entries = targetBatches.map((b, idx) => ({
        id: paperIds[idx] || res.paper_id,
        title: res.title || generatedPaper.title,
        subject: res.subject || generatedPaper.subject,
        batch: b,
        status: res.status || 'PUBLISHED',
        totalMarks: Number(res.total_marks || generatedPaper.totalMarks),
        durationMinutes: Number(res.duration_minutes || generatedPaper.durationMinutes),
        durationSeconds: Number(res.duration_seconds || (Number(generatedPaper.durationMinutes) * 60)),
        questions: persistedQuestions.map((q, qIdx) => ({ ...q, number: qIdx + 1 }))
      }));

      activePapersStore.update((papers) => {
        const next = { ...(papers || {}) };
        entries.forEach((entry) => {
          next[entry.batch] = entry;
        });
        return next;
      });
      publishedPapersStore.update((list) => {
        const newIds = new Set(entries.map((e) => e.id));
        return [...entries, ...(Array.isArray(list) ? list : []).filter((p) => p && !newIds.has(p.id))];
      });

      generatedPaper = { ...generatedPaper, id: res.paper_id, batch: res.batch || batch, questions: persistedQuestions };
      statusType = 'success';
      statusMessage = `Published "${entries[0].title}" (${res.paper_id}) to ${entries.map((e) => e.batch).join(' & ')}! Students can now see it in Active & Pending Assessments.`;
    } catch (err) {
      const info = formatApiError(err);
      statusType = 'error';
      statusMessage = `Failed to publish paper: ${info.message}`;
    } finally {
      isPublishing = false;
    }
  }

  function downloadPdf() {
    if (!generatedPaper) return;
    downloadQuestionPaperPdf(generatedPaper);
    statusMessage = `Downloaded "${generatedPaper.title}.pdf" successfully.`;
  }

  function downloadAnswerKey() {
    if (!generatedPaper) return;
    const filename = downloadAnswerKeyPdf(generatedPaper);
    statusMessage = `Downloaded "${filename}" successfully.`;
  }
</script>

<div class="space-y-6">
  <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-6">
    <div class="mb-5">
      <h2 class="text-lg font-bold text-slate-900 flex items-center gap-2">
        <Sparkles class="w-5 h-5 text-purple-600" />
        AI Smart Paper Generator
      </h2>
      <p class="text-sm text-slate-500">
        Configure CBSE Class 10 blueprint parameters and generate a balanced question paper.
      </p>
    </div>

    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-5">
      <div>
        <label class="block text-xs font-semibold text-slate-600 mb-1" for="sp-subject">Subject</label>
        <select id="sp-subject" bind:value={subject} onchange={onSubjectChange} class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white">
          <option value="Mathematics">Mathematics</option>
          <option value="Science">Science</option>
        </select>
      </div>
      <div>
        <label class="block text-xs font-semibold text-slate-600 mb-1" for="sp-marks">Total Marks</label>
        <input id="sp-marks" type="number" min="4" max="100" bind:value={targetMarks} oninput={onTargetMarksChange} class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
      </div>
      <div>
        <label class="block text-xs font-semibold text-slate-600 mb-1" for="sp-dur">Duration (minutes)</label>
        <input id="sp-dur" type="number" min="15" max="180" bind:value={durationMinutes} class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
      </div>
      <div>
        <label class="block text-xs font-semibold text-slate-600 mb-1" for="sp-batch">Batch</label>
        <select id="sp-batch" bind:value={batch} class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white">
          <option value="Batch A">Batch A</option>
          <option value="Batch B">Batch B</option>
        </select>
      </div>
    </div>

    <!-- Chapters -->
    <div class="mb-5">
      <p class="text-xs font-semibold text-slate-600 mb-2">Select Chapters</p>
      <div class="flex flex-wrap gap-2">
        {#each chaptersList as ch}
          <button
            type="button"
            onclick={() => toggleChapter(ch.name)}
            class="px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors cursor-pointer {selectedChapters.includes(ch.name)
              ? 'bg-purple-600 text-white border-purple-600'
              : 'bg-slate-50 text-slate-700 border-slate-200 hover:border-purple-300'}"
          >
            {ch.name}
          </button>
        {/each}
      </div>
    </div>

    <!-- Question & Difficulty Distribution -->
    <div class="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-5">
      <div class="p-4 rounded-xl bg-slate-50 border border-slate-200">
        <p class="text-xs font-bold text-slate-700 mb-3">Question Distribution (Computed: {computedTotalMarks} marks)</p>
        <div class="grid grid-cols-3 gap-3">
          <div>
            <label class="block text-[11px] text-slate-500 mb-1" for="sp-mcq">MCQ (1m)</label>
            <input id="sp-mcq" type="number" min="0" max="20" bind:value={mcqCount} class="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm bg-white" />
          </div>
          <div>
            <label class="block text-[11px] text-slate-500 mb-1" for="sp-sa">Short (2m)</label>
            <input id="sp-sa" type="number" min="0" max="15" bind:value={shortCount} class="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm bg-white" />
          </div>
          <div>
            <label class="block text-[11px] text-slate-500 mb-1" for="sp-la">Long ({longMarks}m)</label>
            <input id="sp-la" type="number" min="0" max="10" bind:value={longCount} class="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm bg-white" />
          </div>
        </div>
        <div class="flex flex-wrap items-center gap-1.5 mt-3 text-[11px]">
          <label class="font-semibold text-slate-600" for="sp-lm">Long Q Weight:</label>
          <input
            id="sp-lm"
            type="number"
            min="1"
            max="20"
            step="1"
            value={longMarks}
            onchange={(e) => setLongMarksPreset(e.currentTarget.value)}
            class="w-12 rounded border border-slate-300 px-1.5 py-0.5 text-xs font-bold text-center bg-white"
          />
          {#each [4, 5, 10] as preset}
            <button
              type="button"
              onclick={() => setLongMarksPreset(preset)}
              class="px-2 py-0.5 rounded font-semibold border cursor-pointer {Number(longMarks) === preset
                ? 'bg-purple-600 text-white border-purple-600'
                : 'bg-white text-slate-600 border-slate-200 hover:bg-purple-50'}"
            >
              {preset}m
            </button>
          {/each}
        </div>
      </div>

      <div class="p-4 rounded-xl bg-slate-50 border border-slate-200">
        <p class="text-xs font-bold text-slate-700 mb-3">Difficulty Distribution (%)</p>
        <div class="grid grid-cols-3 gap-3">
          <div>
            <label class="block text-[11px] text-slate-500 mb-1" for="sp-easy">Easy %</label>
            <input id="sp-easy" type="number" min="0" max="100" bind:value={easyPct} class="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm bg-white" />
          </div>
          <div>
            <label class="block text-[11px] text-slate-500 mb-1" for="sp-med">Medium %</label>
            <input id="sp-med" type="number" min="0" max="100" bind:value={mediumPct} class="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm bg-white" />
          </div>
          <div>
            <label class="block text-[11px] text-slate-500 mb-1" for="sp-hard">Hard %</label>
            <input id="sp-hard" type="number" min="0" max="100" bind:value={hardPct} class="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm bg-white" />
          </div>
        </div>
      </div>
    </div>

    <div class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex items-center gap-2 text-xs font-semibold">
        {#if blueprintValid}
          <span class="inline-flex items-center gap-1.5 text-emerald-700 bg-emerald-50 px-3 py-1.5 rounded-full border border-emerald-200">
            <CheckCircle2 class="w-4 h-4" />
            Blueprint Valid ({computedTotalMarks}/{targetMarks} marks)
          </span>
        {:else}
          <span class="inline-flex items-center gap-1.5 text-amber-700 bg-amber-50 px-3 py-1.5 rounded-full border border-amber-200">
            <AlertTriangle class="w-4 h-4" />
            Blueprint Mismatch: {computedTotalMarks} marks ≠ {targetMarks} target marks (or no chapters selected)
          </span>
        {/if}
      </div>

      <button
        type="button"
        onclick={generatePaper}
        disabled={isGeneratingPaper}
        class="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-purple-600 hover:bg-purple-700 disabled:opacity-60 text-white text-sm font-semibold shadow-sm cursor-pointer"
      >
        <Sparkles class="w-4 h-4" />
        {isGeneratingPaper ? 'Generating...' : 'Generate Question Paper'}
      </button>
    </div>
  </div>

  {#if generatedPaper}
    <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-6">
      <div class="flex flex-wrap items-center justify-between gap-3 mb-4 pb-4 border-b border-slate-200">
        <div>
          {#if isEditingPaper}
            <input type="text" bind:value={generatedPaper.title} class="rounded-lg border border-purple-400 px-3 py-1 text-base font-bold" />
          {:else}
            <h3 class="text-base font-bold text-slate-900">{generatedPaper.title}</h3>
          {/if}
          <p class="text-xs text-slate-500 mt-1">
            Total Marks: <strong>{generatedPaper.totalMarks}</strong> •
            Questions: <strong>{generatedPaper.questions.length}</strong> •
            Duration: <strong>{generatedPaper.durationMinutes} mins</strong> •
            Batch: <strong>{generatedPaper.batch}</strong>
          </p>
        </div>

        <div class="flex flex-wrap gap-2">
          <button type="button" onclick={() => (isEditingPaper = !isEditingPaper)} class="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-semibold hover:bg-slate-50 cursor-pointer">
            <Pencil class="w-3.5 h-3.5" /> {isEditingPaper ? 'Done Editing' : 'Edit Paper'}
          </button>
          <button type="button" onclick={generatePaper} class="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-semibold hover:bg-slate-50 cursor-pointer">
            <RefreshCw class="w-3.5 h-3.5" /> Regenerate Paper
          </button>
          <button type="button" onclick={downloadPdf} class="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-semibold hover:bg-slate-50 cursor-pointer">
            <Download class="w-3.5 h-3.5" /> Download PDF
          </button>
          <button type="button" onclick={downloadAnswerKey} class="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-purple-300 bg-purple-50 text-purple-700 text-xs font-semibold hover:bg-purple-100 cursor-pointer">
            <FileKey2 class="w-3.5 h-3.5" /> Download Answer Key PDF
          </button>
          <button type="button" onclick={() => assignToBatch('Batch A')} class="px-3 py-1.5 rounded-lg border border-purple-200 text-purple-700 text-xs font-semibold hover:bg-purple-50 cursor-pointer">
            Assign to Batch A
          </button>
          <button type="button" onclick={() => assignToBatch('Batch B')} class="px-3 py-1.5 rounded-lg border border-purple-200 text-purple-700 text-xs font-semibold hover:bg-purple-50 cursor-pointer">
            Assign to Batch B
          </button>
          <button
            type="button"
            onclick={publishPaper}
            disabled={!blueprintValid || isPublishing}
            class="inline-flex items-center gap-1 px-4 py-1.5 rounded-lg bg-purple-600 hover:bg-purple-700 disabled:opacity-50 text-white text-xs font-semibold cursor-pointer"
          >
            <Send class="w-3.5 h-3.5" /> {isPublishing ? 'Publishing...' : 'Publish Paper'}
          </button>
        </div>
      </div>

      {#if statusMessage}
        <div class="mb-4 p-3 rounded-lg border text-xs font-medium {statusType === 'error'
          ? 'bg-rose-50 border-rose-200 text-rose-800'
          : 'bg-emerald-50 border-emerald-200 text-emerald-800'}">
          {statusMessage}
        </div>
      {/if}

      <div class="space-y-3">
        {#each generatedPaper.questions as q, idx}
          <div class="p-3.5 rounded-lg border border-slate-200 bg-slate-50 flex items-start justify-between gap-3">
            <div>
              <p class="text-xs font-semibold text-purple-700">{q.section} • {q.chapter} • {q.difficulty}</p>
              <p class="text-sm text-slate-800 mt-1"><strong>Q{idx + 1}.</strong> {q.prompt}</p>
            </div>
            <span class="px-2.5 py-0.5 rounded-full text-xs font-bold bg-slate-800 text-white shrink-0">{q.marks}m</span>
          </div>
        {/each}
      </div>
    </div>
  {/if}
</div>
