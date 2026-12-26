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
const QUESTIONS_KEY = 'marksense_questions_v1';
const isBrowser = typeof window !== 'undefined';

export function scaleMarkingScheme(rawScheme, newMarks) {
  const target = Math.max(1, Math.min(20, Math.round(Number(newMarks) || 1)));
  const roundHalf = (n) => Math.round(n * 2) / 2;
  const items = Array.isArray(rawScheme) ? rawScheme : [];
  if (items.length === 0) {
    if (target === 1) return [{ step: 'Correct answer / concept stated', marks: 1 }];
    if (target <= 2) {
      const first = roundHalf(target / 2);
      return [
        { step: 'Formula / concept setup', marks: first },
        { step: 'Accurate calculation & final answer', marks: roundHalf(target - first) }
      ];
    }
    const first = roundHalf(Math.max(0.5, roundHalf(target * 0.25)));
    const mid = roundHalf(Math.max(0.5, roundHalf(target * 0.5)));
    return [
      { step: 'Formula / theorem / concept statement', marks: first },
      { step: 'Detailed derivation / step-by-step working', marks: mid },
      { step: 'Final boxed answer with proper units', marks: roundHalf(Math.max(0.5, target - first - mid)) }
    ];
  }
  const parsed = items.map((s) =>
    typeof s === 'string'
      ? { step: s, marks: 0 }
      : { step: s?.step || s?.criterion || 'Evaluation step', marks: Math.max(0, Number(s?.marks) || 0) }
  );
  const origSum = parsed.reduce((acc, p) => acc + p.marks, 0);
  const scaled =
    origSum <= 0
      ? parsed.map((p) => ({ step: p.step, marks: roundHalf(target / parsed.length) }))
      : parsed.map((p) => ({ step: p.step, marks: roundHalf((p.marks / origSum) * target) }));
  const residual = roundHalf(target - scaled.reduce((acc, p) => acc + p.marks, 0));
  if (residual !== 0 && scaled.length > 0) {
    let maxIdx = 0;
    for (let i = 1; i < scaled.length; i++) {
      if (scaled[i].marks > scaled[maxIdx].marks) maxIdx = i;
    }
    const candidate = roundHalf(scaled[maxIdx].marks + residual);
    scaled[maxIdx].marks = candidate >= 0 ? candidate : Math.max(0, roundHalf(scaled[maxIdx].marks + residual));
  }
  return scaled;
}

function loadQuestions() {
  const seeded = structuredClone(INITIAL_QUESTIONS);
  if (!isBrowser) return seeded;
  try {
    const raw = window.localStorage.getItem(QUESTIONS_KEY);
    if (!raw) return seeded;
    const saved = JSON.parse(raw);
    if (!Array.isArray(saved) || saved.length === 0) return seeded;
    const seen = new Set();
    const cleanSaved = [];
    for (const item of saved) {
      if (!item || !item.id || seen.has(item.id)) continue;
      seen.add(item.id);
      cleanSaved.push(item);
    }
    const missingSeeded = seeded.filter((q) => q?.id && !seen.has(q.id));
    return [...cleanSaved, ...missingSeeded];
  } catch {
    return seeded;
  }
}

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

export function deriveDefaultPassword(loginId) {
  const clean = String(loginId || '').trim();
  if (clean.length < 4) return clean;
  return `${clean.slice(0, 2).toUpperCase()}${clean.slice(2, 4).toLowerCase()}${clean.slice(-2)}`;
}

function buildStudentLoginId(fullName, batch, studentId) {
  const firstWord = (fullName || 'User').trim().split(/\s+/)[0] || 'User';
  const padded = firstWord.padEnd(4, 'x');
  const prefix4 = padded.slice(0, 1).toUpperCase() + padded.slice(1, 4).toLowerCase();
  const numMatch = String(studentId || '').match(/(\d{2})$/);
  const num = numMatch ? numMatch[1] : '01';
  const yearCode = batch === 'Batch B' ? '2012' : '2011';
  return `${prefix4}${yearCode}${num}`;
}

function normalizeUserRecord(u) {
  const roleUpper = (u.role || 'STUDENT').toUpperCase();
  const isStudent = roleUpper === 'STUDENT';
  const sid = u.student_id || u.id;
  const fullName = u.full_name || u.name || sid;
  const batch = u.batch || (isStudent ? 'Batch A' : 'Both Batches');
  const loginId = isStudent
    ? u.login_id || u.loginId || buildStudentLoginId(fullName, batch, sid)
    : u.login_id || u.loginId || sid;
  const password = isStudent
    ? u.password || deriveDefaultPassword(loginId)
    : u.password;

  return {
    ...u,
    id: sid,
    student_id: isStudent ? sid : u.student_id,
    name: fullName,
    full_name: fullName,
    loginId,
    login_id: loginId,
    ...(password ? { password } : {}),
    role: roleUpper,
    batch,
    subject: u.subject || 'Mathematics & Science',
    classLevel: u.classLevel || u.class_level || 'Class 10',
    topicHistory: Array.isArray(u.topicHistory)
      ? u.topicHistory
      : Array.isArray(u.topic_history)
        ? u.topic_history
        : []
  };
}

function buildInitialUsers() {
  const normalized = INITIAL_USERS.map((u) => normalizeUserRecord(structuredClone(u)));
  // Explicitly guarantee Diya Patel (STU_A02 / Diya201102, Batch A) is present in fallback roster
  const hasDiyaA02 = normalized.some(
    (u) => u.id === 'STU_A02' && u.name === 'Diya Patel'
  );
  if (!hasDiyaA02) {
    const idx = normalized.findIndex((u) => u.id === 'STU_A02');
    const diyaRecord = normalizeUserRecord({
      id: 'STU_A02',
      student_id: 'STU_A02',
      name: 'Diya Patel',
      full_name: 'Diya Patel',
      login_id: 'Diya201102',
      loginId: 'Diya201102',
      role: 'STUDENT',
      board: 'CBSE',
      classLevel: 'Class 10',
      subject: 'Mathematics & Science',
      batch: 'Batch A',
      questionBankAccess: false,
      isNewStudent: false,
      topicHistory: []
    });
    if (idx >= 0) normalized[idx] = diyaRecord;
    else normalized.push(diyaRecord);
  }
  return normalized;
}

/**
 * Merge backend student records into the existing users list, deduplicating by student_id / login_id.
 * Preserves existing fallback entries and merges topicHistory / activity fields cleanly.
 */
export function mergeRosterStudents(baseUsers, incomingStudents) {
  const nonStudents = [];
  const byStudentId = new Map();
  const idByLoginId = new Map();

  for (const raw of baseUsers || []) {
    const u = normalizeUserRecord(raw);
    if (u.role !== 'STUDENT') {
      nonStudents.push(u);
      continue;
    }
    byStudentId.set(u.id, u);
    if (u.login_id) idByLoginId.set(u.login_id.toLowerCase(), u.id);
  }

  for (const raw of incomingStudents || []) {
    const inc = normalizeUserRecord({ ...raw, role: 'STUDENT' });
    const loginKey = (inc.login_id || '').toLowerCase();
    const matchedId = byStudentId.has(inc.id)
      ? inc.id
      : loginKey && idByLoginId.has(loginKey)
        ? idByLoginId.get(loginKey)
        : inc.id;

    const existing = byStudentId.get(matchedId);
    if (existing) {
      const mergedHistory =
        Array.isArray(inc.topicHistory) && inc.topicHistory.length > 0
          ? inc.topicHistory
          : existing.topicHistory;
      byStudentId.set(matchedId, {
        ...existing,
        ...inc,
        id: matchedId,
        student_id: matchedId,
        loginId: inc.login_id || existing.loginId,
        login_id: inc.login_id || existing.login_id,
        topicHistory: mergedHistory,
        isNewStudent:
          raw.is_new_student !== undefined
            ? Boolean(raw.is_new_student) && mergedHistory.length === 0
            : existing.isNewStudent
      });
    } else {
      byStudentId.set(matchedId, inc);
      if (loginKey) idByLoginId.set(loginKey, matchedId);
    }
  }

  const mergedStudents = Array.from(byStudentId.values()).sort((a, b) => {
    const ba = a.batch === 'Batch A' ? 0 : a.batch === 'Batch B' ? 1 : 2;
    const bb = b.batch === 'Batch A' ? 0 : b.batch === 'Batch B' ? 1 : 2;
    if (ba !== bb) return ba - bb;
    return String(a.id).localeCompare(String(b.id));
  });

  return [...nonStudents, ...mergedStudents];
}

export const usersStore = writable(buildInitialUsers());
export const STUDENT_CREDENTIALS = buildInitialUsers()
  .filter((u) => u.role === 'STUDENT')
  .map((u) => ({
    id: u.id,
    student_id: u.id,
    name: u.full_name,
    full_name: u.full_name,
    batch: u.batch,
    loginId: u.login_id,
    login_id: u.login_id,
    password: u.password || deriveDefaultPassword(u.login_id),
    role: 'student',
    subject: u.subject,
    classLevel: u.classLevel,
    bankAccess: false,
    active: true
  }));

export function mergeStudentsIntoUsers(incomingStudents) {
  if (!Array.isArray(incomingStudents) || incomingStudents.length === 0) return;
  usersStore.update((current) => mergeRosterStudents(current, incomingStudents));
}
export function normalizeQuestionRecord(q) {
  if (!q) return null;
  const rawStatus = String(q.status || 'APPROVED').toUpperCase();
  const status = rawStatus === 'PENDING' ? 'PENDING' : 'APPROVED';
  const rawSource = String(q.source || 'manual').toLowerCase();
  const source = rawSource === 'ai_syllabus' ? 'ai_syllabus' : 'manual';
  const scheme = Array.isArray(q.markingScheme)
    ? q.markingScheme
    : Array.isArray(q.marking_scheme)
      ? q.marking_scheme
      : Array.isArray(q.rubric)
        ? q.rubric.map((r) => ({ step: r.criterion || r.step || 'Step', marks: Number(r.marks) || 0 }))
        : [];
  const rawOpts = q.options;
  let parsedOptions = [];
  if (Array.isArray(rawOpts)) {
    parsedOptions = rawOpts.map((o) => String(o ?? '').trim()).filter(Boolean);
  } else if (typeof rawOpts === 'string' && rawOpts.trim()) {
    try {
      const jp = JSON.parse(rawOpts);
      if (Array.isArray(jp)) parsedOptions = jp.map((o) => String(o ?? '').trim()).filter(Boolean);
    } catch {
      parsedOptions = rawOpts.split('\n').map((o) => o.trim()).filter(Boolean);
    }
  }
  return {
    ...q,
    id: String(q.id).trim(),
    subject: q.subject || 'Mathematics',
    chapter: q.chapter || q.topic || 'General',
    topic: q.topic || 'General',
    type: String(q.type || 'SHORT').toUpperCase(),
    marks: Math.max(1, Math.min(20, Math.round(Number(q.marks) || 1))),
    difficulty: q.difficulty || 'Medium',
    status,
    source,
    isCoreTopic: Boolean(q.isCoreTopic ?? q.is_core_topic ?? false),
    prompt: q.prompt || '',
    options: parsedOptions,
    answerKey: q.answerKey ?? q.answer_key ?? '',
    markingScheme: scheme
  };
}

export function mergeQuestionsIntoStore(incoming, { authoritative = false } = {}) {
  if (!Array.isArray(incoming)) return;
  if (!authoritative && incoming.length === 0) return;

  questionsStore.update((current) => {
    const prevById = new Map();
    const prevOrder = [];
    for (const raw of current || []) {
      const q = normalizeQuestionRecord(raw);
      if (!q?.id) continue;
      prevById.set(q.id, q);
      prevOrder.push(q.id);
    }

    if (authoritative) {
      // Backend list is the single source of truth — drop stale/temp local IDs
      const seen = new Set();
      const liveList = [];
      for (const raw of incoming) {
        const q = normalizeQuestionRecord(raw);
        if (!q?.id || seen.has(q.id)) continue;
        seen.add(q.id);
        const existing = prevById.get(q.id);
        liveList.push({
          ...(existing || {}),
          ...q,
          id: String(q.id),
          source: q.source || existing?.source || 'manual',
          isCoreTopic: Boolean(q.isCoreTopic ?? existing?.isCoreTopic ?? false)
        });
      }
      return liveList;
    }

    const byId = new Map(prevById);
    const newIds = [];
    for (const raw of incoming) {
      const q = normalizeQuestionRecord(raw);
      if (!q?.id) continue;
      if (byId.has(q.id)) {
        const existing = byId.get(q.id);
        byId.set(q.id, {
          ...existing,
          ...q,
          id: String(q.id),
          source: q.source || existing.source || 'manual',
          isCoreTopic: q.isCoreTopic || existing.isCoreTopic || false
        });
      } else {
        byId.set(q.id, q);
        newIds.push(q.id);
      }
    }
    return [...newIds.reverse(), ...prevOrder].map((id) => byId.get(id)).filter(Boolean);
  });
}

export const auditLogStore = writable(structuredClone(INITIAL_AUDIT_LOG));
export const questionsStore = writable(
  loadQuestions()
    .map((q) => normalizeQuestionRecord(q))
    .filter((q) => q && q.id)
);
export const topicNotesStore = writable(structuredClone(INITIAL_TOPIC_NOTES));
export const completedTestsStore = writable(structuredClone(COMPLETED_BATCH_TESTS));
export const activePapersStore = writable(structuredClone(ACTIVE_PAPERS_BY_BATCH));
export const markingAttemptStore = writable(structuredClone(INITIAL_ATTEMPT_ATT_8801));
export const publishedPapersStore = writable(loadPublishedPapers());

const SUBMITTED_EVALS_KEY = 'marksense_submitted_evaluations';

function loadSubmittedEvals() {
  if (isBrowser) {
    try {
      const raw = window.localStorage.getItem(SUBMITTED_EVALS_KEY);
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

export const submittedEvaluationsStore = writable(loadSubmittedEvals());

if (isBrowser) {
  questionsStore.subscribe((val) => {
    try {
      window.localStorage.setItem(QUESTIONS_KEY, JSON.stringify(val));
    } catch {
      // ignore storage errors
    }
  });
  publishedPapersStore.subscribe((val) => {
    try {
      window.localStorage.setItem(PUBLISHED_KEY, JSON.stringify(val));
    } catch {
      // ignore storage errors
    }
  });
  submittedEvaluationsStore.subscribe((val) => {
    try {
      window.localStorage.setItem(SUBMITTED_EVALS_KEY, JSON.stringify(val));
    } catch {
      // ignore storage errors
    }
  });
}
