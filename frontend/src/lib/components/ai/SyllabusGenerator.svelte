<script>
  import { syllabusStore } from '$lib/stores/aiStores';
  import { MOCK_SYLLABUS_DATA } from '$lib/data/aiMockData';
  import { extractSyllabusAi } from '$lib/api/client';
  import {
    UploadCloud,
    FileText,
    Trash2,
    Sparkles,
    ChevronDown,
    ChevronRight,
    Plus,
    Pencil,
    Check,
    CheckCircle2,
    ArrowRight
  } from 'lucide-svelte';

  let { onContinueToQuestions = () => {} } = $props();

  let board = $state($syllabusStore.board || 'CBSE');
  let className = $state($syllabusStore.className || 'Class 10');
  let subject = $state($syllabusStore.subject || 'Mathematics');
  let academicYear = $state($syllabusStore.academicYear || '2026-27');
  let language = $state($syllabusStore.language || 'English');

  let uploadedFile = $state(null);
  let rawFile = $state(null);
  let uploadProgress = $state(0);
  let isDragging = $state(false);
  let isAnalyzing = $state(false);
  let analyzed = $state(true);
  let fileError = $state('');
  let apiNotice = $state('');

  let expandedChapters = $state({ CH_M1: true, CH_M4: true, CH_S1: true });
  let editingChapterId = $state(null);
  let editingChapterName = $state('');
  let newTopicByChapter = $state({});

  const ACCEPTED_EXT = ['pdf', 'docx', 'jpg', 'jpeg', 'png'];

  function handleFile(file) {
    fileError = '';
    if (!file) return;
    const ext = file.name.split('.').pop()?.toLowerCase() || '';
    if (!ACCEPTED_EXT.includes(ext)) {
      fileError = 'Unsupported file format. Please upload PDF, DOCX, JPG, or PNG.';
      return;
    }
    rawFile = file;
    uploadedFile = {
      name: file.name,
      size: file.size < 1024 * 1024
        ? `${(file.size / 1024).toFixed(1)} KB`
        : `${(file.size / (1024 * 1024)).toFixed(2)} MB`
    };
    uploadProgress = 0;
    const timer = setInterval(() => {
      uploadProgress = Math.min(100, uploadProgress + 20);
      if (uploadProgress >= 100) clearInterval(timer);
    }, 80);
  }

  function onFileInput(e) {
    handleFile(e.target.files?.[0]);
  }

  function onDrop(e) {
    e.preventDefault();
    isDragging = false;
    handleFile(e.dataTransfer?.files?.[0]);
  }

  function removeFile() {
    uploadedFile = null;
    rawFile = null;
    uploadProgress = 0;
    fileError = '';
  }

  async function analyzeSyllabus() {
    isAnalyzing = true;
    fileError = '';
    apiNotice = '';
    try {
      const formData = new FormData();
      if (rawFile) formData.append('file', rawFile);
      formData.append('board', board);
      formData.append('class_name', className);
      formData.append('subject', subject);
      formData.append('academic_year', academicYear);

      const res = await extractSyllabusAi(formData);
      const chapters = Array.isArray(res?.chapters) && res.chapters.length > 0
        ? res.chapters
        : structuredClone(MOCK_SYLLABUS_DATA[subject] || MOCK_SYLLABUS_DATA.Mathematics);

      syllabusStore.set({
        board,
        className,
        subject,
        academicYear,
        language,
        approved: false,
        chapters
      });
      expandedChapters = { [chapters[0]?.id]: true };
      apiNotice = res?.provider === 'gemini'
        ? 'Syllabus extracted via Google Gemini.'
        : 'Extracted syllabus via backend CBSE fallback.';
      analyzed = true;
    } catch {
      const chapters = structuredClone(MOCK_SYLLABUS_DATA[subject] || MOCK_SYLLABUS_DATA.Mathematics);
      syllabusStore.set({
        board,
        className,
        subject,
        academicYear,
        language,
        approved: false,
        chapters
      });
      expandedChapters = { [chapters[0]?.id]: true };
      apiNotice = 'Backend offline — extracted syllabus using local CBSE fallback.';
      analyzed = true;
    } finally {
      isAnalyzing = false;
    }
  }

  function toggleChapter(id) {
    expandedChapters = { ...expandedChapters, [id]: !expandedChapters[id] };
  }

  function startEditChapter(ch) {
    editingChapterId = ch.id;
    editingChapterName = ch.name;
  }

  function saveChapterName(id) {
    if (!editingChapterName.trim()) return;
    syllabusStore.update((s) => ({
      ...s,
      approved: false,
      chapters: s.chapters.map((c) => (c.id === id ? { ...c, name: editingChapterName.trim() } : c))
    }));
    editingChapterId = null;
  }

  function addTopic(chapterId) {
    const text = (newTopicByChapter[chapterId] || '').trim();
    if (!text) return;
    syllabusStore.update((s) => ({
      ...s,
      approved: false,
      chapters: s.chapters.map((c) =>
        c.id === chapterId ? { ...c, topics: [...c.topics, text] } : c
      )
    }));
    newTopicByChapter = { ...newTopicByChapter, [chapterId]: '' };
  }

  function deleteTopic(chapterId, topicIdx) {
    syllabusStore.update((s) => ({
      ...s,
      approved: false,
      chapters: s.chapters.map((c) =>
        c.id === chapterId
          ? { ...c, topics: c.topics.filter((_, idx) => idx !== topicIdx) }
          : c
      )
    }));
  }

  function approveSyllabus() {
    syllabusStore.update((s) => ({ ...s, approved: true }));
  }
</script>

<div class="space-y-6">
  <!-- Upload & Configuration Card -->
  <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-6">
    <div class="flex flex-wrap items-center justify-between gap-3 mb-5">
      <div>
        <h2 class="text-lg font-bold text-slate-900 flex items-center gap-2">
          <Sparkles class="w-5 h-5 text-purple-600" />
          AI Syllabus Upload &amp; Extractor
        </h2>
        <p class="text-sm text-slate-500">
          Upload a CBSE Class 10 syllabus document to extract chapters and topics (Frontend Demo).
        </p>
      </div>
      {#if $syllabusStore.approved}
        <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
          <CheckCircle2 class="w-4 h-4" /> Syllabus Approved
        </span>
      {/if}
    </div>

    <div class="grid grid-cols-1 lg:grid-cols-12 gap-6">
      <!-- Drag & Drop Area -->
      <div class="lg:col-span-6">
        <div
          role="region"
          aria-label="Syllabus file upload"
          ondragover={(e) => { e.preventDefault(); isDragging = true; }}
          ondragleave={() => (isDragging = false)}
          ondrop={onDrop}
          class="border-2 border-dashed rounded-xl p-6 text-center transition-colors {isDragging
            ? 'border-purple-500 bg-purple-50'
            : 'border-slate-300 bg-slate-50 hover:border-purple-400'}"
        >
          <UploadCloud class="w-10 h-10 text-purple-600 mx-auto mb-3" />
          <p class="text-sm font-semibold text-slate-800">
            Drag &amp; drop your syllabus file here
          </p>
          <p class="text-xs text-slate-500 mt-1 mb-4">
            Supports PDF, DOCX, JPG, and PNG
          </p>
          <label class="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-purple-600 hover:bg-purple-700 text-white text-sm font-medium cursor-pointer transition-colors">
            Browse File
            <input type="file" accept=".pdf,.docx,.jpg,.jpeg,.png" class="hidden" onchange={onFileInput} />
          </label>
        </div>

        {#if fileError}
          <p class="text-xs text-red-600 mt-2">{fileError}</p>
        {/if}

        {#if uploadedFile}
          <div class="mt-4 p-3.5 rounded-lg border border-slate-200 bg-slate-50">
            <div class="flex items-center justify-between gap-2">
              <div class="flex items-center gap-2.5 min-w-0">
                <FileText class="w-5 h-5 text-purple-600 shrink-0" />
                <div class="min-w-0">
                  <p class="text-sm font-medium text-slate-800 truncate">{uploadedFile.name}</p>
                  <p class="text-xs text-slate-500">{uploadedFile.size} • {uploadProgress}% uploaded</p>
                </div>
              </div>
              <button
                type="button"
                onclick={removeFile}
                class="p-1.5 text-slate-400 hover:text-red-600 rounded-md hover:bg-red-50 transition-colors"
                title="Remove uploaded file"
              >
                <Trash2 class="w-4 h-4" />
              </button>
            </div>
            <div class="w-full h-1.5 bg-slate-200 rounded-full overflow-hidden mt-2.5">
              <div
                class="h-full bg-purple-600 transition-all duration-150"
                style="width: {uploadProgress}%"
              ></div>
            </div>
          </div>
        {/if}
      </div>

      <!-- Selection Fields -->
      <div class="lg:col-span-6 grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label class="block text-xs font-semibold text-slate-600 mb-1" for="syl-board">Board</label>
          <select id="syl-board" bind:value={board} class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white">
            <option value="CBSE">CBSE</option>
          </select>
        </div>
        <div>
          <label class="block text-xs font-semibold text-slate-600 mb-1" for="syl-class">Class</label>
          <select id="syl-class" bind:value={className} class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white">
            <option value="Class 10">Class 10</option>
          </select>
        </div>
        <div>
          <label class="block text-xs font-semibold text-slate-600 mb-1" for="syl-subject">Subject</label>
          <select id="syl-subject" bind:value={subject} class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white">
            <option value="Mathematics">Mathematics</option>
            <option value="Science">Science</option>
          </select>
        </div>
        <div>
          <label class="block text-xs font-semibold text-slate-600 mb-1" for="syl-year">Academic Year</label>
          <select id="syl-year" bind:value={academicYear} class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white">
            <option value="2026-27">2026-27</option>
            <option value="2025-26">2025-26</option>
          </select>
        </div>
        <div class="sm:col-span-2">
          <label class="block text-xs font-semibold text-slate-600 mb-1" for="syl-lang">Language</label>
          <select id="syl-lang" bind:value={language} class="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white">
            <option value="English">English</option>
            <option value="Hindi">Hindi</option>
          </select>
        </div>
        <div class="sm:col-span-2 flex items-end pt-1">
          <button
            type="button"
            onclick={analyzeSyllabus}
            disabled={isAnalyzing}
            class="w-full inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-lg bg-purple-600 hover:bg-purple-700 disabled:opacity-60 text-white text-sm font-semibold shadow-sm transition-colors cursor-pointer"
          >
            <Sparkles class="w-4 h-4" />
            {isAnalyzing ? 'Analyzing Syllabus...' : 'Analyze Syllabus'}
          </button>
          {#if apiNotice}
            <p class="text-xs text-purple-700 font-medium mt-2">{apiNotice}</p>
          {/if}
        </div>
      </div>
    </div>
  </div>

  <!-- Extracted Syllabus Preview -->
  {#if analyzed}
    <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-6">
      <div class="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div>
          <h3 class="text-base font-bold text-slate-900">
            Extracted Syllabus Preview — {$syllabusStore.board} {$syllabusStore.className} {$syllabusStore.subject}
          </h3>
          <p class="text-xs text-slate-500">
            {$syllabusStore.chapters.length} chapters extracted • Edit chapter names, add or remove topics before approving.
          </p>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onclick={approveSyllabus}
            class="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-emerald-600 text-emerald-700 hover:bg-emerald-50 text-sm font-semibold transition-colors cursor-pointer"
          >
            <CheckCircle2 class="w-4 h-4" />
            {$syllabusStore.approved ? 'Approved' : 'Approve Syllabus'}
          </button>
          <button
            type="button"
            onclick={onContinueToQuestions}
            class="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-purple-600 hover:bg-purple-700 text-white text-sm font-semibold transition-colors cursor-pointer"
          >
            Continue to Question Generation
            <ArrowRight class="w-4 h-4" />
          </button>
          {#if apiNotice}
            <p class="text-xs text-purple-700 font-medium mt-2">{apiNotice}</p>
          {/if}
        </div>
      </div>

      <div class="space-y-3">
        {#each $syllabusStore.chapters as ch (ch.id)}
          <div class="border border-slate-200 rounded-xl overflow-hidden">
            <div class="bg-slate-50 px-4 py-3 flex items-center justify-between gap-2">
              <div class="flex items-center gap-2 flex-1 min-w-0">
                <button
                  type="button"
                  onclick={() => toggleChapter(ch.id)}
                  class="text-slate-500 hover:text-slate-800 cursor-pointer"
                >
                  {#if expandedChapters[ch.id]}
                    <ChevronDown class="w-4 h-4" />
                  {:else}
                    <ChevronRight class="w-4 h-4" />
                  {/if}
                </button>

                {#if editingChapterId === ch.id}
                  <input
                    type="text"
                    bind:value={editingChapterName}
                    class="flex-1 rounded-md border border-purple-400 px-2.5 py-1 text-sm bg-white"
                  />
                  <button
                    type="button"
                    onclick={() => saveChapterName(ch.id)}
                    class="p-1.5 rounded-md bg-purple-600 text-white hover:bg-purple-700"
                    title="Save chapter name"
                  >
                    <Check class="w-3.5 h-3.5" />
                  </button>
                {:else}
                  <button
                    type="button"
                    onclick={() => toggleChapter(ch.id)}
                    class="text-sm font-semibold text-slate-800 text-left truncate cursor-pointer"
                  >
                    {ch.name}
                  </button>
                  <span class="text-xs text-slate-400">({ch.topics.length} topics)</span>
                {/if}
              </div>

              {#if editingChapterId !== ch.id}
                <button
                  type="button"
                  onclick={() => startEditChapter(ch)}
                  class="p-1.5 text-slate-400 hover:text-purple-600 rounded-md hover:bg-purple-50"
                  title="Edit chapter name"
                >
                  <Pencil class="w-3.5 h-3.5" />
                </button>
              {/if}
            </div>

            {#if expandedChapters[ch.id]}
              <div class="p-4 bg-white space-y-2">
                <div class="flex flex-wrap gap-2">
                  {#each ch.topics as topic, idx}
                    <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-slate-100 text-slate-700">
                      {topic}
                      <button
                        type="button"
                        onclick={() => deleteTopic(ch.id, idx)}
                        class="text-slate-400 hover:text-red-600 cursor-pointer"
                        title="Delete topic"
                      >
                        ×
                      </button>
                    </span>
                  {/each}
                </div>

                <div class="flex gap-2 pt-2">
                  <input
                    type="text"
                    placeholder="Add a new topic..."
                    bind:value={newTopicByChapter[ch.id]}
                    onkeydown={(e) => e.key === 'Enter' && addTopic(ch.id)}
                    class="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                  />
                  <button
                    type="button"
                    onclick={() => addTopic(ch.id)}
                    class="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-900 text-white text-xs font-medium cursor-pointer"
                  >
                    <Plus class="w-3.5 h-3.5" /> Add Topic
                  </button>
                </div>
              </div>
            {/if}
          </div>
        {/each}
      </div>
    </div>
  {/if}
</div>
