<script>
  import { onMount } from 'svelte';
  import './layout.css';
  import '../app.css';
  import Navbar from '$lib/components/Navbar.svelte';
  import { activeTheme, THEME_PRESETS, applyThemeClasses } from '$lib/stores/theme';

  let { children } = $props();

  let currentPreset = $derived(
    THEME_PRESETS.find((p) => p.id === $activeTheme) || THEME_PRESETS[0]
  );

  onMount(() => {
    applyThemeClasses($activeTheme);
  });
</script>

<div class="min-h-screen flex flex-col transition-colors duration-200 {currentPreset.canvasClass}">
  <Navbar />
  <main class="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6">
    {@render children()}
  </main>
</div>
