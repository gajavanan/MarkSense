import axios from 'axios';

export const apiClient = axios.create({
  baseURL: import.meta.env?.VITE_API_BASE_URL || 'http://localhost:8000/api/v1',
  timeout: 10000,
  headers: {
    'Content-Type': 'application/json'
  }
});

apiClient.interceptors.request.use((config) => {
  if (typeof window !== 'undefined') {
    const token = window.localStorage.getItem('marksense_token_v2');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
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

  const mcq1Count = questions.filter((q) => q.type === 'MCQ' && q.marks === 1).length;
  const short2Count = questions.filter((q) => q.type === 'SHORT' && q.marks === 2).length;
  const long4Count = questions.filter((q) => q.type === 'LONG' && q.marks === 4).length;

  if (mcq1Count !== blueprint.requiredCounts.MCQ_1) {
    errors.push(`Requires ${blueprint.requiredCounts.MCQ_1} × 1-mark MCQ questions (selected ${mcq1Count}).`);
  }
  if (short2Count !== blueprint.requiredCounts.SHORT_2) {
    errors.push(`Requires ${blueprint.requiredCounts.SHORT_2} × 2-mark Short Answer questions (selected ${short2Count}).`);
  }
  if (long4Count !== blueprint.requiredCounts.LONG_4) {
    errors.push(`Requires ${blueprint.requiredCounts.LONG_4} × 4-mark Long Answer questions (selected ${long4Count}).`);
  }

  const unapproved = questions.filter((q) => q.status !== 'APPROVED');
  if (unapproved.length > 0) {
    errors.push(`All selected questions must be APPROVED (${unapproved.map((q) => q.id).join(', ')} pending).`);
  }

  const coreTopics = blueprint.coreTopics || blueprint.algebraTopics || [];
  const requiredCorePercent = blueprint.requiredCorePercent ?? blueprint.requiredAlgebraPercent ?? 40;
  const coreLabel = blueprint.coreTopicLabel || 'Core Weight';

  const coreMarks = questions
    .filter((q) => coreTopics.includes(q.topic))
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
    errors
  };
}


export async function fetchEvaluations(params = {}) {
  const res = await apiClient.get('/teacher/evaluations', { params });
  return res.data;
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
  const res = await apiClient.post('/ai/syllabus/extract', formData, {
    headers: { 'Content-Type': 'multipart/form-data' }
  });
  return res.data;
}

export async function generateQuestionsAi(payload) {
  const res = await apiClient.post('/ai/questions/generate', payload);
  return res.data;
}

export async function generateSmartPaperAi(payload) {
  const res = await apiClient.post('/ai/papers/smart-generate', payload);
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
