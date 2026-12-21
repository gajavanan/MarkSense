import { writable } from 'svelte/store';

const STORAGE_KEY = 'marksense_theme';
const isBrowser = typeof window !== 'undefined';

export const THEME_PRESETS = [
  {
    id: 'academic-mesh',
    label: 'Soft Indigo Mesh',
    shortLabel: 'Indigo Mesh',
    swatch: '#e0e7ff',
    ring: '#4f46e5',
    canvasClass: 'bg-gradient-to-br from-slate-50 via-indigo-50/50 to-sky-50/60 text-slate-900'
  },
  {
    id: 'warm-paper',
    label: 'Eye-Care Paper',
    shortLabel: 'Warm Paper',
    swatch: '#FAF7F2',
    ring: '#d97706',
    canvasClass: 'bg-[#FAF7F2] text-stone-900'
  },
  {
    id: 'cool-focus',
    label: 'Calm Sky & Mint',
    shortLabel: 'Cool Focus',
    swatch: '#ccfbf1',
    ring: '#0d9488',
    canvasClass: 'bg-gradient-to-br from-slate-50 via-teal-50/40 to-cyan-50/50 text-slate-900'
  },
  {
    id: 'midnight-dark',
    label: 'Midnight Slate Dark',
    shortLabel: 'Midnight Dark',
    swatch: '#0f172a',
    ring: '#818cf8',
    canvasClass: 'bg-slate-950 text-slate-100'
  }
];

const VALID_IDS = new Set(THEME_PRESETS.map((p) => p.id));

function loadInitialTheme() {
  if (isBrowser) {
    try {
      const saved = window.localStorage.getItem(STORAGE_KEY);
      if (saved && VALID_IDS.has(saved)) return saved;
    } catch {
      // ignore storage errors
    }
  }
  return 'academic-mesh';
}

export const activeTheme = writable(loadInitialTheme());

export function applyThemeClasses(themeId) {
  if (!isBrowser) return;
  const classes = THEME_PRESETS.map((p) => `theme-${p.id}`);
  for (const el of [document.documentElement, document.body]) {
    if (!el) continue;
    el.classList.remove(...classes);
    el.classList.add(`theme-${themeId}`);
  }
}

if (isBrowser) {
  activeTheme.subscribe((themeId) => {
    const safeId = VALID_IDS.has(themeId) ? themeId : 'academic-mesh';
    applyThemeClasses(safeId);
    try {
      window.localStorage.setItem(STORAGE_KEY, safeId);
    } catch {
      // ignore storage errors
    }
  });
}

export function setTheme(themeId) {
  if (VALID_IDS.has(themeId)) {
    activeTheme.set(themeId);
  }
}
