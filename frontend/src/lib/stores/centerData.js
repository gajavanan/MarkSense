import { writable } from 'svelte/store';
import {
  INITIAL_USERS,
  INITIAL_AUDIT_LOG,
  INITIAL_QUESTIONS,
  INITIAL_TOPIC_NOTES,
  COMPLETED_BATCH_TESTS,
  ACTIVE_PAPERS_BY_BATCH,
  INITIAL_ATTEMPT_ATT_8801
} from '$lib/data/seedData';

const PUBLISHED_KEY = 'marksense_published_papers_v1';
const isBrowser = typeof window !== 'undefined';

function loadPublishedPapers() {
  if (isBrowser) {
    try {
      const raw = window.localStorage.getItem(PUBLISHED_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (Array.isArray(parsed)) return parsed;
      }
    } catch {
      // ignore storage errors
    }
  }
  return [];
}

export const usersStore = writable(structuredClone(INITIAL_USERS));
export const auditLogStore = writable(structuredClone(INITIAL_AUDIT_LOG));
export const questionsStore = writable(structuredClone(INITIAL_QUESTIONS));
export const topicNotesStore = writable(structuredClone(INITIAL_TOPIC_NOTES));
export const completedTestsStore = writable(structuredClone(COMPLETED_BATCH_TESTS));
export const activePapersStore = writable(structuredClone(ACTIVE_PAPERS_BY_BATCH));
export const markingAttemptStore = writable(structuredClone(INITIAL_ATTEMPT_ATT_8801));
export const publishedPapersStore = writable(loadPublishedPapers());

if (isBrowser) {
  publishedPapersStore.subscribe((val) => {
    try {
      window.localStorage.setItem(PUBLISHED_KEY, JSON.stringify(val));
    } catch {
      // ignore storage errors
    }
  });
}
