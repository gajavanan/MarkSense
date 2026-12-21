import { writable } from 'svelte/store';

const STORAGE_KEY = 'marksense_evaluations_v1';
const isBrowser = typeof window !== 'undefined';

export function roundHalf(val) {
  return Math.round(Number(val) * 2) / 2;
}

export function confidenceLabel(score) {
  if (score >= 85) return 'High';
  if (score >= 65) return 'Medium';
  return 'Low';
}

export const INITIAL_EVALUATION_SUBMISSIONS = [
  {
    attempt_id: 'ATT_8801',
    student_id: 'STU_A01',
    student_name: 'Aarav Sharma',
    student_login_id: 'Aara201101',
    batch: 'Batch A',
    paper_id: 'PV_2026_W13',
    paper_title: 'Weekly Assessment W13 — Class 10 Mathematics',
    subject: 'Mathematics',
    status: 'PENDING_AI_EVAL',
    total_awarded: 4.0,
    total_possible: 10.0,
    questions: [
      {
        question_id: 'Q_E01',
        section: 'Section A (MCQ)',
        topic: 'Quadratic Equations',
        type: 'MCQ',
        max_marks: 1.0,
        prompt: 'For what value of k does x^2 + 4x + k = 0 have equal real roots? (A) 2  (B) 4  (C) -4  (D) 8',
        student_answer: '(B) 4',
        answer_key: '(B) 4',
        marking_scheme: ['Correct option (B) 4 selected with D = 0 (1m)'],
        ai_suggested_marks: null,
        ai_confidence: null,
        ai_confidence_label: null,
        ai_step_breakdown: null,
        ai_feedback: null,
        awarded_marks: 1.0,
        teacher_feedback: ''
      },
      {
        question_id: 'Q_E02',
        section: 'Section A (MCQ)',
        topic: 'Arithmetic Progressions',
        type: 'MCQ',
        max_marks: 1.0,
        prompt: 'The common difference of AP: 5, 9, 13, 17, ... is: (A) 3  (B) 4  (C) 5  (D) -4',
        student_answer: '(B) 4',
        answer_key: '(B) 4',
        marking_scheme: ['Correct option (B) 4 (1m)'],
        ai_suggested_marks: null,
        ai_confidence: null,
        ai_confidence_label: null,
        ai_step_breakdown: null,
        ai_feedback: null,
        awarded_marks: 1.0,
        teacher_feedback: ''
      },
      {
        question_id: 'Q_E03',
        section: 'Section B (Short)',
        topic: 'Factorisation',
        type: 'SHORT',
        max_marks: 2.0,
        prompt: 'Solve the quadratic equation x^2 - 5x + 6 = 0 by splitting the middle term.',
        student_answer: 'x^2 - 3x - 2x + 6 = 0\nx(x - 3) - 2(x - 3) = 0\n(x - 2)(x - 3) = 0\nSo x = 2 or x = -3.',
        answer_key: 'x = 2 or x = 3',
        marking_scheme: [
          'Formula / middle-term splitting setup (0.5m)',
          'Correct factorisation by grouping (1m)',
          'Final roots x = 2, x = 3 (0.5m)'
        ],
        ai_suggested_marks: null,
        ai_confidence: null,
        ai_confidence_label: null,
        ai_step_breakdown: null,
        ai_feedback: null,
        awarded_marks: null,
        teacher_feedback: ''
      },
      {
        question_id: 'Q_E04',
        section: 'Section B (Short)',
        topic: 'Similarity & Geometry',
        type: 'SHORT',
        max_marks: 2.0,
        prompt: 'In Triangle ABC, DE || BC. If AD = 3 cm, DB = 6 cm, AE = 4 cm, find EC.',
        student_answer: 'By BPT: AD/DB = AE/EC\n3/6 = 4/EC => EC = 8 cm',
        answer_key: 'EC = 8 cm',
        marking_scheme: [
          'State BPT formula AD/DB = AE/EC (0.5m)',
          'Substitute 3/6 = 4/EC (1m)',
          'Final result EC = 8 cm with unit (0.5m)'
        ],
        ai_suggested_marks: null,
        ai_confidence: null,
        ai_confidence_label: null,
        ai_step_breakdown: null,
        ai_feedback: null,
        awarded_marks: null,
        teacher_feedback: ''
      },
      {
        question_id: 'Q_E05',
        section: 'Section C (Long)',
        topic: 'Electricity',
        type: 'LONG',
        max_marks: 4.0,
        prompt: 'An electric iron draws 4 A from a 220 V supply. Find its resistance and heat produced in 10 s.',
        student_answer: 'Using Ohms law V = IR\nR = V/I = 220/4 = 55\nHeat H = VIt = 220 x 4 x 10 = 8800',
        answer_key: 'R = 55 ohm, H = 8800 J',
        marking_scheme: [
          'State Ohm law & Joule heating formulas (0.5m)',
          'Calculate R = 220/4 = 55 (1.5m)',
          'Calculate H = 220 x 4 x 10 = 8800 (1.5m)',
          'Include SI units ohm and J (0.5m)'
        ],
        ai_suggested_marks: null,
        ai_confidence: null,
        ai_confidence_label: null,
        ai_step_breakdown: null,
        ai_feedback: null,
        awarded_marks: null,
        teacher_feedback: ''
      }
    ]
  },
  {
    attempt_id: 'ATT_8802',
    student_id: 'STU_A29',
    student_name: 'Kavya Narayanan',
    student_login_id: 'Kavy201129',
    batch: 'Batch A',
    paper_id: 'PV_2026_W13',
    paper_title: 'Weekly Assessment W13 — Class 10 Mathematics',
    subject: 'Mathematics',
    status: 'AI_EVALUATED',
    total_awarded: 1.0,
    total_possible: 7.0,
    questions: [
      {
        question_id: 'Q_K01',
        section: 'Section A (MCQ)',
        topic: 'Quadratic Equations',
        type: 'MCQ',
        max_marks: 1.0,
        prompt: 'Discriminant of 2x^2 - 4x + 3 = 0 is: (A) -8  (B) 8  (C) 0  (D) 16',
        student_answer: '(A) -8',
        answer_key: '(A) -8',
        marking_scheme: ['Correct option (A) -8 (1m)'],
        ai_suggested_marks: 1.0,
        ai_confidence: 96,
        ai_confidence_label: 'High',
        ai_step_breakdown: [
          {
            step_label: 'Correct option (A) -8',
            max_step_marks: 1.0,
            awarded_step_marks: 1.0,
            earned: true,
            note: 'Matches locked answer key.'
          }
        ],
        ai_feedback: 'Exact objective match.',
        awarded_marks: 1.0,
        teacher_feedback: ''
      },
      {
        question_id: 'Q_K02',
        section: 'Section B (Short)',
        topic: 'Factorisation',
        type: 'SHORT',
        max_marks: 2.0,
        prompt: 'Factorise x^2 - 7x + 12 = 0.',
        student_answer: 'x^2 - 4x - 3x + 12 = 0\n(x - 4)(x - 3) = 0',
        answer_key: 'x = 3 or x = 4',
        marking_scheme: [
          'Split middle term -4x - 3x (0.5m)',
          'Factor into (x - 4)(x - 3) = 0 (1m)',
          'State final roots x = 3, 4 (0.5m)'
        ],
        ai_suggested_marks: 1.5,
        ai_confidence: 88,
        ai_confidence_label: 'High',
        ai_step_breakdown: [
          {
            step_label: 'Split middle term -4x - 3x',
            max_step_marks: 0.5,
            awarded_step_marks: 0.5,
            earned: true,
            note: 'Correct middle-term split.'
          },
          {
            step_label: 'Factor into (x - 4)(x - 3) = 0',
            max_step_marks: 1.0,
            awarded_step_marks: 1.0,
            earned: true,
            note: 'Accurate grouping and factors.'
          },
          {
            step_label: 'State final roots x = 3, 4',
            max_step_marks: 0.5,
            awarded_step_marks: 0.0,
            earned: false,
            note: 'Stopped at factors; final roots missing.'
          }
        ],
        ai_feedback: 'Correct factorisation; deduct 0.5m for not stating x = 3, x = 4.',
        awarded_marks: null,
        teacher_feedback: ''
      },
      {
        question_id: 'Q_K03',
        section: 'Section C (Long)',
        topic: 'Arithmetic Progressions',
        type: 'LONG',
        max_marks: 4.0,
        prompt: 'Find the sum of first 20 terms of AP: 2, 7, 12, ...',
        student_answer: 'a = 2, d = 5\nS_n = n/2 [2a + (n-1)d]\nS_20 = 10 [4 + 95]',
        answer_key: '990',
        marking_scheme: [
          'Identify a = 2, d = 5 and write S_n formula (1m)',
          'Substitute n = 20 correctly (1.5m)',
          'Simplify 10 x 99 = 990 (1.5m)'
        ],
        ai_suggested_marks: 2.5,
        ai_confidence: 62,
        ai_confidence_label: 'Low',
        ai_step_breakdown: [
          {
            step_label: 'Identify a = 2, d = 5 and write S_n formula',
            max_step_marks: 1.0,
            awarded_step_marks: 1.0,
            earned: true,
            note: 'Formula and variables identified correctly.'
          },
          {
            step_label: 'Substitute n = 20 correctly',
            max_step_marks: 1.5,
            awarded_step_marks: 1.5,
            earned: true,
            note: 'Correct substitution S_20 = 10[4 + 95].'
          },
          {
            step_label: 'Simplify 10 x 99 = 990',
            max_step_marks: 1.5,
            awarded_step_marks: 0.0,
            earned: false,
            note: 'Final arithmetic step left unfinished.'
          }
        ],
        ai_feedback: 'Setup and substitution earn 2.5/4; final multiplication missing.',
        awarded_marks: null,
        teacher_feedback: ''
      }
    ]
  },
  {
    attempt_id: 'ATT_8803',
    student_id: 'STU_B01',
    student_name: 'Diya Menon',
    student_login_id: 'Diya201201',
    batch: 'Batch B',
    paper_id: 'PV_2026_W12_SCI',
    paper_title: 'Weekly Assessment W12 — Class 10 Science',
    subject: 'Science',
    status: 'UPDATED_FINALIZED',
    total_awarded: 5.5,
    total_possible: 6.0,
    questions: [
      {
        question_id: 'Q_D01',
        section: 'Section B (Short)',
        topic: 'Chemical Reactions & Equations',
        type: 'SHORT',
        max_marks: 2.0,
        prompt: 'Balance: Fe + H2O -> Fe3O4 + H2',
        student_answer: '3Fe + 4H2O -> Fe3O4 + 4H2',
        answer_key: '3Fe(s) + 4H2O(g) -> Fe3O4(s) + 4H2(g)',
        marking_scheme: [
          'Correct balanced coefficients (1.5m)',
          'State symbols (s), (g) (0.5m)'
        ],
        ai_suggested_marks: 1.5,
        ai_confidence: 92,
        ai_confidence_label: 'High',
        ai_step_breakdown: [
          {
            step_label: 'Correct balanced coefficients',
            max_step_marks: 1.5,
            awarded_step_marks: 1.5,
            earned: true,
            note: 'All atoms balanced accurately.'
          },
          {
            step_label: 'State symbols (s), (g)',
            max_step_marks: 0.5,
            awarded_step_marks: 0.0,
            earned: false,
            note: 'Missing physical state symbols (-0.5m).'
          }
        ],
        ai_feedback: 'Well balanced; missing state symbols.',
        awarded_marks: 1.5,
        teacher_feedback: 'Good work! Remember (s)/(g) state symbols in board exams.'
      },
      {
        question_id: 'Q_D02',
        section: 'Section C (Long)',
        topic: 'Electricity',
        type: 'LONG',
        max_marks: 4.0,
        prompt: 'State Ohm law and find equivalent resistance of 6 ohm and 3 ohm in parallel.',
        student_answer: 'V is proportional to I at constant temperature.\n1/Rp = 1/6 + 1/3 = 1/2 => Rp = 2 ohm.',
        answer_key: 'Rp = 2 ohm',
        marking_scheme: [
          'Statement of Ohm law (1.5m)',
          'Parallel formula & substitution (1.5m)',
          'Final result 2 ohm with unit (1m)'
        ],
        ai_suggested_marks: 4.0,
        ai_confidence: 95,
        ai_confidence_label: 'High',
        ai_step_breakdown: [
          {
            step_label: 'Statement of Ohm law',
            max_step_marks: 1.5,
            awarded_step_marks: 1.5,
            earned: true,
            note: 'Accurate statement including constant temperature.'
          },
          {
            step_label: 'Parallel formula & substitution',
            max_step_marks: 1.5,
            awarded_step_marks: 1.5,
            earned: true,
            note: 'Correct reciprocal addition.'
          },
          {
            step_label: 'Final result 2 ohm with unit',
            max_step_marks: 1.0,
            awarded_step_marks: 1.0,
            earned: true,
            note: 'Correct value with SI unit.'
          }
        ],
        ai_feedback: 'Full marks deserved.',
        awarded_marks: 4.0,
        teacher_feedback: 'Excellent clear presentation.'
      }
    ]
  },
  {
    attempt_id: 'ATT_8804',
    student_id: 'STU_A04',
    student_name: 'Rohan Verma',
    student_login_id: 'Roha201104',
    batch: 'Batch A',
    paper_id: 'PV_2026_W12_SCI',
    paper_title: 'Weekly Assessment W12 — Class 10 Science',
    subject: 'Science',
    status: 'PENDING_AI_EVAL',
    total_awarded: 0.0,
    total_possible: 4.0,
    questions: [
      {
        question_id: 'Q_R01',
        section: 'Section B (Short)',
        topic: 'Acids, Bases and Salts',
        type: 'SHORT',
        max_marks: 2.0,
        prompt: 'Why should curd and sour substances not be kept in brass and copper vessels?',
        student_answer: 'Curd contains acid which reacts with metal to form toxic salts.',
        answer_key: 'Acids react with brass/copper to form toxic compounds that spoil food.',
        marking_scheme: [
          'Identify acid-metal reaction (1m)',
          'Mention formation of toxic/harmful salts (1m)'
        ],
        ai_suggested_marks: null,
        ai_confidence: null,
        ai_confidence_label: null,
        ai_step_breakdown: null,
        ai_feedback: null,
        awarded_marks: null,
        teacher_feedback: ''
      },
      {
        question_id: 'Q_R02',
        section: 'Section B (Short)',
        topic: 'Chemical Reactions & Equations',
        type: 'SHORT',
        max_marks: 2.0,
        prompt: 'What is a redox reaction? Give one example.',
        student_answer: 'Oxidation and reduction happen together. Example: CuO + H2 -> Cu + H2O',
        answer_key: 'Simultaneous oxidation & reduction; e.g. CuO + H2 -> Cu + H2O',
        marking_scheme: [
          'Define simultaneous oxidation and reduction (1m)',
          'Valid balanced example (1m)'
        ],
        ai_suggested_marks: null,
        ai_confidence: null,
        ai_confidence_label: null,
        ai_step_breakdown: null,
        ai_feedback: null,
        awarded_marks: null,
        teacher_feedback: ''
      }
    ]
  }
];

function loadInitial() {
  if (isBrowser) {
    try {
      const raw = window.localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (Array.isArray(parsed) && parsed.length > 0) return parsed;
      }
    } catch {
      // ignore storage errors
    }
  }
  return structuredClone(INITIAL_EVALUATION_SUBMISSIONS);
}

export const evaluationStore = writable(loadInitial());

if (isBrowser) {
  evaluationStore.subscribe((val) => {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(val));
    } catch {
      // ignore
    }
  });
}

/**
 * Deterministic client-side fallback matching backend/app/ai_evaluator.py
 * Strictly awards 0.5-mark CBSE step increments and never finalizes official marks.
 */
export function runLocalAiEvaluation(question) {
  const maxM = roundHalf(question.max_marks || 1);
  const ans = (question.student_answer || '').trim();
  const key = (question.answer_key || '').trim();
  const scheme = Array.isArray(question.marking_scheme) ? question.marking_scheme : [];

  if (!ans) {
    return {
      ai_suggested_marks: 0,
      ai_confidence: 96,
      ai_confidence_label: 'High',
      ai_step_breakdown: [{ step_label: 'Response', max_step_marks: maxM, awarded_step_marks: 0, earned: false, note: 'Blank answer submitted.' }],
      ai_feedback: 'Blank submission detected. Award 0 marks.'
    };
  }

  if (question.type === 'MCQ') {
    const ok = ans.toLowerCase() === key.toLowerCase();
    const awarded = ok ? maxM : 0;
    return {
      ai_suggested_marks: awarded,
      ai_confidence: 95,
      ai_confidence_label: 'High',
      ai_step_breakdown: [
        {
          step_label: scheme[0] || 'Objective option match',
          max_step_marks: maxM,
          awarded_step_marks: awarded,
          earned: ok,
          note: ok ? 'Matches locked answer key.' : `Expected ${key}.`
        }
      ],
      ai_feedback: ok ? 'Correct MCQ option.' : 'Incorrect MCQ selection.'
    };
  }

  // Parse step marks from scheme strings like "... (0.5m)"
  const steps = scheme.length > 0
    ? scheme.map((s) => {
        const match = String(s).match(/\((\d+(?:\.\d+)?)\s*m\)/i);
        return { label: String(s), marks: match ? roundHalf(Number(match[1])) : roundHalf(maxM / scheme.length) };
      })
    : [
        { label: 'Formula / concept setup', marks: 0.5 },
        { label: 'Substitution & working', marks: roundHalf(Math.max(0.5, maxM - 1)) },
        { label: 'Final result & units', marks: 0.5 }
      ];

  const keyNums = key.match(/-?\d+(?:\.\d+)?/g) || [];
  const stuNums = ans.match(/-?\d+(?:\.\d+)?/g) || [];
  const hasUnit = /\b(cm|m|km|ohm|v|a|j|w|s)\b|[Ω°]/i.test(ans);
  const keyNeedsUnit = /\b(cm|m|km|ohm|v|a|j|w|s)\b|[Ω°]/i.test(key);
  const hasEq = /=|->|=>|\+|\-|\*|\//.test(ans);

  let total = 0;
  const missing = [];
  const breakdown = steps.map((st, idx) => {
    const isLast = idx === steps.length - 1;
    let awarded = st.marks;
    let note = 'Step criteria satisfied.';

    if (isLast) {
      const exactMatch = key && ans.toLowerCase().includes(key.toLowerCase());
      const allNums = keyNums.length > 0 && keyNums.every((n) => stuNums.includes(n));
      if (exactMatch || (allNums && (!keyNeedsUnit || hasUnit))) {
        awarded = st.marks;
        note = 'Correct final answer and units.';
      } else if (allNums && keyNeedsUnit && !hasUnit) {
        awarded = Math.max(0, roundHalf(st.marks - 0.5));
        note = 'Numeric value right; missing final SI unit (-0.5m).';
        missing.push('missing final unit');
      } else if (keyNums.some((n) => stuNums.includes(n))) {
        awarded = st.marks >= 1 ? 0.5 : 0;
        note = 'Sign or final calculation error detected.';
        missing.push('sign / calculation error');
      } else {
        awarded = 0;
        note = 'Final step missing or incorrect.';
        missing.push('final answer');
      }
    } else if (!hasEq && ans.length < 18) {
      awarded = Math.max(0, roundHalf(st.marks * 0.5));
      note = 'Partial concept shown; show clearer formula/steps.';
      missing.push('incomplete working');
    }

    awarded = Math.max(0, Math.min(st.marks, roundHalf(awarded)));
    total = roundHalf(total + awarded);
    return {
      step_label: st.label,
      max_step_marks: st.marks,
      awarded_step_marks: awarded,
      earned: awarded >= st.marks,
      note
    };
  });

  const conf = missing.length === 0 ? 94 : missing.length === 1 ? 82 : 62;
  return {
    ai_suggested_marks: Math.min(maxM, roundHalf(total)),
    ai_confidence: conf,
    ai_confidence_label: confidenceLabel(conf),
    ai_step_breakdown: breakdown,
    ai_feedback: missing.length
      ? `Suggested ${total}/${maxM} with 0.5m CBSE step credit. Note: ${missing.join(', ')}.`
      : `All marking scheme steps met (${total}/${maxM}).`
  };
}
