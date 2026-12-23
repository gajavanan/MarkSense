<script>
  import { getTeacherInsightsAi, formatApiError } from '$lib/api/client';
  import { Sparkles, Users, TrendingUp, AlertTriangle, CheckCircle2, RefreshCw } from 'lucide-svelte';

  let batchFilter = $state('All'); // 'All' | 'Batch A' | 'Batch B'
  let subjectFilter = $state('All'); // 'All' | 'Mathematics' | 'Science'
  let isRefreshing = $state(false);
  let aiHeadline = $state('"18 students are struggling with Factorisation. Conduct an additional revision session."');
  let aiDrills = $state([]);

  const TOPIC_PERF = [
    { topic: 'Factorisation', subject: 'Mathematics', batchA: 38, batchB: 42 },
    { topic: 'Quadratic Equations', subject: 'Mathematics', batchA: 64, batchB: 59 },
    { topic: 'Triangles (BPT)', subject: 'Mathematics', batchA: 52, batchB: 48 },
    { topic: 'Chemical Reactions', subject: 'Science', batchA: 45, batchB: 51 },
    { topic: 'Electricity', subject: 'Science', batchA: 72, batchB: 68 }
  ];

  let filteredTopics = $derived(
    TOPIC_PERF.filter((t) => subjectFilter === 'All' || t.subject === subjectFilter)
  );

  let totalStudents = $derived(batchFilter === 'All' ? 42 : 21);
  let classAverage = $derived(
    batchFilter === 'Batch A' ? '61%' : batchFilter === 'Batch B' ? '58%' : '60%'
  );

  const COMMON_MISTAKES = [
    'Sign errors when solving linear factors (e.g. x - 3 = 0 written as x = -3).',
    'Missing SI units (Ω, J, V) in Electricity numericals.',
    'Unbalanced oxygen atoms in redox chemical equations.'
  ];

  const ATTENTION_STUDENTS = [
    { name: 'Aarav Sharma', id: 'STU_A01', batch: 'Batch A', weakTopic: 'Factorisation', score: '38%' },
    { name: 'Rohan Verma', id: 'STU_A04', batch: 'Batch A', weakTopic: 'Chemical Reactions', score: '41%' },
    { name: 'Sneha Iyer', id: 'STU_B02', batch: 'Batch B', weakTopic: 'Factorisation', score: '36%' }
  ];

  let filteredAttention = $derived(
    ATTENTION_STUDENTS.filter((s) => batchFilter === 'All' || s.batch === batchFilter)
  );

  async function refreshAiInsights() {
    isRefreshing = true;
    try {
      const res = await getTeacherInsightsAi({
        subject: subjectFilter,
        batch_analytics_summary: {
          batch: batchFilter,
          topics: filteredTopics,
          class_average: classAverage
        }
      });
      if (res?.headline_insight) aiHeadline = res.headline_insight;
      if (Array.isArray(res?.next_class_drills)) aiDrills = res.next_class_drills;
    } catch (err) {
      const info = formatApiError(err);
      if (!info.isNetworkError) {
        aiHeadline = `Error (${info.status || 'API'}): ${info.message}`;
      } else {
        aiHeadline = 'Backend offline — showing cached insight: "18 students are struggling with Factorisation. Conduct an additional revision session."';
      }
    } finally {
      isRefreshing = false;
    }
  }
</script>

<div class="space-y-6">
  <!-- Filters & AI Insight -->
  <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-6">
    <div class="flex flex-wrap items-center justify-between gap-3 mb-5">
      <div>
        <h2 class="text-lg font-bold text-slate-900 flex items-center gap-2">
          <Sparkles class="w-5 h-5 text-purple-600" />
          AI Teacher Insights
        </h2>
        <p class="text-xs text-slate-500">Batch-level performance analytics and actionable AI recommendations.</p>
      </div>

      <div class="flex flex-wrap gap-2">
        <button
          type="button"
          onclick={refreshAiInsights}
          disabled={isRefreshing}
          class="inline-flex items-center gap-1.5 rounded-lg bg-purple-600 hover:bg-purple-700 disabled:opacity-60 text-white px-3 py-1.5 text-xs font-semibold cursor-pointer"
        >
          <RefreshCw class="w-3.5 h-3.5 {isRefreshing ? 'animate-spin' : ''}" />
          {isRefreshing ? 'Refreshing...' : 'Refresh AI Insights'}
        </button>
        <select bind:value={batchFilter} class="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium bg-white">
          <option value="All">All Batches</option>
          <option value="Batch A">Batch A</option>
          <option value="Batch B">Batch B</option>
        </select>
        <select bind:value={subjectFilter} class="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium bg-white">
          <option value="All">All Subjects</option>
          <option value="Mathematics">Mathematics</option>
          <option value="Science">Science</option>
        </select>
      </div>
    </div>

    <!-- AI Insight Banner -->
    <div class="p-4 rounded-xl bg-purple-50 border border-purple-200 mb-6 flex items-start gap-3">
      <Sparkles class="w-5 h-5 text-purple-600 shrink-0 mt-0.5" />
      <div>
        <p class="text-xs font-bold text-purple-800 uppercase">AI Actionable Insight</p>
        <p class="text-sm font-medium text-slate-900 mt-0.5">
          {aiHeadline}
        </p>
        {#if aiDrills.length > 0}
          <ul class="text-xs text-slate-700 mt-2 list-disc list-inside space-y-0.5">
            {#each aiDrills as drill}
              <li>{drill}</li>
            {/each}
          </ul>
        {/if}
      </div>
    </div>

    <!-- KPI Cards -->
    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      <div class="p-4 rounded-xl border border-slate-200 bg-slate-50">
        <p class="text-xs text-slate-500 flex items-center gap-1.5"><Users class="w-4 h-4 text-purple-600" /> Total Students</p>
        <p class="text-2xl font-bold text-slate-900 mt-1">{totalStudents}</p>
      </div>
      <div class="p-4 rounded-xl border border-slate-200 bg-slate-50">
        <p class="text-xs text-slate-500 flex items-center gap-1.5"><TrendingUp class="w-4 h-4 text-emerald-600" /> Class Average</p>
        <p class="text-2xl font-bold text-slate-900 mt-1">{classAverage}</p>
      </div>
      <div class="p-4 rounded-xl border border-slate-200 bg-slate-50">
        <p class="text-xs text-slate-500 flex items-center gap-1.5"><AlertTriangle class="w-4 h-4 text-red-500" /> Weakest Topic</p>
        <p class="text-base font-bold text-slate-900 mt-1">Factorisation (40%)</p>
      </div>
      <div class="p-4 rounded-xl border border-slate-200 bg-slate-50">
        <p class="text-xs text-slate-500 flex items-center gap-1.5"><CheckCircle2 class="w-4 h-4 text-emerald-600" /> Strongest Topic</p>
        <p class="text-base font-bold text-slate-900 mt-1">Electricity (70%)</p>
      </div>
    </div>
  </div>

  <!-- Charts Grid -->
  <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
    <!-- Topic-wise Performance -->
    <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-6">
      <h3 class="text-sm font-bold text-slate-900 mb-4">Topic-wise Performance (Batch A vs Batch B)</h3>
      <div class="space-y-3">
        {#each filteredTopics as item}
          <div>
            <div class="flex justify-between text-xs font-medium text-slate-700 mb-1">
              <span>{item.topic} <span class="text-slate-400">({item.subject})</span></span>
              <span>A: {item.batchA}% • B: {item.batchB}%</span>
            </div>
            <div class="grid grid-cols-2 gap-1.5">
              <div class="h-2 bg-slate-100 rounded-full overflow-hidden">
                <div class="h-full bg-purple-600 rounded-full" style="width: {item.batchA}%"></div>
              </div>
              <div class="h-2 bg-slate-100 rounded-full overflow-hidden">
                <div class="h-full bg-indigo-400 rounded-full" style="width: {item.batchB}%"></div>
              </div>
            </div>
          </div>
        {/each}
      </div>
    </div>

    <!-- Math vs Science & Student Improvement -->
    <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-6 space-y-5">
      <div>
        <h3 class="text-sm font-bold text-slate-900 mb-3">Mathematics vs Science Average</h3>
        <div class="space-y-2.5">
          <div>
            <div class="flex justify-between text-xs font-semibold text-slate-700 mb-1">
              <span>Mathematics</span><span>56%</span>
            </div>
            <div class="h-2.5 bg-slate-100 rounded-full overflow-hidden">
              <div class="h-full bg-purple-600 rounded-full" style="width: 56%"></div>
            </div>
          </div>
          <div>
            <div class="flex justify-between text-xs font-semibold text-slate-700 mb-1">
              <span>Science</span><span>64%</span>
            </div>
            <div class="h-2.5 bg-slate-100 rounded-full overflow-hidden">
              <div class="h-full bg-emerald-500 rounded-full" style="width: 64%"></div>
            </div>
          </div>
        </div>
      </div>

      <div>
        <h3 class="text-sm font-bold text-slate-900 mb-2">Student Improvement Trend</h3>
        <p class="text-xs text-slate-600">
          Average score improved by <strong class="text-emerald-600">+8.4%</strong> over the last 3 assessments across {batchFilter === 'All' ? 'Batch A & Batch B' : batchFilter}.
        </p>
      </div>
    </div>
  </div>

  <!-- Common Mistakes & Students Needing Attention -->
  <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
    <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-6">
      <h3 class="text-sm font-bold text-slate-900 mb-3">Common Student Mistakes</h3>
      <ul class="space-y-2 text-xs text-slate-700 list-disc list-inside">
        {#each COMMON_MISTAKES as m}
          <li>{m}</li>
        {/each}
      </ul>
    </div>

    <div class="bg-white rounded-xl border border-slate-200 shadow-sm p-6">
      <h3 class="text-sm font-bold text-slate-900 mb-3">Students Needing Attention</h3>
      <div class="space-y-2">
        {#each filteredAttention as st}
          <div class="flex items-center justify-between p-2.5 rounded-lg bg-slate-50 border border-slate-200 text-xs">
            <div>
              <span class="font-bold text-slate-800">{st.name}</span>
              <span class="text-slate-500 ml-1">({st.id} • {st.batch})</span>
            </div>
            <span class="px-2 py-0.5 rounded-full bg-red-50 text-red-700 font-semibold">
              {st.weakTopic}: {st.score}
            </span>
          </div>
        {/each}
      </div>
    </div>
  </div>
</div>
