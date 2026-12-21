<script>
  import { WEEKLY_REVISION_PLAN } from '$lib/data/aiMockData';
  import { Sparkles, Play, BookOpen, Calendar, HelpCircle, AlertCircle } from 'lucide-svelte';

  let { student = null } = $props();

  let activeModal = $state(null); // 'practice' | 'explanation' | 'questions' | 'plan' | null

  let hasHistory = $derived((student?.topicHistory?.length || 0) > 0);

  const SAMPLE_MASTERY = [
    { topic: 'Factorisation', mastery: 38, color: 'bg-red-500' },
    { topic: 'Chemical Reactions', mastery: 42, color: 'bg-amber-500' },
    { topic: 'Similarity and Geometry', mastery: 50, color: 'bg-blue-500' },
    { topic: 'Electricity', mastery: 70, color: 'bg-emerald-500' }
  ];
</script>

<div class="space-y-6">
  {#if !hasHistory}
    <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-8 text-center">
      <AlertCircle class="w-10 h-10 text-purple-500 mx-auto mb-3" />
      <h3 class="text-base font-bold text-slate-900">AI Personalized Learning Assistant</h3>
      <p class="text-sm text-slate-600 mt-2 max-w-md mx-auto">
        No graded evidence yet. Complete your first assessment to unlock personalized learning recommendations.
      </p>
    </div>
  {:else}
    <!-- Topic Mastery & AI Recommendation -->
    <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-6">
      <div class="flex flex-wrap items-center justify-between gap-2 mb-4">
        <div>
          <h2 class="text-lg font-bold text-slate-900 flex items-center gap-2">
            <Sparkles class="w-5 h-5 text-purple-600" />
            AI Personalized Learning Assistant
          </h2>
          <p class="text-xs text-slate-500">
            Tailored study guidance for {student?.name || 'Student'} based on recent CBSE Class 10 performance.
          </p>
        </div>
      </div>

      <!-- Recommendation Banner -->
      <div class="p-4 rounded-xl bg-purple-50 border border-purple-200 mb-6">
        <p class="text-xs font-bold uppercase tracking-wider text-purple-700 mb-1">AI Recommendation</p>
        <p class="text-sm font-medium text-slate-900">
          "Your weakest topic is Factorisation. Practise splitting the middle term before moving to advanced questions."
        </p>
        <div class="flex flex-wrap gap-2 mt-4">
          <button
            type="button"
            onclick={() => (activeModal = 'practice')}
            class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-purple-600 hover:bg-purple-700 text-white text-xs font-semibold cursor-pointer"
          >
            <Play class="w-3.5 h-3.5" /> Start Practice
          </button>
          <button
            type="button"
            onclick={() => (activeModal = 'explanation')}
            class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-white border border-slate-300 hover:bg-slate-50 text-slate-700 text-xs font-semibold cursor-pointer"
          >
            <BookOpen class="w-3.5 h-3.5" /> View Explanation
          </button>
          <button
            type="button"
            onclick={() => (activeModal = 'questions')}
            class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-white border border-slate-300 hover:bg-slate-50 text-slate-700 text-xs font-semibold cursor-pointer"
          >
            <HelpCircle class="w-3.5 h-3.5" /> Generate Practice Questions
          </button>
          <button
            type="button"
            onclick={() => (activeModal = 'plan')}
            class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-white border border-slate-300 hover:bg-slate-50 text-slate-700 text-xs font-semibold cursor-pointer"
          >
            <Calendar class="w-3.5 h-3.5" /> View Study Plan
          </button>
        </div>
      </div>

      <!-- Interactive Action Drawer -->
      {#if activeModal}
        <div class="mb-6 p-4 rounded-xl border border-purple-200 bg-slate-50">
          <div class="flex items-center justify-between mb-2">
            <p class="text-xs font-bold text-purple-800 uppercase">
              {activeModal === 'practice'
                ? 'Quick Practice: Factorisation'
                : activeModal === 'explanation'
                  ? 'Concept Explanation: Splitting the Middle Term'
                  : activeModal === 'questions'
                    ? 'AI Practice Set (Factorisation)'
                    : 'Focused 6-Day Study Plan'}
            </p>
            <button type="button" onclick={() => (activeModal = null)} class="text-xs text-slate-500 hover:text-slate-800 cursor-pointer">Close</button>
          </div>
          {#if activeModal === 'explanation'}
            <p class="text-xs text-slate-700">
              For ax² + bx + c = 0, find two integers p and q such that p × q = a × c and p + q = b. Rewrite bx as px + qx, then factor by grouping.
            </p>
          {:else if activeModal === 'questions' || activeModal === 'practice'}
            <ul class="text-xs text-slate-700 space-y-1.5 list-disc list-inside">
              <li>Solve x² - 7x + 12 = 0 by factorisation. (Ans: x = 3, 4)</li>
              <li>Solve 2x² + 5x - 3 = 0 by splitting the middle term. (Ans: x = 1/2, -3)</li>
              <li>Solve x² - 9x + 20 = 0. (Ans: x = 4, 5)</li>
            </ul>
          {:else}
            <p class="text-xs text-slate-700">Spend 25–35 mins daily on your weakest topics below to raise your mastery above 65%.</p>
          {/if}
        </div>
      {/if}

      <!-- Topic Mastery Chart -->
      <h3 class="text-sm font-bold text-slate-800 mb-3">Topic Mastery Overview</h3>
      <div class="space-y-3">
        {#each SAMPLE_MASTERY as item}
          <div>
            <div class="flex justify-between text-xs font-semibold text-slate-700 mb-1">
              <span>{item.topic}</span>
              <span>{item.mastery}%</span>
            </div>
            <div class="w-full h-2.5 bg-slate-100 rounded-full overflow-hidden">
              <div class="h-full {item.color} rounded-full" style="width: {item.mastery}%"></div>
            </div>
          </div>
        {/each}
      </div>
    </div>

    <!-- Weekly Revision Planner -->
    <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-6">
      <h3 class="text-base font-bold text-slate-900 mb-4 flex items-center gap-2">
        <Calendar class="w-5 h-5 text-purple-600" />
        Weekly Revision Planner
      </h3>
      <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
        {#each WEEKLY_REVISION_PLAN as day}
          <div class="p-4 rounded-xl border border-slate-200 bg-slate-50">
            <div class="flex items-center justify-between mb-1">
              <span class="text-xs font-bold text-purple-700">{day.day}</span>
              <span class="text-[11px] font-medium text-slate-500">{day.duration}</span>
            </div>
            <p class="text-sm font-semibold text-slate-900">{day.focus}</p>
            <p class="text-xs text-slate-600 mt-1">{day.activity}</p>
          </div>
        {/each}
      </div>
    </div>
  {/if}
</div>
