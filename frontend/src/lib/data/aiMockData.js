// Realistic CBSE Class 10 Mathematics & Science AI Mock Data

export const MOCK_SYLLABUS_DATA = {
  Mathematics: [
    {
      id: 'CH_M1',
      name: '1. Real Numbers',
      topics: ['Euclid’s Division Lemma', 'Fundamental Theorem of Arithmetic', 'Irrational Numbers Proof', 'Decimal Expansions']
    },
    {
      id: 'CH_M2',
      name: '2. Polynomials',
      topics: ['Zeroes of a Polynomial', 'Relationship Between Zeroes and Coefficients', 'Factorisation of Quadratics', 'Division Algorithm']
    },
    {
      id: 'CH_M3',
      name: '3. Pair of Linear Equations',
      topics: ['Graphical Method', 'Substitution Method', 'Elimination Method', 'Cross-Multiplication & Word Problems']
    },
    {
      id: 'CH_M4',
      name: '4. Quadratic Equations',
      topics: ['Factorisation (Splitting Middle Term)', 'Quadratic Formula', 'Nature of Roots (Discriminant)', 'Applied Word Problems']
    },
    {
      id: 'CH_M5',
      name: '5. Arithmetic Progressions',
      topics: ['nth Term of an AP', 'Sum of First n Terms', 'Common Difference Problems', 'Real-Life AP Applications']
    },
    {
      id: 'CH_M6',
      name: '6. Triangles',
      topics: ['Basic Proportionality Theorem (Thales)', 'Criteria for Similarity (AAA, SAS, SSS)', 'Areas of Similar Triangles', 'Pythagoras Theorem']
    },
    {
      id: 'CH_M7',
      name: '7. Coordinate Geometry',
      topics: ['Distance Formula', 'Section Formula', 'Midpoint Formula', 'Area of a Triangle']
    }
  ],
  Science: [
    {
      id: 'CH_S1',
      name: '1. Chemical Reactions and Equations',
      topics: ['Balancing Chemical Equations', 'Combination & Decomposition Reactions', 'Displacement & Double Displacement', 'Oxidation and Reduction (Redox)']
    },
    {
      id: 'CH_S2',
      name: '2. Acids, Bases and Salts',
      topics: ['Chemical Properties of Acids & Bases', 'pH Scale & Importance', 'Common Salt & Bleaching Powder', 'Plaster of Paris & Baking Soda']
    },
    {
      id: 'CH_S3',
      name: '3. Metals and Non-metals',
      topics: ['Physical & Chemical Properties', 'Reactivity Series', 'Ionic Bond Formation', 'Extraction of Metals & Corrosion']
    },
    {
      id: 'CH_S4',
      name: '4. Carbon and Its Compounds',
      topics: ['Covalent Bonding in Carbon', 'Homologous Series', 'Nomenclature of Carbon Compounds', 'Ethanol & Ethanoic Acid']
    },
    {
      id: 'CH_S5',
      name: '5. Life Processes',
      topics: ['Autotrophic & Heterotrophic Nutrition', 'Human Respiratory System', 'Transportation in Humans & Plants', 'Excretion in Humans']
    },
    {
      id: 'CH_S6',
      name: '6. Electricity',
      topics: ['Electric Current & Potential Difference', 'Ohm’s Law & Resistance', 'Series & Parallel Resistors', 'Heating Effect & Electric Power']
    }
  ]
};

export const AI_QUESTION_TEMPLATES = {
  Mathematics: [
    {
      chapter: '4. Quadratic Equations',
      topic: 'Factorisation (Splitting Middle Term)',
      questionType: '2-mark',
      marks: 2,
      difficulty: 'Medium',
      prompt: 'Solve the quadratic equation 2x² - 7x + 3 = 0 by splitting the middle term.',
      answer: 'x = 3 or x = 1/2',
      explanation: 'Find two numbers whose product is 2 × 3 = 6 and sum is -7. The numbers are -6 and -1. Rewrite -7x as -6x - x and factor by grouping.',
      markingScheme: [
        { step: 'Split middle term correctly: 2x² - 6x - x + 3 = 0', marks: 1 },
        { step: 'Factorise (2x - 1)(x - 3) = 0 and find roots x = 3, 1/2', marks: 1 }
      ]
    },
    {
      chapter: '4. Quadratic Equations',
      topic: 'Nature of Roots (Discriminant)',
      questionType: 'MCQ',
      marks: 1,
      difficulty: 'Easy',
      prompt: 'For what value of k does the quadratic equation x² + 4x + k = 0 have equal real roots? (A) 2  (B) 4  (C) -4  (D) 8',
      answer: '(B) 4',
      explanation: 'For equal roots, Discriminant D = b² - 4ac = 0. Here 4² - 4(1)(k) = 0 => 16 = 4k => k = 4.',
      markingScheme: [{ step: 'Correct option (B) 4 selected with D = 0', marks: 1 }]
    },
    {
      chapter: '5. Arithmetic Progressions',
      topic: 'nth Term of an AP',
      questionType: '3-mark',
      marks: 3,
      difficulty: 'Medium',
      prompt: 'Which term of the AP: 3, 8, 13, 18, ... is 78?',
      answer: '16th term',
      explanation: 'Here a = 3, d = 8 - 3 = 5, and a_n = 78. Using a_n = a + (n - 1)d: 78 = 3 + (n - 1)5 => 75 = 5(n - 1) => n - 1 = 15 => n = 16.',
      markingScheme: [
        { step: 'Identify a = 3, d = 5', marks: 1 },
        { step: 'Substitute into a_n = a + (n - 1)d', marks: 1 },
        { step: 'Solve for n = 16', marks: 1 }
      ]
    },
    {
      chapter: '6. Triangles',
      topic: 'Basic Proportionality Theorem (Thales)',
      questionType: '4-mark',
      marks: 4,
      difficulty: 'Hard',
      prompt: 'In △ABC, DE || BC where D lies on AB and E lies on AC. If AD = 3 cm, DB = 6 cm, and AE = 4.5 cm, find AC.',
      answer: 'AC = 13.5 cm',
      explanation: 'By BPT, AD/DB = AE/EC. So 3/6 = 4.5/EC => 1/2 = 4.5/EC => EC = 9 cm. Therefore AC = AE + EC = 4.5 + 9 = 13.5 cm.',
      markingScheme: [
        { step: 'State Basic Proportionality Theorem: AD/DB = AE/EC', marks: 1 },
        { step: 'Substitute values 3/6 = 4.5/EC', marks: 1 },
        { step: 'Calculate EC = 9 cm', marks: 1 },
        { step: 'Find AC = AE + EC = 13.5 cm', marks: 1 }
      ]
    },
    {
      chapter: '7. Coordinate Geometry',
      topic: 'Distance Formula',
      questionType: 'Competency-based',
      marks: 4,
      difficulty: 'Medium',
      prompt: 'A school is located at A(2, 3) and a library at B(6, 6). Find the shortest straight-line distance between them in km (1 unit = 1 km).',
      answer: '5 km',
      explanation: 'Using Distance Formula d = √[(x₂ - x₁)² + (y₂ - y₁)²] = √[(6 - 2)² + (6 - 3)²] = √(16 + 9) = √25 = 5 km.',
      markingScheme: [
        { step: 'Write Distance Formula', marks: 1 },
        { step: 'Substitute coordinates (2,3) and (6,6)', marks: 1 },
        { step: 'Simplify √(16 + 9) = √25', marks: 1 },
        { step: 'Final answer 5 km with unit', marks: 1 }
      ]
    }
  ],
  Science: [
    {
      chapter: '1. Chemical Reactions and Equations',
      topic: 'Balancing Chemical Equations',
      questionType: '2-mark',
      marks: 2,
      difficulty: 'Easy',
      prompt: 'Write the balanced chemical equation for the reaction of iron with steam to form iron(II,III) oxide and hydrogen gas.',
      answer: '3Fe(s) + 4H₂O(g) → Fe₃O₄(s) + 4H₂(g)',
      explanation: 'Iron reacts with steam (H₂O gas) to form Fe₃O₄ and H₂. Balance Fe (3), O (4), and H (8) on both sides.',
      markingScheme: [
        { step: 'Correct reactants and products: Fe + H₂O → Fe₃O₄ + H₂', marks: 1 },
        { step: 'Balanced equation with state symbols: 3Fe(s) + 4H₂O(g) → Fe₃O₄(s) + 4H₂(g)', marks: 1 }
      ]
    },
    {
      chapter: '6. Electricity',
      topic: 'Ohm’s Law & Resistance',
      questionType: '3-mark',
      marks: 3,
      difficulty: 'Medium',
      prompt: 'An electric iron draws a current of 4 A from a 220 V supply. Calculate its resistance and the heat energy produced in 10 seconds.',
      answer: 'R = 55 Ω, Heat = 8800 J',
      explanation: 'By Ohm’s law, R = V / I = 220 / 4 = 55 Ω. Heat H = V × I × t = 220 × 4 × 10 = 8800 J.',
      markingScheme: [
        { step: 'Ohm’s Law R = V/I = 220/4 = 55 Ω', marks: 1.5 },
        { step: 'Joule’s heating H = VIt = 220 × 4 × 10 = 8800 J', marks: 1.5 }
      ]
    },
    {
      chapter: '2. Acids, Bases and Salts',
      topic: 'pH Scale & Importance',
      questionType: 'MCQ',
      marks: 1,
      difficulty: 'Easy',
      prompt: 'A solution turns red litmus blue. Its pH is likely to be: (A) 1  (B) 4  (C) 5  (D) 10',
      answer: '(D) 10',
      explanation: 'Bases turn red litmus blue and have a pH greater than 7. Among the options, only 10 is basic.',
      markingScheme: [{ step: 'Correct option (D) 10', marks: 1 }]
    },
    {
      chapter: '5. Life Processes',
      topic: 'Human Respiratory System',
      questionType: 'Application-based',
      marks: 3,
      difficulty: 'Medium',
      prompt: 'Why do the walls of trachea not collapse when there is less air in it? Explain its significance in breathing.',
      answer: 'Trachea is supported by C-shaped rings of cartilage.',
      explanation: 'The C-shaped cartilaginous rings provide structural support and keep the air passage open even when air pressure drops during exhalation.',
      markingScheme: [
        { step: 'Mention C-shaped rings of cartilage', marks: 1.5 },
        { step: 'Explain they prevent collapse and ensure continuous airflow', marks: 1.5 }
      ]
    }
  ]
};

export const AI_EVALUATION_SAMPLES = [
  {
    id: 'EVAL_1',
    studentId: 'STU_A01',
    studentName: 'Aarav Sharma',
    subject: 'Mathematics',
    topic: 'Factorisation (Splitting Middle Term)',
    maxMarks: 2,
    question: 'Solve the quadratic equation x² - 5x + 6 = 0 by splitting the middle term.',
    studentAnswer: 'x² - 3x - 2x + 6 = 0\nx(x - 3) - 2(x - 3) = 0\n(x - 2)(x - 3) = 0\nSo x = 2 or x = -3.',
    expectedAnswer: 'x = 2 or x = 3',
    teacherScheme: '1 mark for correct middle-term splitting & grouping; 1 mark for both correct roots (x = 2, x = 3).',
    aiBreakdown: [
      { criterion: 'Correct middle-term splitting & factorisation', awarded: 1, max: 1 },
      { criterion: 'Final roots calculation', awarded: 0, max: 1 }
    ],
    suggestedMarks: 1,
    aiFeedback: 'Aarav correctly split the middle term (-3x - 2x) and factored into (x - 2)(x - 3) = 0, but made a sign error when solving x - 3 = 0 (wrote x = -3 instead of x = 3).',
    missingSteps: ['Explicitly show x - 3 = 0 => x = 3'],
    mistakes: ['Sign error on final root: wrote x = -3 instead of x = 3'],
    teacherAwardedMarks: null,
    finalized: false
  },
  {
    id: 'EVAL_2',
    studentId: 'STU_A02',
    studentName: 'Diya Patel',
    subject: 'Science',
    topic: 'Electricity',
    maxMarks: 2,
    question: 'Calculate the resistance of a conductor if a current of 2 A flows through it under a potential difference of 12 V.',
    studentAnswer: 'Using Ohm’s law: V = I × R\nR = V / I = 12 / 2 = 6',
    expectedAnswer: 'R = 6 Ω',
    teacherScheme: '1 mark for Ohm’s law formula (R = V/I); 1 mark for correct calculation with unit (Ω).',
    aiBreakdown: [
      { criterion: 'Correct formula (R = V / I)', awarded: 1, max: 1 },
      { criterion: 'Correct calculation & SI unit (Ω)', awarded: 0.5, max: 1 }
    ],
    suggestedMarks: 1.5,
    aiFeedback: 'Formula and numerical value (6) are correct, but the SI unit (Ω / Ohm) is missing in the final answer.',
    missingSteps: ['Include SI unit Ω (Ohm) in final answer'],
    mistakes: ['Omitted unit Ω'],
    teacherAwardedMarks: null,
    finalized: false
  }
];

export const WEEKLY_REVISION_PLAN = [
  { day: 'Monday', focus: 'Factorisation', activity: 'Revise splitting the middle term + solve 8 basic quadratic equations', duration: '30 mins' },
  { day: 'Tuesday', focus: 'Chemical Reactions', activity: 'Practice balancing 10 redox & displacement equations', duration: '25 mins' },
  { day: 'Wednesday', focus: 'Similarity & Geometry', activity: 'Review BPT (Thales) theorem proof & 4 rider problems', duration: '35 mins' },
  { day: 'Thursday', focus: 'Factorisation', activity: 'Attempt timed 15-min mini-quiz on quadratic roots', duration: '20 mins' },
  { day: 'Friday', focus: 'Electricity', activity: 'Solve 5 series-parallel resistor numericals', duration: '30 mins' },
  { day: 'Saturday', focus: 'Mixed Revision', activity: 'Review Teacher Topic Notes & attempt 1 mock mini-test', duration: '45 mins' }
];
