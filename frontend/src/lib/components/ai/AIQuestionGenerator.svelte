<script>
  import { aiGeneratedQuestionsStore, syllabusStore } from '$lib/stores/aiStores';
  import { questionsStore } from '$lib/stores/centerData';
  import { AI_QUESTION_TEMPLATES, MOCK_SYLLABUS_DATA } from '$lib/data/aiMockData';
  import { generateQuestionsAi, formatApiError } from '$lib/api/client';
  import {
    Sparkles,
    CheckCircle2,
    XCircle,
    RefreshCw,
    Pencil,
    Check,
    Loader2,
    ListChecks
  } from 'lucide-svelte';

  let subject = $state($syllabusStore.subject || 'Mathematics');
  let chaptersForSubject = $derived(
    $syllabusStore.subject === subject && $syllabusStore.chapters?.length
      ? $syllabusStore.chapters
      : MOCK_SYLLABUS_DATA[subject] || MOCK_SYLLABUS_DATA.Mathematics
  );
  let selectedChapter = $state('');
  let selectedTopic = $state('');

  $effect(() => {
    if (!chaptersForSubject.some((c) => c.name === selectedChapter)) {
      selectedChapter = chaptersForSubject[0]?.name || '';
    }
  });

  let topicsForChapter = $derived(
    chaptersForSubject.find((c) => c.name === selectedChapter)?.topics || []
  );

  $effect(() => {
    if (!topicsForChapter.includes(selectedTopic)) {
      selectedTopic = topicsForChapter[0] || '';
    }
  });

  const QUESTION_TYPES = [
    'MCQ',
    '1-mark',
    '2-mark',
    '3-mark',
    '4-mark',
    '5-mark',
    '10-mark',
    'Application-based',
    'Competency-based'
  ];

  let questionType = $state('2-mark');
  let marks = $state(2);
  let difficulty = $state('Medium');
  let count = $state(3);
  let isGenerating = $state(false);

  function onQuestionTypeChange() {
    if (questionType === 'MCQ' || questionType === '1-mark') marks = 1;
    else if (questionType === '2-mark') marks = 2;
    else if (questionType === '3-mark') marks = 3;
    else if (questionType === '4-mark') marks = 4;
    else if (questionType === '5-mark') marks = 5;
    else if (questionType === '10-mark') marks = 10;
  }

  let selectedIds = $state({});
  let editingId = $state(null);
  let editPrompt = $state('');
  let editAnswer = $state('');

  function buildMockQuestion(idx) {
    const pool = AI_QUESTION_TEMPLATES[subject] || AI_QUESTION_TEMPLATES.Mathematics;
    const tpl = pool[idx % pool.length];
    const uid = `AIQ-${Date.now().toString().slice(-4)}-${Math.floor(Math.random() * 90 + 10)}`;
    return {
      id: uid,
      subject,
      chapter: selectedChapter || tpl.chapter,
      topic: selectedTopic || tpl.topic,
      questionType,
      marks: Number(marks),
      difficulty,
      prompt: tpl.prompt,
      answer: tpl.answer,
      explanation: tpl.explanation,
      markingScheme: tpl.markingScheme,
      status: 'Pending'
    };
  }

  async function generateQuestions() {
    isGenerating = true;
    try {
      const res = await generateQuestionsAi({
        subject,
        chapter: selectedChapter || subject,
        topic: selectedTopic || selectedChapter || subject,
        count: Number(count),
        marks: Math.max(1, Math.min(20, Math.round(Number(marks) || 1))),
        difficulty,
        question_types: [questionType],
        save_to_bank: false
      });
      const items = (res?.questions || []).map((q) => ({
        id: q.id,
        subject: q.subject,
        chapter: q.chapter,
        topic: q.topic,
        questionType: q.type || questionType,
        marks: q.marks,
        difficulty: q.difficulty,
        prompt: q.prompt,
        options: q.options || null,
        answer: q.answer_key,
        explanation: q.explanation || '',
        markingScheme: q.marking_scheme || [],
        status: 'Pending',
        provider: q.provider || 'fallback'
      }));
      if (items.length > 0) {
        aiGeneratedQuestionsStore.update((list) => [...items, ...list]);
      }
    } catch (err) {
      const info = formatApiError(err);
      if (info.isNetworkError) {
        const generated = Array.from({ length: Number(count) }, (_, i) => buildMockQuestion(i));
        aiGeneratedQuestionsStore.update((list) => [...generated, ...list]);
      }
    } finally {
      isGenerating = false;
    }
  }

  function mapTypeForBank(qType, rawMarks) {
    if (qType === 'MCQ') return 'MCQ';
    if (qType === '4-mark' || qType === '5-mark' || qType === '10-mark' || Number(rawMarks) >= 4) return 'LONG';
    return 'SHORT';
  }

  function mapMarksForBank(qType, rawMarks) {
    const parsed = Math.round(Number(rawMarks) || 0);
    if (parsed >= 1 && parsed <= 20) return parsed;
    const t = mapTypeForBank(qType, rawMarks);
    if (t === 'MCQ') return 1;
    if (t === 'LONG') return 4;
    return 2;
  }

  function pushToQuestionBank(q) {
    questionsStore.update((bank) => {
      if (bank.some((item) => item.id === q.id)) return bank;
      const bankType = mapTypeForBank(q.questionType, q.marks);
      const bankMarks = mapMarksForBank(q.questionType, q.marks);
      const scheme = (q.markingScheme || []).map((s) => ({
        step: s.step || s.criterion || 'Evaluation step',
        marks: Number(s.marks) || 0
      }));
      return [
        {
          id: q.id,
          subject: q.subject,
          chapter: q.chapter,
          topic: q.topic,
          type: bankType,
          marks: bankMarks,
          difficulty: q.difficulty,
          status: 'APPROVED',
          prompt: q.prompt,
          answerKey: q.answer,
          markingScheme: scheme,
          rubric: scheme.map((s) => ({
            criterion: s.step,
            marks: s.marks
          }))
        },
        ...bank
      ];
    });
  }

  function approveQuestion(id) {
    let approvedItem = null;
    aiGeneratedQuestionsStore.update((list) =>
      list.map((q) => {
        if (q.id === id) {
          approvedItem = { ...q, status: 'Approved' };
          return approvedItem;
        }
        return q;
      })
    );
    if (approvedItem) pushToQuestionBank(approvedItem);
  }

  function rejectQuestion(id) {
    aiGeneratedQuestionsStore.update((list) =>
      list.map((q) => (q.id === id ? { ...q, status: 'Rejected' } : q))
    );
  }

  function regenerateQuestion(id) {
    const replacement = buildMockQuestion(Math.floor(Math.random() * 10));
    aiGeneratedQuestionsStore.update((list) =>
      list.map((q) => (q.id === id ? { ...replacement, id: q.id } : q))
    );
  }

  function startEdit(q) {
    editingId = q.id;
    editPrompt = q.prompt;
    editAnswer = q.answer;
  }

  function saveEdit(id) {
    aiGeneratedQuestionsStore.update((list) =>
      list.map((q) => (q.id === id ? { ...q, prompt: editPrompt, answer: editAnswer } : q))
    );
    editingId = null;
  }

  function toggleSelect(id) {
    selectedIds = { ...selectedIds, [id]: !selectedIds[id] };
  }

  function approveSelected() {
    const ids = Object.keys(selectedIds).filter((k) => selectedIds[k]);
    if (ids.length === 0) return;
    ids.forEach((id) => approveQuestion(id));
    selectedIds = {};
  }

  let selectedCount = $derived(Object.values(selectedIds).filter(Boolean).length);
</script>

<div class="space-y-6">
  <!-- Generator Controls -->
  <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-6">
    <div class="mb-5">
      <h2 class="text-lg font-bold text-slate-900 flex items-center gap-2">
        <Sparkles class="w-5 h-5 text-purple-600" />
        AI Question Generator
      </h2>
      <p class="text-sm text-slate-500">
        Generate CBSE Class 10 board-aligned questions. Pending questions stay here until approved for the Question Bank.
      </p>
    </div>

    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      <div>
        <label class="block text-xs font-semibold text-slate-600 mb-1" for="aiq-subject">Subject</label>
        <select id="aiq-subject" bind:value={subject} class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white">
          <option value="Mathematics">Mathematics</option>
          <option value="Science">Science</option>
        </select>
      </div>

      <div>
        <label class="block text-xs font-semibold text-slate-600 mb-1" for="aiq-chapter">Chapter</label>
        <select id="aiq-chapter" bind:value={selectedChapter} class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white">
          {#each chaptersForSubject as ch}
            <option value={ch.name}>{ch.name}</option>
          {/each}
        </select>
      </div>

      <div>
        <label class="block text-xs font-semibold text-slate-600 mb-1" for="aiq-topic">Topic</label>
        <select id="aiq-topic" bind:value={selectedTopic} class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white">
          {#each topicsForChapter as t}
            <option value={t}>{t}</option>
          {/each}
        </select>
      </div>

      <div>
        <label class="block text-xs font-semibold text-slate-600 mb-1" for="aiq-type">Question Type</label>
        <select id="aiq-type" bind:value={questionType} onchange={onQuestionTypeChange} class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white">
          {#each QUESTION_TYPES as qt}
            <option value={qt}>{qt}</option>
          {/each}
        </select>
      </div>

      <div>
        <label class="block text-xs font-semibold text-slate-600 mb-1" for="aiq-marks">Marks (1–20)</label>
        <input id="aiq-marks" type="number" min="1" max="20" step="1" bind:value={marks} class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
        <div class="flex flex-wrap gap-1 mt-1.5">
          {#each [1, 2, 3, 4, 5, 10] as preset}
            <button
              type="button"
              onclick={() => (marks = preset)}
              class="px-2 py-0.5 rounded text-[11px] font-semibold border cursor-pointer {Number(marks) === preset
                ? 'bg-purple-600 text-white border-purple-600'
                : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-purple-50'}"
            >
              {preset}m
            </button>
          {/each}
        </div>
      </div>

      <div>
        <label class="block text-xs font-semibold text-slate-600 mb-1" for="aiq-diff">Difficulty</label>
        <select id="aiq-diff" bind:value={difficulty} class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white">
          <option value="Easy">Easy</option>
          <option value="Medium">Medium</option>
          <option value="Hard">Hard</option>
        </select>
      </div>

      <div>
        <label class="block text-xs font-semibold text-slate-600 mb-1" for="aiq-count">Number of Questions</label>
        <input id="aiq-count" type="number" min="1" max="10" bind:value={count} class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
      </div>

      <div class="flex items-end">
        <button
          type="button"
          onclick={generateQuestions}
          disabled={isGenerating}
          class="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg bg-purple-600 hover:bg-purple-700 disabled:opacity-60 text-white text-sm font-semibold shadow-sm transition-colors cursor-pointer"
        >
          {#if isGenerating}
            <Loader2 class="w-4 h-4 animate-spin" />
            Generating...
          {:else}
            <Sparkles class="w-4 h-4" />
            Generate Questions with AI
          {/if}
        </button>
      </div>
    </div>
  </div>

  <!-- Generated Questions List -->
  <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-6">
    <div class="flex flex-wrap items-center justify-between gap-3 mb-4">
      <div>
        <h3 class="text-base font-bold text-slate-900">
          Generated Questions ({$aiGeneratedQuestionsStore.length})
        </h3>
        <p class="text-xs text-slate-500">
          Only Approved questions are added to the Question Bank.
        </p>
      </div>

      {#if selectedCount > 0}
        <button
          type="button"
          onclick={approveSelected}
          class="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold cursor-pointer"
        >
          <ListChecks class="w-4 h-4" />
          Approve Selected ({selectedCount})
        </button>
      {/if}
    </div>

    {#if $aiGeneratedQuestionsStore.length === 0}
      <div class="text-center py-10 border border-dashed border-slate-200 rounded-xl bg-slate-50">
        <Sparkles class="w-8 h-8 text-purple-400 mx-auto mb-2" />
        <p class="text-sm font-medium text-slate-700">No AI questions generated yet</p>
        <p class="text-xs text-slate-500 mt-1">Select parameters above and click "Generate Questions with AI".</p>
      </div>
    {:else}
      <div class="space-y-4">
        {#each $aiGeneratedQuestionsStore as q (q.id)}
          <div class="border border-slate-200 rounded-xl p-4 bg-white">
            <div class="flex flex-wrap items-center justify-between gap-2 mb-3">
              <div class="flex items-center gap-2 flex-wrap">
                <input
                  type="checkbox"
                  checked={!!selectedIds[q.id]}
                  onchange={() => toggleSelect(q.id)}
                  class="rounded border-slate-300 text-purple-600"
                />
                <span class="text-xs font-mono font-semibold text-slate-500">{q.id}</span>
                <span class="px-2 py-0.5 rounded-full text-xs font-medium bg-slate-100 text-slate-700">{q.subject}</span>
                <span class="px-2 py-0.5 rounded-full text-xs font-medium bg-purple-50 text-purple-700">{q.chapter}</span>
                <span class="px-2 py-0.5 rounded-full text-xs font-medium bg-blue-50 text-blue-700">{q.topic}</span>
                <span class="px-2 py-0.5 rounded-full text-xs font-medium bg-amber-50 text-amber-700">{q.difficulty}</span>
                <span class="px-2 py-0.5 rounded-full text-xs font-semibold bg-slate-800 text-white">{q.marks}m</span>
              </div>

              <span class="px-2.5 py-0.5 rounded-full text-xs font-semibold {q.status === 'Approved'
                ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                : q.status === 'Rejected'
                  ? 'bg-red-50 text-red-700 border border-red-200'
                  : 'bg-amber-50 text-amber-700 border border-amber-200'}">
                {q.status}
              </span>
            </div>

            {#if editingId === q.id}
              <div class="space-y-2 mb-3">
                <textarea bind:value={editPrompt} rows="2" class="w-full rounded-lg border border-purple-400 p-2 text-sm"></textarea>
                <input type="text" bind:value={editAnswer} class="w-full rounded-lg border border-purple-400 p-2 text-sm" />
                <button
                  type="button"
                  onclick={() => saveEdit(q.id)}
                  class="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-purple-600 text-white text-xs font-semibold"
                >
                  <Check class="w-3.5 h-3.5" /> Save Changes
                </button>
              </div>
            {:else}
              <p class="text-sm font-semibold text-slate-900 mb-2">{q.prompt}</p>
              <div class="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs bg-slate-50 p-3 rounded-lg mb-3">
                <div>
                  <p class="font-semibold text-slate-700">Answer:</p>
                  <p class="text-slate-600 mb-2">{q.answer}</p>
                  <p class="font-semibold text-slate-700">Explanation:</p>
                  <p class="text-slate-600">{q.explanation}</p>
                </div>
                <div>
                  <p class="font-semibold text-slate-700 mb-1">Step-by-step Marking Scheme:</p>
                  <ul class="list-disc list-inside text-slate-600 space-y-0.5">
                    {#each q.markingScheme as ms}
                      <li>{ms.step} <span class="font-semibold">({ms.marks}m)</span></li>
                    {/each}
                  </ul>
                </div>
              </div>
            {/if}

            <div class="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onclick={() => approveQuestion(q.id)}
                class="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold cursor-pointer"
              >
                <CheckCircle2 class="w-3.5 h-3.5" /> Approve
              </button>
              <button
                type="button"
                onclick={() => startEdit(q)}
                class="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-300 hover:bg-slate-50 text-slate-700 text-xs font-semibold cursor-pointer"
              >
                <Pencil class="w-3.5 h-3.5" /> Edit
              </button>
              <button
                type="button"
                onclick={() => rejectQuestion(q.id)}
                class="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-red-200 hover:bg-red-50 text-red-600 text-xs font-semibold cursor-pointer"
              >
                <XCircle class="w-3.5 h-3.5" /> Reject
              </button>
              <button
                type="button"
                onclick={() => regenerateQuestion(q.id)}
                class="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-purple-200 hover:bg-purple-50 text-purple-700 text-xs font-semibold cursor-pointer"
              >
                <RefreshCw class="w-3.5 h-3.5" /> Regenerate
              </button>
            </div>
          </div>
        {/each}
      </div>
    {/if}
  </div>
</div>
