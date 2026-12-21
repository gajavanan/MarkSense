import { writable } from 'svelte/store';
import { MOCK_SYLLABUS_DATA, AI_EVALUATION_SAMPLES } from '$lib/data/aiMockData';

const browser = typeof window !== 'undefined';

function persistentStore(key, initialValue) {
  let start = structuredClone(initialValue);
  if (browser) {
    try {
      const saved = window.localStorage.getItem(key);
      if (saved) start = JSON.parse(saved);
    } catch {
      // ignore storage errors
    }
  }
  const store = writable(start);
  if (browser) {
    store.subscribe((val) => {
      try {
        window.localStorage.setItem(key, JSON.stringify(val));
      } catch {
        // ignore storage errors
      }
    });
  }
  return store;
}

export const syllabusStore = persistentStore('marksense_ai_syllabus_v1', {
  board: 'CBSE',
  className: 'Class 10',
  subject: 'Mathematics',
  academicYear: '2026-27',
  language: 'English',
  approved: false,
  chapters: MOCK_SYLLABUS_DATA.Mathematics
});

// Generated AI questions live in a separate list until approved.
// Only APPROVED questions are pushed into questionsStore.
export const aiGeneratedQuestionsStore = persistentStore('marksense_ai_gen_questions_v1', []);

export const aiEvaluationsStore = persistentStore(
  'marksense_ai_evaluations_v1',
  AI_EVALUATION_SAMPLES
);

export const smartPapersStore = persistentStore('marksense_ai_smart_papers_v1', []);
