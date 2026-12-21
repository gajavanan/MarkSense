<script>
  import { currentUser, logout, returnToAdmin } from '$lib/stores/auth';
  import { activeTheme, THEME_PRESETS, setTheme } from '$lib/stores/theme';
  import { GraduationCap, LogOut, ArrowLeft, Palette } from 'lucide-svelte';

  let activePreset = $derived(
    THEME_PRESETS.find((p) => p.id === $activeTheme) || THEME_PRESETS[0]
  );
</script>

<header class="sticky top-0 z-40 bg-slate-900 text-white border-b border-slate-800 shadow-sm">
  <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-3 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
    <div class="flex items-center gap-3">
      <div class="h-10 w-10 rounded-xl bg-indigo-600 flex items-center justify-center shadow-inner">
        <GraduationCap class="w-6 h-6 text-white" />
      </div>
      <div>
        <div class="flex items-center gap-2">
          <span class="text-lg font-bold tracking-tight">MarkSense</span>
          {#if $currentUser}
            <span class="text-[11px] font-semibold uppercase tracking-wider px-2 py-0.5 rounded-full bg-indigo-500/20 text-indigo-300 border border-indigo-400/30">
              {$currentUser.role}
            </span>
          {/if}
        </div>
        <p class="text-xs text-slate-400">
          CBSE Class 10 &bull; Mathematics &amp; Science Tuition Centre
        </p>
      </div>
    </div>

    <div class="flex flex-wrap items-center gap-3">
      <!-- Background / Theme Switcher -->
      <div
        class="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl bg-slate-800/90 border border-slate-700/80"
        title="Theme: {activePreset.label}"
      >
        <Palette class="w-3.5 h-3.5 text-indigo-300 mr-0.5" />
        <span class="text-[11px] text-slate-300 hidden md:inline mr-1">{activePreset.shortLabel}</span>
        {#each THEME_PRESETS as preset (preset.id)}
          {@const selected = $activeTheme === preset.id}
          <button
            type="button"
            onclick={() => setTheme(preset.id)}
            aria-label="Switch background to {preset.label}"
            title={preset.label}
            class="w-4 h-4 rounded-full border transition-transform cursor-pointer {selected
              ? 'scale-115 ring-2 ring-offset-2 ring-offset-slate-900 border-white'
              : 'border-slate-500 hover:scale-110 opacity-85 hover:opacity-100'}"
            style="background-color: {preset.swatch}; {selected ? `--tw-ring-color: ${preset.ring};` : ''}"
          ></button>
        {/each}
      </div>

      {#if $currentUser}
        <div class="flex flex-wrap items-center gap-2.5">
          {#if $currentUser.jumpedFromAdmin}
            <button
              type="button"
              onclick={returnToAdmin}
              class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-amber-500/20 hover:bg-amber-500/30 text-amber-200 text-xs font-semibold border border-amber-400/40 transition-colors cursor-pointer"
            >
              <ArrowLeft class="w-3.5 h-3.5" />
              Back to Admin
            </button>
          {/if}
          <div class="text-right">
            <p class="text-xs font-semibold text-white">{$currentUser.name}</p>
            <p class="text-[11px] font-mono text-indigo-300">{$currentUser.loginId}</p>
          </div>
          <button
            type="button"
            onclick={logout}
            class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold border border-slate-700 transition-colors cursor-pointer"
          >
            <LogOut class="w-3.5 h-3.5" />
            Logout
          </button>
        </div>
      {/if}
    </div>
  </div>
</header>
