<script>
  import { onMount, onDestroy } from 'svelte';
  import Chart from 'chart.js/auto';
  import { computeTopicEstimate } from '$lib/api/client';
  import { activeTheme } from '$lib/stores/theme';
  import { BarChart3 } from 'lucide-svelte';

  let { topicHistory = [] } = $props();

  let canvasEl = $state(null);
  let chartInstance = null;

  let evidencedTopics = $derived(
    topicHistory
      .map((t) => ({ ...t, ...computeTopicEstimate(t) }))
      .filter((t) => t.estimatePercent !== null)
  );

  function renderChart() {
    if (!canvasEl) return;
    if (chartInstance) {
      chartInstance.destroy();
      chartInstance = null;
    }
    if (evidencedTopics.length === 0) return;

    const labels = evidencedTopics.map((t) => t.topic);
    const data = evidencedTopics.map((t) => t.estimatePercent);
    const colors = data.map((pct) => {
      if (pct < 50) return 'rgba(239, 68, 68, 0.85)'; // red-500
      if (pct < 70) return 'rgba(245, 158, 11, 0.85)'; // amber-500
      return 'rgba(16, 185, 129, 0.85)'; // emerald-500
    });

    const isDark = $activeTheme === 'midnight-dark';
    const tickColor = isDark ? '#cbd5e1' : '#475569';
    const gridColor = isDark ? 'rgba(148, 163, 184, 0.15)' : 'rgba(148, 163, 184, 0.22)';

    chartInstance = new Chart(canvasEl, {
      type: 'bar',
      data: {
        labels,
        datasets: [
          {
            label: 'Smoothed Mastery (%)',
            data,
            backgroundColor: colors,
            borderRadius: 6,
            maxBarThickness: 48
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: (ctx) => `Smoothed Mastery: ${ctx.parsed.y}%`
            }
          }
        },
        scales: {
          x: {
            ticks: { color: tickColor },
            grid: { display: false }
          },
          y: {
            beginAtZero: true,
            max: 100,
            ticks: {
              color: tickColor,
              callback: (val) => `${val}%`
            },
            grid: { color: gridColor }
          }
        }
      }
    });
  }

  $effect(() => {
    // Re-render whenever evidencedTopics, canvasEl, or activeTheme changes
    evidencedTopics;
    canvasEl;
    $activeTheme;
    renderChart();
  });

  onDestroy(() => {
    if (chartInstance) chartInstance.destroy();
  });
</script>

{#if evidencedTopics.length === 0}
  <div class="h-64 rounded-xl border-2 border-dashed border-slate-200 bg-slate-50 flex flex-col items-center justify-center text-center p-6">
    <BarChart3 class="w-10 h-10 text-slate-300 mb-2" />
    <p class="text-sm font-medium text-slate-700">No graded topic evidence yet</p>
    <p class="text-xs text-slate-500 mt-1 max-w-sm">
      Complete your first assessment or wait for teacher marking to unlock your smoothed mastery chart.
    </p>
  </div>
{:else}
  <div class="h-64 w-full">
    <canvas bind:this={canvasEl}></canvas>
  </div>
{/if}
