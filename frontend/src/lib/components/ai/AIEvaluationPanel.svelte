<script>
  import { aiEvaluationsStore } from '$lib/stores/aiStores';
  import { Sparkles, CheckCircle2, Pencil, Send, AlertCircle } from 'lucide-svelte';

  let editingId = $state(null);
  let draftMarks = $state(0);

  function acceptSuggestion(item) {
    aiEvaluationsStore.update((list) =>
      list.map((ev) =>
        ev.id === item.id
          ? { ...ev, teacherAwardedMarks: ev.suggestedMarks, finalized: false }
          : ev
      )
    );
  }

  function startEditMarks(item) {
    editingId = item.id;
    draftMarks = item.teacherAwardedMarks ?? item.suggestedMarks;
  }

  function saveEditedMarks(item) {
    const clamped = Math.max(0, Math.min(item.maxMarks, Number(draftMarks) || 0));
    aiEvaluationsStore.update((list) =>
      list.map((ev) =>
        ev.id === item.id ? { ...ev, teacherAwardedMarks: clamped, finalized: false } : ev
      )
    );
    editingId = null;
  }

  function submitFinalMarks(item) {
    const marksToFinalize = item.teacherAwardedMarks ?? item.suggestedMarks;
    aiEvaluationsStore.update((list) =>
      list.map((ev) =>
        ev.id === item.id
          ? { ...ev, teacherAwardedMarks: marksToFinalize, finalized: true }
          : ev
      )
    );
  }
</script>

<div class="bg-white rounded-xl border border-slate-200 shadow-sm p-6 mt-6">
  <div class="flex flex-wrap items-center justify-between gap-2 mb-5">
    <div>
      <h3 class="text-base font-bold text-slate-900 flex items-center gap-2">
        <Sparkles class="w-5 h-5 text-purple-600" />
        AI-Assisted Written Answer Evaluation
      </h3>
      <p class="text-xs text-slate-500">
        AI suggestions never finalize marks automatically. Review, edit if needed, and click Submit Final Marks.
      </p>
    </div>
  </div>

  <div class="space-y-5">
    {#each $aiEvaluationsStore as ev (ev.id)}
      <div class="border border-slate-200 rounded-xl p-5 bg-slate-50/60">
        <div class="flex flex-wrap items-center justify-between gap-2 mb-3">
          <div class="flex items-center gap-2">
            <span class="text-sm font-bold text-slate-900">{ev.studentName}</span>
            <span class="text-xs font-mono px-2 py-0.5 rounded bg-slate-200 text-slate-700">{ev.studentId}</span>
            <span class="text-xs px-2 py-0.5 rounded bg-purple-50 text-purple-700 font-medium">{ev.subject} • {ev.topic}</span>
          </div>
          {#if ev.finalized}
            <span class="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
              <CheckCircle2 class="w-3.5 h-3.5" /> Finalized: {ev.teacherAwardedMarks}/{ev.maxMarks}
            </span>
          {:else}
            <span class="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-50 text-amber-700 border border-amber-200">
              Pending Teacher Approval
            </span>
          {/if}
        </div>

        <p class="text-sm font-semibold text-slate-800 mb-3">
          Question ({ev.maxMarks} marks): {ev.question}
        </p>

        <div class="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-4">
          <div class="bg-white p-3.5 rounded-lg border border-slate-200">
            <p class="text-xs font-bold text-slate-600 mb-1">Student Typed Answer</p>
            <pre class="text-xs text-slate-800 whitespace-pre-wrap font-sans">{ev.studentAnswer}</pre>
          </div>
          <div class="bg-white p-3.5 rounded-lg border border-slate-200 space-y-2">
            <div>
              <p class="text-xs font-bold text-slate-600">Expected Answer</p>
              <p class="text-xs text-slate-800">{ev.expectedAnswer}</p>
            </div>
            <div>
              <p class="text-xs font-bold text-slate-600">Teacher Marking Scheme</p>
              <p class="text-xs text-slate-700">{ev.teacherScheme}</p>
            </div>
          </div>
        </div>

        <!-- AI Breakdown -->
        <div class="bg-purple-50/70 border border-purple-200 rounded-lg p-4 mb-4">
          <div class="flex flex-wrap items-center justify-between gap-2 mb-2">
            <p class="text-xs font-bold text-purple-900 flex items-center gap-1.5">
              <Sparkles class="w-4 h-4 text-purple-600" />
              AI Evaluation Breakdown — Suggested Score: {ev.suggestedMarks}/{ev.maxMarks}
            </p>
            <span class="text-xs font-semibold text-slate-700">
              Teacher Awarded: <strong>{ev.teacherAwardedMarks !== null ? `${ev.teacherAwardedMarks}/${ev.maxMarks}` : 'Not set'}</strong>
            </span>
          </div>

          <ul class="text-xs text-slate-700 space-y-1 mb-2">
            {#each ev.aiBreakdown as b}
              <li>• {b.criterion}: <strong>{b.awarded}/{b.max} mark</strong></li>
            {/each}
          </ul>

          <p class="text-xs text-slate-700 mb-2"><strong>AI Feedback:</strong> {ev.aiFeedback}</p>

          <div class="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
            <div class="text-amber-800 flex items-start gap-1">
              <AlertCircle class="w-3.5 h-3.5 shrink-0 mt-0.5" />
              <span><strong>Missing Steps:</strong> {ev.missingSteps.join(', ')}</span>
            </div>
            <div class="text-red-700 flex items-start gap-1">
              <AlertCircle class="w-3.5 h-3.5 shrink-0 mt-0.5" />
              <span><strong>Mistakes:</strong> {ev.mistakes.join(', ')}</span>
            </div>
          </div>
        </div>

        <!-- Actions -->
        <div class="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onclick={() => acceptSuggestion(ev)}
            disabled={ev.finalized}
            class="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-purple-600 hover:bg-purple-700 disabled:opacity-50 text-white text-xs font-semibold cursor-pointer"
          >
            <CheckCircle2 class="w-3.5 h-3.5" /> Accept AI Suggestion ({ev.suggestedMarks}/{ev.maxMarks})
          </button>

          {#if editingId === ev.id}
            <div class="inline-flex items-center gap-1.5">
              <input
                type="number"
                step="0.5"
                min="0"
                max={ev.maxMarks}
                bind:value={draftMarks}
                class="w-20 rounded-lg border border-purple-400 px-2 py-1 text-xs bg-white"
              />
              <button
                type="button"
                onclick={() => saveEditedMarks(ev)}
                class="px-3 py-1.5 rounded-lg bg-slate-800 text-white text-xs font-semibold cursor-pointer"
              >
                Save
              </button>
            </div>
          {:else}
            <button
              type="button"
              onclick={() => startEditMarks(ev)}
              disabled={ev.finalized}
              class="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 disabled:opacity-50 text-slate-700 text-xs font-semibold cursor-pointer"
            >
              <Pencil class="w-3.5 h-3.5" /> Edit Marks
            </button>
          {/if}

          <button
            type="button"
            onclick={() => submitFinalMarks(ev)}
            disabled={ev.finalized}
            class="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-white text-xs font-semibold cursor-pointer"
          >
            <Send class="w-3.5 h-3.5" /> {ev.finalized ? 'Marks Finalized' : 'Submit Final Marks'}
          </button>
        </div>
      </div>
    {/each}
  </div>
</div>
