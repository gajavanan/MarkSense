import axios from 'axios';

export function getAuthToken() {
  if (typeof window === 'undefined') return '';
  try {
    const direct =
      window.localStorage.getItem('marksense_token') ||
      window.localStorage.getItem('marksense_token_v2') ||
      window.localStorage.getItem('access_token') ||
      window.localStorage.getItem('token');
    if (direct) return direct;

    const session1 = JSON.parse(window.localStorage.getItem('marksense_session') || '{}');
    if (session1?.token) return session1.token;

    const session2 = JSON.parse(window.localStorage.getItem('marksense_session_v2') || '{}');
    if (session2?.token) return session2.token;
  } catch {
    // ignore storage errors
  }
  return '';
}

export function formatApiError(err) {
  if (err?.isNetworkError) {
    return { isNetworkError: true, message: err.message || 'Backend server is unreachable.' };
  }
  const hasResponse = Boolean(err?.response);
  if (!hasResponse && (err?.name === 'TypeError' || err?.code === 'ERR_NETWORK' || err?.code === 'ECONNABORTED')) {
    return { isNetworkError: true, message: 'Backend server is unreachable.' };
  }
  const detail =
    err?.detail ||
    (typeof err?.response?.data?.detail === 'string' && err.response.data.detail) ||
    (Array.isArray(err?.response?.data?.detail) &&
      err.response.data.detail.map((d) => d.msg).join('; ')) ||
    err?.message ||
    (err?.response?.status ? `HTTP ${err.response.status}` : 'Unexpected API error');
  return { isNetworkError: false, status: err?.response?.status || err?.status, message: detail };
}

export const API_BASE_URL =
  import.meta.env?.VITE_API_BASE_URL || '/api/v1';

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60000,
  headers: {
    'Content-Type': 'application/json'
  }
});

apiClient.interceptors.request.use((config) => {
  const token = getAuthToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  if (config.data instanceof FormData) {
    delete config.headers['Content-Type'];
  }
  return config;
});

/**
 * Computes smoothed mastery percentage for a topic.
 * Pending written marks must NEVER be treated as zero.
 */
export function computeTopicEstimate(record) {
  if (!record || record.gradedQuestions === 0 || record.possible === 0) {
    return {
      estimatePercent: null,
      displayLabel: 'No evidence yet'
    };
  }

  const estimatePercent = Math.round(((record.earned + 2) / (record.possible + 4)) * 100);
  return {
    estimatePercent,
    displayLabel: `${estimatePercent}%`
  };
}

/**
 * Generates ranked practice recommendations with plain-English reasons.
 * - If no graded evidence exists across any topic, returns approved questions in syllabus order.
 * - Otherwise ranks topics from lowest smoothed estimate to highest, prioritises Easy
 *   questions for weak topics (< 60%), and alternates topics (round-robin) without repeats.
 */
export function generatePracticeRecommendations(topicRecords, approvedQuestions, limit = 8) {
  const approved = (approvedQuestions || []).filter((q) => q.status === 'APPROVED');
  if (approved.length === 0) return [];

  const withEstimates = (topicRecords || []).map((rec) => ({
    ...rec,
    ...computeTopicEstimate(rec)
  }));

  const hasAnyEvidence = withEstimates.some((r) => r.estimatePercent !== null);

  if (!hasAnyEvidence) {
    const slice = limit ? approved.slice(0, limit) : approved;
    return slice.map((q) => ({
      question: q,
      topic: q.topic,
      subject: q.subject,
      estimatePercent: null,
      reason: `Starting in syllabus order: ${q.subject} — ${q.topic} (${q.difficulty}, ${q.marks}m) because you have no graded evidence yet.`
    }));
  }

  // Sort topics with evidence from lowest smoothed estimate to highest;
  // topics with no evidence go at the end so weak evidenced topics are addressed first.
  const rankedTopics = [...withEstimates].sort((a, b) => {
    if (a.estimatePercent === null && b.estimatePercent === null) return 0;
    if (a.estimatePercent === null) return 1;
    if (b.estimatePercent === null) return -1;
    return a.estimatePercent - b.estimatePercent;
  });

  // Group approved questions by topic
  const poolsByTopic = new Map();
  for (const topicRec of rankedTopics) {
    const topicQuestions = approved.filter((q) => q.topic === topicRec.topic);
    if (topicRec.estimatePercent !== null && topicRec.estimatePercent < 60) {
      // Prioritise Easy difficulty for weak topics (< 60%)
      topicQuestions.sort((a, b) => {
        const rank = { Easy: 0, Medium: 1, Hard: 2 };
        return (rank[a.difficulty] ?? 9) - (rank[b.difficulty] ?? 9);
      });
    }
    poolsByTopic.set(topicRec.topic, topicQuestions);
  }

  const recommendations = [];
  const selectedIds = new Set();
  let addedInPass = true;

  // Round-robin across ranked topics without repeating already-selected question IDs
  while (addedInPass && (!limit || recommendations.length < limit)) {
    addedInPass = false;
    for (const topicRec of rankedTopics) {
      if (limit && recommendations.length >= limit) break;
      const pool = poolsByTopic.get(topicRec.topic) || [];
      const nextQ = pool.find((q) => !selectedIds.has(q.id));
      if (nextQ) {
        selectedIds.add(nextQ.id);
        addedInPass = true;
        const reason =
          topicRec.estimatePercent !== null
            ? `Try this ${nextQ.difficulty.toLowerCase()} ${topicRec.topic} question because you earned ${topicRec.earned} of ${topicRec.possible} marks across ${topicRec.gradedQuestions} graded questions (smoothed mastery: ${topicRec.estimatePercent}%).`
            : `Explore ${topicRec.topic} (${nextQ.difficulty.toLowerCase()}, ${nextQ.marks}m) since you have no graded evidence in this topic yet.`;

        recommendations.push({
          question: nextQ,
          topic: topicRec.topic,
          subject: nextQ.subject,
          estimatePercent: topicRec.estimatePercent,
          reason
        });
      }
    }
  }

  return recommendations;
}

/**
 * Validates a set of selected questions against a CBSE Class 10 20-mark blueprint
 * (supports both Mathematics and Science blueprints).
 */
export function validatePaperAgainstBlueprint(selectedQuestions, blueprint) {
  const errors = [];
  const questions = selectedQuestions || [];

  if (blueprint.subject) {
    const wrongSubject = questions.filter((q) => q.subject !== blueprint.subject);
    if (wrongSubject.length > 0) {
      errors.push(
        `All questions must belong to ${blueprint.subject} (${wrongSubject.map((q) => q.id).join(', ')} belong to another subject).`
      );
    }
  }

  const totalMarks = questions.reduce((sum, q) => sum + Number(q.marks || 0), 0);
  if (totalMarks !== blueprint.totalMarks) {
    errors.push(`Total marks must equal ${blueprint.totalMarks} (currently ${totalMarks}).`);
  }

  const mcqCount = questions.filter((q) => q.type === 'MCQ').length;
  const shortCount = questions.filter((q) => q.type === 'SHORT').length;
  const longCount = questions.filter((q) => q.type === 'LONG').length;

  const warnings = [];
  if (blueprint.requiredCounts) {
    const reqM = blueprint.requiredCounts.MCQ_1 ?? 0;
    const reqS = blueprint.requiredCounts.SHORT_2 ?? 0;
    const reqL = blueprint.requiredCounts.LONG_4 ?? 0;
    if (mcqCount !== reqM || shortCount !== reqS || longCount !== reqL) {
      const msg = `Section counts differ from default (${mcqCount}/${reqM} MCQ, ${shortCount}/${reqS} SHORT, ${longCount}/${reqL} LONG).`;
      if (totalMarks === blueprint.totalMarks) warnings.push(msg);
      else errors.push(msg);
    }
  }

  const unapproved = questions.filter((q) => q.status !== 'APPROVED');
  if (unapproved.length > 0) {
    errors.push(`All selected questions must be APPROVED (${unapproved.map((q) => q.id).join(', ')} pending).`);
  }

  const coreTopics = blueprint.coreTopics || blueprint.algebraTopics || [];
  const requiredCorePercent = blueprint.requiredCorePercent ?? blueprint.requiredAlgebraPercent ?? 40;
  const coreLabel = blueprint.coreTopicLabel || 'Core Weight';

  const coreMarks = questions
    .filter((q) => Boolean(q.isCoreTopic ?? q.is_core_topic) || coreTopics.includes(q.topic))
    .reduce((sum, q) => sum + Number(q.marks || 0), 0);
  const corePercent = totalMarks > 0 ? Math.round((coreMarks / totalMarks) * 100) : 0;

  if (corePercent !== requiredCorePercent) {
    errors.push(
      `${coreLabel} must be ${requiredCorePercent}% weight (currently ${corePercent}%, ${coreMarks}/${totalMarks} marks).`
    );
  }

  return {
    valid: errors.length === 0,
    totalMarks,
    corePercent,
    algebraPercent: corePercent,
    errors,
    warnings
  };
}


export async function loginApi(loginId, password) {
  const res = await apiClient.post('/auth/login', {
    login_id: (loginId || '').trim(),
    password: password ?? ''
  });
  return res.data;
}

export async function getTeacherStudents() {
  const res = await apiClient.get('/teacher/students');
  return res.data;
}

export async function getTeacherQuestions() {
  const res = await apiClient.get('/teacher/questions');
  return res.data;
}

export async function createTeacherQuestion(payload) {
  const res = await apiClient.post('/teacher/questions', payload);
  return res.data;
}

export async function updateTeacherQuestion(questionId, patch) {
  const res = await apiClient.patch(`/teacher/questions/${questionId}`, patch);
  return res.data;
}

export async function approveTeacherQuestion(questionId) {
  const res = await apiClient.patch(`/teacher/questions/${questionId}/approve`);
  return res.data;
}

export async function approveAllTeacherQuestions(payload = {}) {
  const res = await apiClient.post('/teacher/questions/approve-all', payload);
  return res.data;
}

export async function deleteTeacherQuestion(questionId) {
  const res = await apiClient.delete(`/teacher/questions/${questionId}`);
  return res.data;
}

export const SUBMITTED_EVALUATIONS_KEY = 'marksense_submitted_evaluations';

function readSubmittedEvaluationsLocal() {
  if (typeof window === 'undefined') return [];
  try {
    const raw = window.localStorage.getItem(SUBMITTED_EVALUATIONS_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed)) return parsed;
    }
  } catch {
    // ignore storage errors
  }
  return [];
}

function writeSubmittedEvaluationsLocal(list) {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.setItem(SUBMITTED_EVALUATIONS_KEY, JSON.stringify(list));
  } catch {
    // ignore storage errors
  }
}

export function getSubmittedEvaluationsLocal() {
  return readSubmittedEvaluationsLocal();
}

export function saveSubmittedEvaluationLocal(submission) {
  if (!submission) return;
  const current = readSubmittedEvaluationsLocal();
  const idx = current.findIndex(
    (s) =>
      (submission.attempt_id && s.attempt_id === submission.attempt_id) ||
      (s.student_id === submission.student_id && s.paper_id === submission.paper_id)
  );
  if (idx >= 0) {
    current[idx] = { ...current[idx], ...submission };
  } else {
    current.unshift(submission);
  }
  writeSubmittedEvaluationsLocal(current);
}

function buildModelSolutionString(q) {
  const scheme = Array.isArray(q?.marking_scheme) ? q.marking_scheme : [];
  const lines = scheme.map((s, idx) =>
    typeof s === 'string'
      ? `Step ${idx + 1}: ${s}`
      : `Step ${idx + 1}: ${s.step || s.criterion || ''}${s.marks !== undefined ? ` (${s.marks}m)` : ''}`
  );
  const ans = q?.correct_answer || q?.answer_key || '';
  if (ans) lines.push(`Final Answer: ${ans}`);
  return lines.join('\n');
}

function buildFallbackSuggestionClient(q, awarded, maxM) {
  const qType = String(q?.type || q?.question_type || 'SHORT').toUpperCase();
  if (qType === 'MCQ') return '';
  if (awarded !== null && awarded !== undefined && maxM > 0 && awarded >= maxM) {
    return `Well-structured CBSE board answer (${awarded}/${maxM}). Keep stating the formula first, showing intermediate steps, and boxing the final answer with units.`;
  }
  const ans = q?.correct_answer || q?.answer_key || '';
  const promptLow = String(q?.prompt || q?.question_text || '').toLowerCase();
  if (promptLow.includes('lcm') || promptLow.includes('hcf')) {
    return `Write the formula LCM(a, b) = (a × b) / HCF(a, b) first, substitute the given values, and box the final answer${ans ? ` (${ans})` : ''} for full ${maxM} marks.`;
  }
  return `Start by writing the formula/theorem clearly, show intermediate calculation steps without skipping signs, and box the final answer${ans ? ` (${ans})` : ''} with proper SI units for full ${maxM} marks.`;
}

export function finalizeSubmittedEvaluationLocal(submissionOrMeta, updatesMap = {}) {
  if (!submissionOrMeta) return;
  const current = readSubmittedEvaluationsLocal();
  const idx = current.findIndex(
    (s) =>
      (submissionOrMeta.attempt_id && s.attempt_id === submissionOrMeta.attempt_id) ||
      (s.student_id === submissionOrMeta.student_id && s.paper_id === submissionOrMeta.paper_id)
  );
  const nextQuestions = (submissionOrMeta.questions || (idx >= 0 ? current[idx].questions : []) || []).map((q) => {
    const upd = updatesMap[q.question_id];
    const maxM = Number(q.max_marks || 1);
    const awarded = upd ? upd.awarded_marks : q.awarded_marks;
    const correctAns = q.correct_answer || q.answer_key || '';
    const modelSol = q.model_solution || buildModelSolutionString({ ...q, correct_answer: correctAns });
    const stepFb =
      (upd?.teacher_feedback ?? q.teacher_feedback ?? '').trim() ||
      (q.step_feedback || q.ai_feedback || '');
    const suggestion =
      q.improvement_suggestion ||
      buildFallbackSuggestionClient({ ...q, correct_answer: correctAns }, awarded, maxM);
    return {
      ...q,
      correct_answer: correctAns,
      model_solution: modelSol,
      awarded_marks: awarded,
      max_marks: maxM,
      is_correct: awarded !== null && awarded !== undefined && awarded >= maxM && maxM > 0,
      step_feedback: stepFb,
      teacher_feedback: upd?.teacher_feedback ?? q.teacher_feedback ?? '',
      improvement_suggestion: suggestion
    };
  });
  const totalAwarded = Math.round(nextQuestions.reduce((acc, q) => acc + (Number(q.awarded_marks) || 0), 0) * 2) / 2;
  const nextRecord = {
    ...(idx >= 0 ? current[idx] : {}),
    ...submissionOrMeta,
    status: 'FINALIZED',
    eval_status: 'FINALIZED',
    total_awarded: totalAwarded,
    questions: nextQuestions
  };
  if (idx >= 0) current[idx] = nextRecord;
  else current.unshift(nextRecord);
  writeSubmittedEvaluationsLocal(current);
}

function normalizeLocalResultPayload(sub) {
  if (!sub) return null;
  const qs = (sub.questions || []).map((q) => {
    const maxM = Number(q.max_marks || 1);
    const awarded = q.awarded_marks !== undefined && q.awarded_marks !== null ? Number(q.awarded_marks) : null;
    const correctAns = q.correct_answer || q.answer_key || '';
    const modelSol = q.model_solution || buildModelSolutionString({ ...q, correct_answer: correctAns });
    return {
      question_id: q.question_id,
      question_text: q.question_text || q.prompt || '',
      subject: sub.subject || 'Mathematics',
      topic: q.topic || '',
      question_type: q.question_type || q.type || 'SHORT',
      student_answer: q.student_answer ?? q.written_answer ?? q.selected_option ?? '',
      correct_answer: correctAns,
      model_solution: modelSol,
      marking_scheme: Array.isArray(q.marking_scheme) ? q.marking_scheme : [],
      awarded_marks: awarded,
      max_marks: maxM,
      is_correct: awarded !== null && awarded >= maxM && maxM > 0,
      step_feedback: q.step_feedback || q.teacher_feedback || q.ai_feedback || '',
      improvement_suggestion:
        q.improvement_suggestion ||
        buildFallbackSuggestionClient({ ...q, correct_answer: correctAns }, awarded, maxM)
    };
  });
  return {
    attempt_id: sub.attempt_id,
    paper_id: sub.paper_id,
    paper_title: sub.paper_title || sub.paper_id,
    subject: sub.subject || 'Mathematics',
    status: sub.status || 'SUBMITTED',
    eval_status: sub.eval_status || 'PENDING',
    released: String(sub.eval_status || sub.status || '').toUpperCase().includes('FINAL'),
    submitted_at: sub.submitted_at || null,
    total_awarded: Number(sub.total_awarded || 0),
    total_possible: Number(sub.total_possible || sub.total_marks || 0),
    questions: qs
  };
}

export async function getStudentAssessmentResult(paperId, studentId = null) {
  try {
    const res = await apiClient.get(`/student/assessments/${paperId}/result`);
    return res.data;
  } catch {
    const localSubs = readSubmittedEvaluationsLocal();
    const match = localSubs.find(
      (s) => s.paper_id === paperId && (!studentId || s.student_id === studentId)
    );
    return match ? normalizeLocalResultPayload(match) : null;
  }
}

export async function getStudentAttemptResult(attemptId, studentId = null) {
  try {
    const res = await apiClient.get(`/student/attempts/${attemptId}`);
    return res.data;
  } catch {
    const localSubs = readSubmittedEvaluationsLocal();
    const match = localSubs.find(
      (s) => s.attempt_id === attemptId && (!studentId || s.student_id === studentId)
    );
    return match ? normalizeLocalResultPayload(match) : null;
  }
}

function mergeRemoteAndLocalEvaluations(remoteList, localList) {
  const byKey = new Map();
  const keyFor = (s) => s?.attempt_id || `${s?.student_id || ''}::${s?.paper_id || ''}`;
  const studentPaperKey = (s) => (s?.student_id && s?.paper_id ? `${s.student_id}::${s.paper_id}` : '');
  const spToKey = new Map();

  for (const item of localList || []) {
    if (!item) continue;
    const k = keyFor(item);
    byKey.set(k, item);
    const sp = studentPaperKey(item);
    if (sp) spToKey.set(sp, k);
  }

  for (const item of remoteList || []) {
    if (!item) continue;
    const sp = studentPaperKey(item);
    const existingKey = byKey.has(keyFor(item)) ? keyFor(item) : sp ? spToKey.get(sp) : null;
    if (existingKey && existingKey !== keyFor(item)) {
      byKey.delete(existingKey);
    }
    const k = keyFor(item);
    byKey.set(k, item);
    if (sp) spToKey.set(sp, k);
  }

  return Array.from(byKey.values());
}

export async function getTeacherEvaluations(params = {}) {
  const localSubs = readSubmittedEvaluationsLocal();
  try {
    const res = await apiClient.get('/teacher/evaluations', { params });
    const remote = Array.isArray(res.data) ? res.data : [];
    const merged = mergeRemoteAndLocalEvaluations(remote, localSubs);
    return merged.filter((s) => {
      if (params.batch && params.batch !== 'All' && s.batch !== params.batch) return false;
      if (params.paper_id && params.paper_id !== 'All' && s.paper_id !== params.paper_id) return false;
      if (params.student_id && s.student_id !== params.student_id) return false;
      if (params.status && params.status !== 'All') {
        const st = String(s.status || '').toUpperCase();
        const ev = String(s.eval_status || '').toUpperCase();
        if (st !== params.status && ev !== params.status) return false;
      }
      return true;
    });
  } catch {
    return localSubs;
  }
}

export async function fetchEvaluations(params = {}) {
  return getTeacherEvaluations(params);
}

export async function runAiEvaluateSheet(attemptId, questionId = null) {
  const res = await apiClient.post(`/teacher/evaluations/${attemptId}/ai-evaluate`, {
    question_id: questionId
  });
  return res.data;
}

export async function submitTeacherEvaluationMarks(attemptId, updates) {
  const res = await apiClient.patch(`/teacher/evaluations/${attemptId}/marks`, { updates });
  return res.data;
}


export async function getAiStatus() {
  const res = await apiClient.get('/ai/status');
  return res.data;
}

export async function extractSyllabusAi(formData) {
  const headers = {};
  const token = getAuthToken();
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  let response;
  try {
    // Do NOT set Content-Type manually; browser adds multipart/form-data boundary automatically
    response = await fetch(`${API_BASE_URL}/ai/syllabus/extract`, {
      method: 'POST',
      headers,
      body: formData
    });
  } catch (networkErr) {
    const err = new Error('Backend server is unreachable at http://127.0.0.1:8000.');
    err.isNetworkError = true;
    err.cause = networkErr;
    throw err;
  }

  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail =
      (typeof data?.detail === 'string' && data.detail) ||
      (Array.isArray(data?.detail) && data.detail.map((d) => d.msg).join('; ')) ||
      `Request failed with HTTP ${response.status}`;
    const err = new Error(detail);
    err.status = response.status;
    err.isNetworkError = false;
    err.detail = detail;
    throw err;
  }
  return data;
}

export async function generateQuestionsAi(payload) {
  const res = await apiClient.post('/ai/questions/generate', payload);
  return res.data;
}

export async function generateSmartPaperAi(payload) {
  const res = await apiClient.post('/ai/papers/smart-generate', payload);
  return res.data;
}

export async function publishSmartPaperAi(payload) {
  const res = await apiClient.post('/ai/smart-paper/publish', payload);
  return res.data;
}

export async function publishTeacherPaper(payload) {
  const res = await apiClient.post('/teacher/papers/publish', payload);
  return res.data;
}

export async function getTeacherInsightsAi(payload) {
  const res = await apiClient.post('/ai/insights', payload);
  return res.data;
}

export async function aiEvaluateSubmission(attemptId, questionId = null) {
  const res = await apiClient.post(`/teacher/evaluations/${attemptId}/ai-evaluate`, {
    question_id: questionId
  });
  return res.data;
}


export async function getStudentAssessments() {
  const res = await apiClient.get('/student/assessments');
  return res.data;
}


export async function startStudentAssessment(paperId) {
  const res = await apiClient.post(`/student/assessments/${paperId}/start`);
  return res.data;
}

export async function saveStudentAnswer(attemptId, payload) {
  const res = await apiClient.post(`/student/attempts/${attemptId}/answers`, payload);
  return res.data;
}

export async function submitStudentAttempt(attemptId, payload = null) {
  const res = await apiClient.post(`/student/attempts/${attemptId}/submit`, payload || {});
  return res.data;
}

export async function submitStudentAssessmentByPaper(paperId, payload = null) {
  const res = await apiClient.post(`/student/assessments/${paperId}/submit`, payload || {});
  return res.data;
}


export async function getTeacherPapers() {
  const res = await apiClient.get('/teacher/papers');
  return res.data;
}

export function getLocalStudentAttempt(studentId, paperId) {
  if (typeof window === 'undefined' || !studentId || !paperId) return null;
  try {
    const raw = window.localStorage.getItem(`marksense_attempt_${studentId}_${paperId}`);
    if (raw) return JSON.parse(raw);
  } catch {
    // ignore
  }
  return null;
}

export function saveLocalStudentAttempt(studentId, paperId, state) {
  if (typeof window === 'undefined' || !studentId || !paperId) return;
  try {
    window.localStorage.setItem(
      `marksense_attempt_${studentId}_${paperId}`,
      JSON.stringify(state)
    );
  } catch {
    // ignore
  }
}
