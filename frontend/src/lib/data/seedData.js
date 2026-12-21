// Deterministic CBSE Class 10 Mathematics & Science Tuition Centre Dataset
// Scope: Strictly CBSE Class 10 Mathematics and Science ONLY.

function createRng(seed) {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

export const TEACHERS = [
  {
    id: 'tch_01',
    name: 'Meera Nair',
    role: 'TEACHER',
    board: 'CBSE',
    classLevel: 'Class 10',
    subject: 'Mathematics',
    batch: 'Batch A & Batch B',
    questionBankAccess: true
  },
  {
    id: 'tch_02',
    name: 'Raghavendra Iyer',
    role: 'TEACHER',
    board: 'CBSE',
    classLevel: 'Class 10',
    subject: 'Science',
    batch: 'Batch A & Batch B',
    questionBankAccess: true
  },
  {
    id: 'tch_03',
    name: 'Ananya Krishnan',
    role: 'TEACHER',
    board: 'CBSE',
    classLevel: 'Class 10',
    subject: 'Mathematics & Science',
    batch: 'Batch A & Batch B',
    questionBankAccess: true
  }
];

export const MATH_TOPICS = [
  { subject: 'Mathematics', chapter: 'Real Numbers', topic: 'Euclid & Fundamental Theorem', count: 13 },
  { subject: 'Mathematics', chapter: 'Polynomials', topic: 'Factorisation', count: 16 },
  { subject: 'Mathematics', chapter: 'Pair of Linear Equations', topic: 'Pair of Linear Equations', count: 13 },
  { subject: 'Mathematics', chapter: 'Quadratic Equations', topic: 'Discriminant & Roots', count: 14 },
  { subject: 'Mathematics', chapter: 'Arithmetic Progressions', topic: 'Arithmetic Progressions', count: 13 },
  { subject: 'Mathematics', chapter: 'Triangles', topic: 'Similarity & Geometry', count: 14 },
  { subject: 'Mathematics', chapter: 'Coordinate Geometry', topic: 'Coordinate Geometry', count: 13 },
  { subject: 'Mathematics', chapter: 'Introduction to Trigonometry', topic: 'Trigonometric Identities', count: 14 },
  { subject: 'Mathematics', chapter: 'Circles', topic: 'Circles', count: 12 },
  { subject: 'Mathematics', chapter: 'Surface Areas & Volumes', topic: 'Surface Areas & Volumes', count: 12 },
  { subject: 'Mathematics', chapter: 'Statistics', topic: 'Statistics', count: 13 },
  { subject: 'Mathematics', chapter: 'Probability', topic: 'Probability', count: 13 }
];

export const SCIENCE_TOPICS = [
  { subject: 'Science', chapter: 'Chemical Reactions & Equations', topic: 'Chemical Reactions & Equations', count: 14 },
  { subject: 'Science', chapter: 'Acids, Bases & Salts', topic: 'Acids, Bases & Salts', count: 12 },
  { subject: 'Science', chapter: 'Metals & Non-Metals', topic: 'Metals & Non-Metals', count: 12 },
  { subject: 'Science', chapter: 'Carbon & Its Compounds', topic: 'Carbon & Its Compounds', count: 13 },
  { subject: 'Science', chapter: 'Life Processes', topic: 'Life Processes', count: 13 },
  { subject: 'Science', chapter: 'Control & Coordination', topic: 'Control & Coordination', count: 12 },
  { subject: 'Science', chapter: 'How Do Organisms Reproduce?', topic: 'Reproduction', count: 12 },
  { subject: 'Science', chapter: 'Heredity', topic: 'Heredity', count: 12 },
  { subject: 'Science', chapter: 'Light – Reflection & Refraction', topic: 'Light – Reflection & Refraction', count: 13 },
  { subject: 'Science', chapter: 'Electricity', topic: 'Electricity', count: 14 },
  { subject: 'Science', chapter: 'Magnetic Effects of Electric Current', topic: 'Magnetic Effects of Electric Current', count: 12 },
  { subject: 'Science', chapter: 'Our Environment', topic: 'Our Environment', count: 11 }
];

export const ALL_TOPICS = [...MATH_TOPICS, ...SCIENCE_TOPICS];

// Curated authentic CBSE Class 10 question blueprints per topic (MCQ 1m, SHORT 2m, LONG 4m)
const TOPIC_TEMPLATES = {
  'Euclid & Fundamental Theorem': [
    {
      type: 'MCQ', marks: 1, difficulty: 'Easy',
      build: (v) => {
        const a = 12 + v * 6;
        const b = 18 + v * 6;
        const g = (x, y) => (y === 0 ? x : g(y, x % y));
        const hcf = g(a, b);
        return {
          prompt: `Using the Fundamental Theorem of Arithmetic, find the HCF of ${a} and ${b}.`,
          options: [`${hcf}`, `${hcf * 2}`, `${a * b}`, `${hcf + 3}`],
          answerKey: `${hcf}`,
          markingScheme: [{ step: `Correct prime factorisation and HCF = ${hcf}`, marks: 1 }]
        };
      }
    },
    {
      type: 'SHORT', marks: 2, difficulty: 'Medium',
      build: (v) => {
        const k = 2 + v;
        const a = 6 * k;
        const b = 15 * k;
        return {
          prompt: `Given that HCF(${a}, ${b}) = ${3 * k}, find LCM(${a}, ${b}) using prime factorisation.`,
          options: [],
          answerKey: `LCM = (${a} × ${b}) / ${3 * k} = ${30 * k}.`,
          markingScheme: [
            { step: 'State relation HCF × LCM = Product of two numbers', marks: 1 },
            { step: `Substitute values and compute LCM = ${30 * k}`, marks: 1 }
          ]
        };
      }
    },
    {
      type: 'LONG', marks: 4, difficulty: 'Hard',
      build: (v) => {
        const p = [2, 3, 5, 7, 11][v % 5];
        return {
          prompt: `Prove that √${p} is an irrational number. Hence show that ${v + 3} + 2√${p} is also irrational.`,
          options: [],
          answerKey: `Assume √${p} = a/b in lowest terms; derive contradiction that ${p} divides both a and b.`,
          markingScheme: [
            { step: `Assume √${p} = a/b with gcd(a, b) = 1`, marks: 1 },
            { step: `Show ${p} divides a² and hence divides a`, marks: 1 },
            { step: `Substitute a = ${p}c to show ${p} divides b (contradiction)`, marks: 1 },
            { step: `Conclude √${p} and ${v + 3} + 2√${p} are irrational`, marks: 1 }
          ]
        };
      }
    }
  ],
  Factorisation: [
    {
      type: 'MCQ', marks: 1, difficulty: 'Easy',
      build: (v) => {
        const r1 = 1 + (v % 4);
        const r2 = r1 + 2;
        const sum = r1 + r2;
        const prod = r1 * r2;
        return {
          prompt: `Find the zeroes of the quadratic polynomial x² - ${sum}x + ${prod}.`,
          options: [`${r1} and ${r2}`, `-${r1} and -${r2}`, `${r1} and -${r2}`, `${sum} and ${prod}`],
          answerKey: `${r1} and ${r2}`,
          markingScheme: [{ step: `Factorise as (x - ${r1})(x - ${r2}) = 0 giving ${r1}, ${r2}`, marks: 1 }]
        };
      }
    },
    {
      type: 'SHORT', marks: 2, difficulty: 'Medium',
      build: (v) => {
        const r1 = 2 + (v % 3);
        const r2 = r1 + 1;
        return {
          prompt: `Factorise 2x² - ${2 * r1 + r2}x + ${r1 * r2} by splitting the middle term and verify the sum of zeroes.`,
          options: [],
          answerKey: `(2x - ${r2})(x - ${r1}) = 0 => zeroes ${r2}/2 and ${r1}.`,
          markingScheme: [
            { step: 'Split middle term accurately into two factors', marks: 1 },
            { step: 'Find both zeroes and verify -b/a = sum of zeroes', marks: 1 }
          ]
        };
      }
    },
    {
      type: 'LONG', marks: 4, difficulty: 'Hard',
      build: (v) => {
        const speedInc = 5 + (v % 3) * 5;
        const dist = 360;
        return {
          prompt: `A train travels ${dist} km at a uniform speed. If the speed had been ${speedInc} km/h more, it would have taken 1 hour less for the same journey. Form a quadratic equation and solve by factorisation.`,
          options: [],
          answerKey: `Form ${dist}/x - ${dist}/(x + ${speedInc}) = 1; factorise quadratic to find positive root x.`,
          markingScheme: [
            { step: 'Define variable x and write time expressions', marks: 1 },
            { step: 'Form standard quadratic equation x² + bx - c = 0', marks: 1 },
            { step: 'Factorise by splitting middle term', marks: 1 },
            { step: 'Reject negative speed and state valid answer', marks: 1 }
          ]
        };
      }
    }
  ],
  'Pair of Linear Equations': [
    {
      type: 'MCQ', marks: 1, difficulty: 'Easy',
      build: (v) => {
        const k = 2 + v;
        return {
          prompt: `For what value of k will the pair ${k}x + 3y = 7 and ${2 * k}x + 6y = 14 have infinitely many solutions?`,
          options: ['All non-zero real k (coincident)', 'k = 0 only', 'No value of k', 'k = 1 only'],
          answerKey: 'All non-zero real k (coincident)',
          markingScheme: [{ step: 'Check a1/a2 = b1/b2 = c1/c2 = 1/2', marks: 1 }]
        };
      }
    },
    {
      type: 'SHORT', marks: 2, difficulty: 'Medium',
      build: (v) => {
        const x = 3 + (v % 4);
        const y = 2 + (v % 3);
        return {
          prompt: `Solve by substitution: x + y = ${x + y} and 2x - y = ${2 * x - y}.`,
          options: [],
          answerKey: `x = ${x}, y = ${y}.`,
          markingScheme: [
            { step: `Express y = ${x + y} - x and substitute into second equation`, marks: 1 },
            { step: `Solve for x = ${x} and back-substitute for y = ${y}`, marks: 1 }
          ]
        };
      }
    },
    {
      type: 'LONG', marks: 4, difficulty: 'Hard',
      build: (v) => {
        const fixed = 40 + v * 10;
        const perKm = 8 + (v % 3);
        return {
          prompt: `A taxi charges a fixed fee plus a charge per km. For a 10 km ride the fare is ₹${fixed + 10 * perKm} and for 15 km it is ₹${fixed + 15 * perKm}. Find the fixed charge and rate per km.`,
          options: [],
          answerKey: `Fixed charge = ₹${fixed}, rate per km = ₹${perKm}.`,
          markingScheme: [
            { step: 'Form two linear equations in x (fixed) and y (per km)', marks: 1 },
            { step: 'Eliminate x to solve for y', marks: 1.5 },
            { step: 'Substitute y to find x and state units clearly', marks: 1.5 }
          ]
        };
      }
    }
  ],
  'Discriminant & Roots': [
    {
      type: 'MCQ', marks: 1, difficulty: 'Easy',
      build: (v) => {
        const b = 4 + 2 * (v % 4);
        const k = (b * b) / 4;
        return {
          prompt: `For what value of k does x² + ${b}x + k = 0 have real and equal roots?`,
          options: [`${k}`, `${k / 2}`, `${b}`, `${b * 2}`],
          answerKey: `${k}`,
          markingScheme: [{ step: `Set D = b² - 4ac = 0 => ${b}² - 4k = 0 => k = ${k}`, marks: 1 }]
        };
      }
    },
    {
      type: 'SHORT', marks: 2, difficulty: 'Medium',
      build: (v) => {
        const a = 2 + (v % 2);
        const b = 4 + v;
        const c = 3 + v;
        const d = b * b - 4 * a * c;
        return {
          prompt: `Find the discriminant of ${a}x² - ${b}x + ${c} = 0 and state the nature of its roots.`,
          options: [],
          answerKey: `D = ${d}. ${d > 0 ? 'Two distinct real roots' : d === 0 ? 'Real and equal roots' : 'No real roots'}.`,
          markingScheme: [
            { step: `Calculate D = (-${b})² - 4(${a})(${c}) = ${d}`, marks: 1 },
            { step: 'Correctly classify nature of roots from sign of D', marks: 1 }
          ]
        };
      }
    },
    {
      type: 'LONG', marks: 4, difficulty: 'Hard',
      build: (v) => {
        const diff = 3 + (v % 3);
        return {
          prompt: `The altitude of a right triangle is ${diff} cm less than its base. If the hypotenuse is 13 cm, use the quadratic formula to find the other two sides.`,
          options: [],
          answerKey: `x² + (x - ${diff})² = 169; solve using discriminant D = b² - 4ac.`,
          markingScheme: [
            { step: 'Apply Pythagoras theorem to form quadratic equation', marks: 1 },
            { step: 'Simplify to standard form ax² + bx + c = 0', marks: 1 },
            { step: 'Compute discriminant D and apply quadratic formula', marks: 1 },
            { step: 'State positive base and altitude in cm', marks: 1 }
          ]
        };
      }
    }
  ],
  'Arithmetic Progressions': [
    {
      type: 'MCQ', marks: 1, difficulty: 'Easy',
      build: (v) => {
        const a = 3 + v;
        const d = 4 + (v % 3);
        const n = 10;
        const term = a + (n - 1) * d;
        return {
          prompt: `Find the ${n}th term of the AP: ${a}, ${a + d}, ${a + 2 * d}, ...`,
          options: [`${term}`, `${term - d}`, `${term + d}`, `${a + n * d}`],
          answerKey: `${term}`,
          markingScheme: [{ step: `a_n = ${a} + 9(${d}) = ${term}`, marks: 1 }]
        };
      }
    },
    {
      type: 'SHORT', marks: 2, difficulty: 'Medium',
      build: (v) => {
        const a = 5 + v;
        const d = 3;
        const n = 12;
        const sum = (n / 2) * (2 * a + (n - 1) * d);
        return {
          prompt: `Find the sum of the first ${n} terms of the AP ${a}, ${a + d}, ${a + 2 * d}, ...`,
          options: [],
          answerKey: `S_${n} = ${sum}.`,
          markingScheme: [
            { step: 'Write formula S_n = (n/2)[2a + (n - 1)d]', marks: 1 },
            { step: `Substitute a=${a}, d=${d}, n=${n} to get ${sum}`, marks: 1 }
          ]
        };
      }
    },
    {
      type: 'LONG', marks: 4, difficulty: 'Hard',
      build: (v) => {
        const first = 200 + v * 50;
        const inc = 25;
        return {
          prompt: `A student saves ₹${first} in the first week and increases weekly savings by ₹${inc}. In how many weeks will total savings reach ₹${10 * first + 45 * inc}?`,
          options: [],
          answerKey: `10 weeks using S_n = (n/2)[2a + (n - 1)d].`,
          markingScheme: [
            { step: 'Identify a, d, and S_n correctly', marks: 1 },
            { step: 'Form quadratic equation in n', marks: 1 },
            { step: 'Solve for n and discard invalid root', marks: 2 }
          ]
        };
      }
    }
  ],
  'Similarity & Geometry': [
    {
      type: 'MCQ', marks: 1, difficulty: 'Easy',
      build: (v) => {
        const r1 = 2 + (v % 3);
        const r2 = r1 + 1;
        return {
          prompt: `If ΔABC ~ ΔDEF and AB/DE = ${r1}/${r2}, find the ratio of area(ΔABC) to area(ΔDEF).`,
          options: [`${r1 * r1}:${r2 * r2}`, `${r1}:${r2}`, `${r2 * r2}:${r1 * r1}`, `${r1 * 2}:${r2 * 2}`],
          answerKey: `${r1 * r1}:${r2 * r2}`,
          markingScheme: [{ step: `Ratio of areas equals square of ratio of sides: (${r1}/${r2})²`, marks: 1 }]
        };
      }
    },
    {
      type: 'SHORT', marks: 2, difficulty: 'Easy',
      build: (v) => {
        const ad = 1.5 + (v % 3) * 0.5;
        const db = ad * 2;
        const ae = 1 + (v % 2);
        return {
          prompt: `In ΔABC, DE || BC. If AD = ${ad} cm, DB = ${db} cm and AE = ${ae} cm, find EC.`,
          options: [],
          answerKey: `EC = ${ae * 2} cm by Basic Proportionality Theorem.`,
          markingScheme: [
            { step: 'State BPT: AD/DB = AE/EC since DE || BC', marks: 1 },
            { step: `Compute EC = ${ae * 2} cm`, marks: 1 }
          ]
        };
      }
    },
    {
      type: 'LONG', marks: 4, difficulty: 'Hard',
      build: () => ({
        prompt: `State and prove the Basic Proportionality Theorem (Thales Theorem) for a line drawn parallel to one side of a triangle.`,
        options: [],
        answerKey: 'Prove AD/DB = AE/EC using areas of triangles on same base and between same parallels.',
        markingScheme: [
          { step: 'Clear statement, Given, To Prove, and neat Construction', marks: 1 },
          { step: 'Compute area(ΔADE)/area(ΔBDE) = AD/DB', marks: 1 },
          { step: 'Compute area(ΔADE)/area(ΔCDE) = AE/EC', marks: 1 },
          { step: 'Equate areas of ΔBDE and ΔCDE and conclude', marks: 1 }
        ]
      })
    }
  ],
  'Coordinate Geometry': [
    {
      type: 'MCQ', marks: 1, difficulty: 'Easy',
      build: (v) => {
        const x = 3 + (v % 2);
        const y = 4 + (v % 2);
        return {
          prompt: `Find the distance of point P(${x}, ${y}) from the origin (0, 0).`,
          options: [`√${x * x + y * y}`, `${x + y}`, `${x * y}`, `√${x + y}`],
          answerKey: `√${x * x + y * y}`,
          markingScheme: [{ step: `d = √(${x}² + ${y}²) = √${x * x + y * y}`, marks: 1 }]
        };
      }
    },
    {
      type: 'SHORT', marks: 2, difficulty: 'Medium',
      build: (v) => {
        const x1 = 2 + v;
        const y1 = 3;
        const x2 = x1 + 4;
        const y2 = 9;
        return {
          prompt: `Find the coordinates of the midpoint of the line segment joining A(${x1}, ${y1}) and B(${x2}, ${y2}).`,
          options: [],
          answerKey: `(${(x1 + x2) / 2}, ${(y1 + y2) / 2}).`,
          markingScheme: [
            { step: 'Write midpoint formula ((x1+x2)/2, (y1+y2)/2)', marks: 1 },
            { step: `Substitute values to obtain (${(x1 + x2) / 2}, ${(y1 + y2) / 2})`, marks: 1 }
          ]
        };
      }
    },
    {
      type: 'LONG', marks: 4, difficulty: 'Hard',
      build: (v) => ({
        prompt: `Find the ratio in which the y-axis divides the line segment joining A(${4 + v}, -6) and B(-${2 + v}, 8). Also find the point of intersection.`,
        options: [],
        answerKey: `Set x-coordinate = 0 in section formula to find ratio k:1 and y-coordinate.`,
        markingScheme: [
          { step: 'Assume ratio k:1 and note x = 0 on y-axis', marks: 1 },
          { step: 'Apply section formula for x-coordinate and solve for k', marks: 1.5 },
          { step: 'Substitute k to compute y-coordinate of intersection', marks: 1.5 }
        ]
      })
    }
  ],
  'Trigonometric Identities': [
    {
      type: 'MCQ', marks: 1, difficulty: 'Easy',
      build: (v) => {
        const k = 4 + v;
        return {
          prompt: `Evaluate ${k} sec² A - ${k} tan² A for any acute angle A.`,
          options: [`${k}`, '1', '0', `${k * 2}`],
          answerKey: `${k}`,
          markingScheme: [{ step: `Factor ${k}(sec² A - tan² A) = ${k}(1) = ${k}`, marks: 1 }]
        };
      }
    },
    {
      type: 'SHORT', marks: 2, difficulty: 'Medium',
      build: (v) => ({
        prompt: `If sin θ = 3/5 (acute angle θ), find the value of cos θ + tan θ.`,
        options: [],
        answerKey: `cos θ = 4/5, tan θ = 3/4; sum = 31/20.`,
        markingScheme: [
          { step: 'Use sin²θ + cos²θ = 1 to get cos θ = 4/5', marks: 1 },
          { step: 'Compute tan θ = 3/4 and add 4/5 + 3/4 = 31/20', marks: 1 }
        ]
      })
    },
    {
      type: 'LONG', marks: 4, difficulty: 'Hard',
      build: (v) => ({
        prompt: v % 2 === 0
          ? `Prove that (sin A + cosec A)² + (cos A + sec A)² = 7 + tan² A + cot² A.`
          : `Prove that (1 + tan² A) / (1 + cot² A) = ((1 - tan A) / (1 - cot A))² = tan² A.`,
        options: [],
        answerKey: 'Expand and apply Pythagorean identities sin²A+cos²A=1, 1+tan²A=sec²A, 1+cot²A=cosec²A.',
        markingScheme: [
          { step: 'Correct algebraic expansion / trigonometric conversion', marks: 1 },
          { step: 'Apply sin²A + cos²A = 1 and reciprocal identities', marks: 1.5 },
          { step: 'Substitute sec²A = 1 + tan²A and cosec²A = 1 + cot²A to match RHS', marks: 1.5 }
        ]
      })
    }
  ],
  Circles: [
    {
      type: 'MCQ', marks: 1, difficulty: 'Easy',
      build: (v) => {
        const r = 5 + (v % 2) * 3;
        const d = r === 5 ? 13 : 17;
        const t = r === 5 ? 12 : 15;
        return {
          prompt: `From a point Q, the distance to centre O is ${d} cm and the radius is ${r} cm. Find the tangent length PQ.`,
          options: [`${t} cm`, `${d - r} cm`, `${r} cm`, `${d + r} cm`],
          answerKey: `${t} cm`,
          markingScheme: [{ step: `Use PQ = √(${d}² - ${r}²) = ${t} cm`, marks: 1 }]
        };
      }
    },
    {
      type: 'SHORT', marks: 2, difficulty: 'Medium',
      build: (v) => ({
        prompt: `Two concentric circles have radii ${5 + v} cm and ${3 + (v % 2)} cm. Find the length of the chord of the larger circle touching the smaller circle.`,
        options: [],
        answerKey: 'Apply Pythagoras on right triangle formed by radius and half-chord, then double it.',
        markingScheme: [
          { step: 'Identify perpendicular from centre bisects the chord', marks: 1 },
          { step: 'Compute half-chord via Pythagoras and double it', marks: 1 }
        ]
      })
    },
    {
      type: 'LONG', marks: 4, difficulty: 'Hard',
      build: () => ({
        prompt: `Prove that the lengths of tangents drawn from an external point to a circle are equal.`,
        options: [],
        answerKey: 'Prove ΔOAP ≅ ΔOBP by RHS congruence (radius ⊥ tangent).',
        markingScheme: [
          { step: 'Diagram, Given, To Prove, and Construction (join OA, OB, OP)', marks: 1 },
          { step: 'State ∠OAP = ∠OBP = 90° (radius ⊥ tangent)', marks: 1 },
          { step: 'Establish RHS congruence ΔOAP ≅ ΔOBP', marks: 1 },
          { step: 'Conclude PA = PB by CPCT', marks: 1 }
        ]
      })
    }
  ],
  'Surface Areas & Volumes': [
    {
      type: 'MCQ', marks: 1, difficulty: 'Easy',
      build: (v) => {
        const edge = 2 + (v % 4);
        return {
          prompt: `Two cubes each of side ${edge} cm are joined end to end. Find the surface area of the resulting cuboid.`,
          options: [`${10 * edge * edge} cm²`, `${12 * edge * edge} cm²`, `${6 * edge * edge} cm²`, `${8 * edge * edge} cm²`],
          answerKey: `${10 * edge * edge} cm²`,
          markingScheme: [{ step: `l=${2 * edge}, b=${edge}, h=${edge} => 2(lb+bh+hl) = ${10 * edge * edge} cm²`, marks: 1 }]
        };
      }
    },
    {
      type: 'SHORT', marks: 2, difficulty: 'Medium',
      build: (v) => ({
        prompt: `A solid toy is in the form of a hemisphere surmounted by a right circular cone of radius ${3 + (v % 3)} cm and cone height 4 cm. Write the expression for its total surface area.`,
        options: [],
        answerKey: 'TSA = 2πr² + πrl where l = √(r² + h²).',
        markingScheme: [
          { step: 'Compute slant height l = √(r² + h²)', marks: 1 },
          { step: 'Add CSA of hemisphere (2πr²) + CSA of cone (πrl)', marks: 1 }
        ]
      })
    },
    {
      type: 'LONG', marks: 4, difficulty: 'Hard',
      build: (v) => ({
        prompt: `A medicine capsule is in the shape of a cylinder with two hemispheres stuck to each end. Total length is ${14 + v} mm and diameter is 5 mm. Find its surface area.`,
        options: [],
        answerKey: 'TSA = CSA of cylinder (2πrh) + surface area of two hemispheres (4πr²).',
        markingScheme: [
          { step: 'Find radius r = 2.5 mm and cylindrical length h = total - 5 mm', marks: 1 },
          { step: 'Compute CSA of cylinder 2πrh', marks: 1 },
          { step: 'Compute 4πr² for both hemispheres and add cleanly', marks: 2 }
        ]
      })
    }
  ],
  Statistics: [
    {
      type: 'MCQ', marks: 1, difficulty: 'Easy',
      build: (v) => {
        const mean = 20 + v;
        const median = 22 + v;
        const mode = 3 * median - 2 * mean;
        return {
          prompt: `Using the empirical relationship, find the mode if mean = ${mean} and median = ${median}.`,
          options: [`${mode}`, `${mean + 1}`, `${median}`, `${mode - 4}`],
          answerKey: `${mode}`,
          markingScheme: [{ step: `Mode = 3(Median) - 2(Mean) = ${mode}`, marks: 1 }]
        };
      }
    },
    {
      type: 'SHORT', marks: 2, difficulty: 'Medium',
      build: () => ({
        prompt: `Explain how to identify the modal class and write the formula for mode of grouped data, defining each symbol.`,
        options: [],
        answerKey: 'Mode = l + [(f1 - f0)/(2f1 - f0 - f2)] × h.',
        markingScheme: [
          { step: 'State correct grouped mode formula', marks: 1 },
          { step: 'Correctly define l, f1, f0, f2, and h', marks: 1 }
        ]
      })
    },
    {
      type: 'LONG', marks: 4, difficulty: 'Hard',
      build: (v) => ({
        prompt: `Find the mean daily pocket allowance for 25 students across 5 class intervals (11–13, 13–15, 15–17, 17–19, 19–21) with frequencies 3, 6, 9, ${4 + (v % 2)}, ${3 - (v % 2)} using Assumed Mean method.`,
        options: [],
        answerKey: 'Construct class-mark x_i, d_i = x_i - a, f_i d_i table and compute a + (Σf_i d_i / Σf_i).',
        markingScheme: [
          { step: 'Compute class marks x_i accurately', marks: 1 },
          { step: 'Choose assumed mean a and compute d_i and f_i d_i', marks: 1.5 },
          { step: 'Apply formula x̄ = a + Σf_i d_i / Σf_i accurately', marks: 1.5 }
        ]
      })
    }
  ],
  Probability: [
    {
      type: 'MCQ', marks: 1, difficulty: 'Easy',
      build: (v) => ({
        prompt: v % 2 === 0
          ? `A fair die is thrown once. What is the probability of getting a prime number?`
          : `Two coins are tossed simultaneously. Find the probability of getting at least one head.`,
        options: v % 2 === 0 ? ['1/2', '1/3', '2/3', '1/6'] : ['3/4', '1/2', '1/4', '1'],
        answerKey: v % 2 === 0 ? '1/2' : '3/4',
        markingScheme: [{ step: 'Count favourable outcomes over total sample space', marks: 1 }]
      })
    },
    {
      type: 'SHORT', marks: 2, difficulty: 'Easy',
      build: (v) => {
        const red = 4 + (v % 3);
        const blue = 3 + (v % 2);
        const total = red + blue;
        return {
          prompt: `A bag contains ${red} red balls and ${blue} blue balls. One ball is drawn at random. Find the probability that it is NOT red.`,
          options: [],
          answerKey: `P(not red) = ${blue}/${total}.`,
          markingScheme: [
            { step: `Total balls = ${total}; non-red balls = ${blue}`, marks: 1 },
            { step: `Compute P(not red) = ${blue}/${total}`, marks: 1 }
          ]
        };
      }
    },
    {
      type: 'LONG', marks: 4, difficulty: 'Medium',
      build: () => ({
        prompt: `One card is drawn from a well-shuffled deck of 52 cards. Find the probability of getting: (i) a king of red colour, (ii) a face card, (iii) a jack of hearts, and (iv) a spade.`,
        options: [],
        answerKey: '(i) 2/52 = 1/26, (ii) 12/52 = 3/13, (iii) 1/52, (iv) 13/52 = 1/4.',
        markingScheme: [
          { step: '(i) Red kings = 2 => 1/26', marks: 1 },
          { step: '(ii) Face cards = 12 => 3/13', marks: 1 },
          { step: '(iii) Jack of hearts = 1 => 1/52', marks: 1 },
          { step: '(iv) Spades = 13 => 1/4', marks: 1 }
        ]
      })
    }
  ],
  'Chemical Reactions & Equations': [
    {
      type: 'MCQ', marks: 1, difficulty: 'Easy',
      build: (v) => ({
        prompt: v % 2 === 0
          ? `Which gas is evolved when dilute hydrochloric acid reacts with zinc granules?`
          : `What type of reaction is 2Pb(NO₃)₂(s) → 2PbO(s) + 4NO₂(g) + O₂(g)?`,
        options: v % 2 === 0
          ? ['Hydrogen (H₂)', 'Oxygen (O₂)', 'Chlorine (Cl₂)', 'Nitrogen (N₂)']
          : ['Thermal decomposition', 'Combination', 'Displacement', 'Double displacement'],
        answerKey: v % 2 === 0 ? 'Hydrogen (H₂)' : 'Thermal decomposition',
        markingScheme: [{ step: 'Identify exact reaction product / type', marks: 1 }]
      })
    },
    {
      type: 'SHORT', marks: 2, difficulty: 'Easy',
      build: () => ({
        prompt: `Balance the chemical equation Fe + H₂O → Fe₃O₄ + H₂ and explain why a chemical equation must be balanced.`,
        options: [],
        answerKey: `3Fe + 4H₂O → Fe₃O₄ + 4H₂; satisfies Law of Conservation of Mass.`,
        markingScheme: [
          { step: 'Correct balanced equation: 3Fe + 4H₂O → Fe₃O₄ + 4H₂', marks: 1 },
          { step: 'Cite Law of Conservation of Mass', marks: 1 }
        ]
      })
    },
    {
      type: 'LONG', marks: 4, difficulty: 'Medium',
      build: () => ({
        prompt: `Define oxidation and reduction in terms of oxygen and hydrogen. Identify the substance oxidised, substance reduced, oxidising agent, and reducing agent in: CuO + H₂ → Cu + H₂O.`,
        options: [],
        answerKey: 'H₂ is oxidised (reducing agent); CuO is reduced (oxidising agent).',
        markingScheme: [
          { step: 'Define oxidation and reduction accurately', marks: 1 },
          { step: 'Identify H₂ as oxidised and reducing agent', marks: 1.5 },
          { step: 'Identify CuO as reduced and oxidising agent', marks: 1.5 }
        ]
      })
    }
  ],
  'Acids, Bases & Salts': [
    {
      type: 'MCQ', marks: 1, difficulty: 'Easy',
      build: () => ({
        prompt: `Which salt is formed when baking soda (NaHCO₃) is heated during cooking?`,
        options: ['Sodium carbonate (Na₂CO₃)', 'Calcium chloride', 'Sodium hydroxide', 'Bleaching powder'],
        answerKey: 'Sodium carbonate (Na₂CO₃)',
        markingScheme: [{ step: '2NaHCO₃ → Na₂CO₃ + H₂O + CO₂', marks: 1 }]
      })
    },
    {
      type: 'SHORT', marks: 2, difficulty: 'Medium',
      build: () => ({
        prompt: `Why does dry HCl gas not change the colour of dry litmus paper, whereas aqueous HCl turns blue litmus red?`,
        options: [],
        answerKey: 'HCl produces H⁺/H₃O⁺ ions only in the presence of water.',
        markingScheme: [
          { step: 'State dry HCl lacks free H⁺ ions', marks: 1 },
          { step: 'Explain ionisation in water forms H₃O⁺ ions turning litmus red', marks: 1 }
        ]
      })
    },
    {
      type: 'LONG', marks: 4, difficulty: 'Hard',
      build: () => ({
        prompt: `Write the chemical name, formula, preparation equation, and two practical uses of Plaster of Paris. Why should it be stored in a moisture-proof container?`,
        options: [],
        answerKey: 'Calcium sulphate hemihydrate (CaSO₄·½H₂O); prepared by heating gypsum at 373 K.',
        markingScheme: [
          { step: 'Chemical name and formula CaSO₄·½H₂O', marks: 1 },
          { step: 'Balanced preparation from gypsum at 373 K', marks: 1 },
          { step: 'Two valid uses (fractured bones, moulds/statues)', marks: 1 },
          { step: 'Moisture converts it back into hard gypsum mass', marks: 1 }
        ]
      })
    }
  ],
  'Metals & Non-Metals': [
    {
      type: 'MCQ', marks: 1, difficulty: 'Easy',
      build: () => ({
        prompt: `Which metal is liquid at room temperature?`,
        options: ['Mercury', 'Gallium', 'Sodium', 'Lead'],
        answerKey: 'Mercury',
        markingScheme: [{ step: 'Mercury (Hg) is liquid at 25°C', marks: 1 }]
      })
    },
    {
      type: 'SHORT', marks: 2, difficulty: 'Medium',
      build: () => ({
        prompt: `What are amphoteric oxides? Give two examples with balanced reactions.`,
        options: [],
        answerKey: 'Metal oxides reacting with both acids and bases (Al₂O₃, ZnO).',
        markingScheme: [
          { step: 'Define amphoteric oxides accurately', marks: 1 },
          { step: 'Give Al₂O₃ or ZnO reaction with acid and base', marks: 1 }
        ]
      })
    },
    {
      type: 'LONG', marks: 4, difficulty: 'Hard',
      build: () => ({
        prompt: `Explain the electrolytic refining of impure copper with anode, cathode, electrolyte, and anode mud details.`,
        options: [],
        answerKey: 'Impure Cu at anode, pure Cu strip at cathode, acidified CuSO₄ electrolyte.',
        markingScheme: [
          { step: 'Identify anode (impure Cu) and cathode (pure Cu)', marks: 1 },
          { step: 'Specify acidified CuSO₄ solution as electrolyte', marks: 1 },
          { step: 'Write electrode reactions and copper deposition', marks: 1 },
          { step: 'Explain insoluble impurities settling as anode mud', marks: 1 }
        ]
      })
    }
  ],
  'Carbon & Its Compounds': [
    {
      type: 'MCQ', marks: 1, difficulty: 'Easy',
      build: () => ({
        prompt: `How many covalent bonds are present in a molecule of ethane (C₂H₆)?`,
        options: ['7 covalent bonds', '6 covalent bonds', '8 covalent bonds', '5 covalent bonds'],
        answerKey: '7 covalent bonds',
        markingScheme: [{ step: '1 C–C bond + 6 C–H bonds = 7 covalent bonds', marks: 1 }]
      })
    },
    {
      type: 'SHORT', marks: 2, difficulty: 'Medium',
      build: () => ({
        prompt: `What is a homologous series? Write the first two members of the alkene series.`,
        options: [],
        answerKey: 'Series with same functional group differing by –CH₂– unit; Ethene (C₂H₄) and Propene (C₃H₆).',
        markingScheme: [
          { step: 'Define homologous series (–CH₂– / 14 u difference)', marks: 1 },
          { step: 'Name and formula of Ethene and Propene', marks: 1 }
        ]
      })
    },
    {
      type: 'LONG', marks: 4, difficulty: 'Hard',
      build: () => ({
        prompt: `Explain the cleansing action of soap with reference to micelle formation and why soaps do not form lather easily in hard water.`,
        options: [],
        answerKey: 'Hydrophobic tail traps oil/grease; hydrophilic ionic head faces water; Ca²⁺/Mg²⁺ form scum.',
        markingScheme: [
          { step: 'Identify hydrophobic hydrocarbon tail and hydrophilic ionic end', marks: 1 },
          { step: 'Explain spherical micelle cluster trapping dirt', marks: 1.5 },
          { step: 'Explain scum formation with Ca²⁺ and Mg²⁺ ions in hard water', marks: 1.5 }
        ]
      })
    }
  ],
  'Life Processes': [
    {
      type: 'MCQ', marks: 1, difficulty: 'Easy',
      build: () => ({
        prompt: `Which site in human lungs provides the main surface for gaseous exchange?`,
        options: ['Alveoli', 'Bronchi', 'Trachea', 'Nasal cavity'],
        answerKey: 'Alveoli',
        markingScheme: [{ step: 'Thin-walled alveoli surrounded by capillaries', marks: 1 }]
      })
    },
    {
      type: 'SHORT', marks: 2, difficulty: 'Medium',
      build: () => ({
        prompt: `State the role of hydrochloric acid and mucus in the human stomach.`,
        options: [],
        answerKey: 'HCl creates acidic medium for pepsin & kills microbes; mucus protects stomach lining.',
        markingScheme: [
          { step: 'Role of HCl (acidic pH for pepsin + kills bacteria)', marks: 1 },
          { step: 'Role of mucus (protects inner wall from HCl)', marks: 1 }
        ]
      })
    },
    {
      type: 'LONG', marks: 4, difficulty: 'Hard',
      build: () => ({
        prompt: `Explain double circulation in human beings. Why is it necessary to separate oxygenated and deoxygenated blood in mammals and birds?`,
        options: [],
        answerKey: 'Blood passes twice through heart per cycle (pulmonary + systemic); ensures high O₂ supply for warm-blooded energy needs.',
        markingScheme: [
          { step: 'Describe pulmonary circulation (heart ↔ lungs)', marks: 1.5 },
          { step: 'Describe systemic circulation (heart ↔ body)', marks: 1.5 },
          { step: 'Explain high energy need to maintain constant body temperature', marks: 1 }
        ]
      })
    }
  ],
  'Control & Coordination': [
    {
      type: 'MCQ', marks: 1, difficulty: 'Easy',
      build: () => ({
        prompt: `Which plant hormone promotes cell division and is found in high concentration in fruits and seeds?`,
        options: ['Cytokinin', 'Abscisic acid', 'Auxin', 'Ethylene'],
        answerKey: 'Cytokinin',
        markingScheme: [{ step: 'Cytokinins promote rapid cell division', marks: 1 }]
      })
    },
    {
      type: 'SHORT', marks: 2, difficulty: 'Medium',
      build: () => ({
        prompt: `Why is the use of iodised salt advisable? Which gland and hormone are affected by iodine deficiency?`,
        options: [],
        answerKey: 'Iodine is needed by thyroid gland to synthesise thyroxin; prevents goitre.',
        markingScheme: [
          { step: 'Link iodine to thyroxin synthesis by thyroid gland', marks: 1 },
          { step: 'Mention regulation of metabolism and goitre prevention', marks: 1 }
        ]
      })
    },
    {
      type: 'LONG', marks: 4, difficulty: 'Medium',
      build: () => ({
        prompt: `Trace the sequence of events in a reflex arc when a person accidentally touches a hot object.`,
        options: [],
        answerKey: 'Receptor → Sensory neuron → Spinal cord (relay neuron) → Motor neuron → Effector muscle.',
        markingScheme: [
          { step: 'Detect stimulus via skin receptors', marks: 1 },
          { step: 'Sensory neuron carries impulse to spinal cord', marks: 1 },
          { step: 'Relay neuron routes signal to motor neuron', marks: 1 },
          { step: 'Motor neuron activates effector muscle to withdraw hand', marks: 1 }
        ]
      })
    }
  ],
  Reproduction: [
    {
      type: 'MCQ', marks: 1, difficulty: 'Easy',
      build: () => ({
        prompt: `Which organism reproduces by multiple fission inside a protective cyst?`,
        options: ['Plasmodium', 'Amoeba (binary)', 'Yeast', 'Hydra'],
        answerKey: 'Plasmodium',
        markingScheme: [{ step: 'Plasmodium (malarial parasite) undergoes multiple fission', marks: 1 }]
      })
    },
    {
      type: 'SHORT', marks: 2, difficulty: 'Medium',
      build: () => ({
        prompt: `Distinguish between self-pollination and cross-pollination.`,
        options: [],
        answerKey: 'Self: pollen transfers within same flower; Cross: transfers to flower of another plant of same species.',
        markingScheme: [
          { step: 'Accurate definition of self-pollination', marks: 1 },
          { step: 'Accurate definition of cross-pollination + agent note', marks: 1 }
        ]
      })
    },
    {
      type: 'LONG', marks: 4, difficulty: 'Hard',
      build: () => ({
        prompt: `Describe the structure and function of the placenta during human pregnancy.`,
        options: [],
        answerKey: 'Disc-like tissue embedded in uterine wall; villi provide surface for O₂/glucose inflow and waste removal.',
        markingScheme: [
          { step: 'Describe structural attachment & chorionic villi', marks: 1.5 },
          { step: 'Transport of glucose and oxygen from mother to embryo', marks: 1.5 },
          { step: 'Removal of CO₂ and metabolic wastes from embryo', marks: 1 }
        ]
      })
    }
  ],
  Heredity: [
    {
      type: 'MCQ', marks: 1, difficulty: 'Easy',
      build: () => ({
        prompt: `In Mendel’s monohybrid cross between pure tall (TT) and pure dwarf (tt) pea plants, what is the F₂ phenotypic ratio?`,
        options: ['3:1', '1:2:1', '9:3:3:1', '2:1'],
        answerKey: '3:1',
        markingScheme: [{ step: 'F₂ shows 3 Tall : 1 Dwarf', marks: 1 }]
      })
    },
    {
      type: 'SHORT', marks: 2, difficulty: 'Medium',
      build: () => ({
        prompt: `Explain why human sex determination depends on the father and not the mother.`,
        options: [],
        answerKey: 'Mother always contributes X; father contributes either X (girl XX) or Y (boy XY).',
        markingScheme: [
          { step: 'Mother produces only X gametes (XX)', marks: 1 },
          { step: 'Father produces X or Y gametes (XY), determining XX or XY', marks: 1 }
        ]
      })
    },
    {
      type: 'LONG', marks: 4, difficulty: 'Hard',
      build: () => ({
        prompt: `Explain Mendel’s Law of Independent Assortment using a dihybrid cross between Round Yellow (RRYY) and Wrinkled Green (rryy) pea seeds.`,
        options: [],
        answerKey: 'F₁ is RrYy (Round Yellow); F₂ gives 9:3:3:1 showing independent inheritance of seed shape and colour.',
        markingScheme: [
          { step: 'Show P generation gametes and F₁ RrYy phenotype', marks: 1 },
          { step: 'Explain 4 gamete combinations (RY, Ry, rY, ry)', marks: 1.5 },
          { step: 'State F₂ 9:3:3:1 ratio and recombinant phenotypes', marks: 1.5 }
        ]
      })
    }
  ],
  'Light – Reflection & Refraction': [
    {
      type: 'MCQ', marks: 1, difficulty: 'Easy',
      build: (v) => {
        const f = 20 + (v % 3) * 10;
        const p = (100 / f).toFixed(1);
        return {
          prompt: `Find the power of a convex lens of focal length +${f} cm.`,
          options: [`+${p} D`, `-${p} D`, `+${f} D`, `+0.5 D`],
          answerKey: `+${p} D`,
          markingScheme: [{ step: `P = 1 / f(m) = 100 / ${f} = +${p} D`, marks: 1 }]
        };
      }
    },
    {
      type: 'SHORT', marks: 2, difficulty: 'Medium',
      build: () => ({
        prompt: `Why is a convex mirror preferred as a rear-view mirror in vehicles?`,
        options: [],
        answerKey: 'Forms erect, diminished images and provides a wider field of view.',
        markingScheme: [
          { step: 'Always forms erect and diminished virtual image', marks: 1 },
          { step: 'Curved outward shape gives wider field of view', marks: 1 }
        ]
      })
    },
    {
      type: 'LONG', marks: 4, difficulty: 'Hard',
      build: (v) => {
        const f = -15;
        const u = -30 - (v % 2) * 15;
        return {
          prompt: `An object 4 cm tall is placed at ${Math.abs(u)} cm in front of a concave mirror of focal length 15 cm. Use the mirror formula to find image distance, nature, and height.`,
          options: [],
          answerKey: `Apply 1/f = 1/v + 1/u with sign convention; compute v and m = -v/u = h'/h.`,
          markingScheme: [
            { step: 'Apply New Cartesian Sign Convention (u < 0, f < 0)', marks: 1 },
            { step: 'Compute image distance v using 1/f = 1/v + 1/u', marks: 1.5 },
            { step: 'Calculate magnification m and image height h′ with nature', marks: 1.5 }
          ]
        };
      }
    }
  ],
  Electricity: [
    {
      type: 'MCQ', marks: 1, difficulty: 'Easy',
      build: (v) => {
        const r = 4 + (v % 4) * 2;
        return {
          prompt: `Two resistors each of resistance ${r} Ω are connected in parallel. What is their equivalent resistance?`,
          options: [`${r / 2} Ω`, `${r * 2} Ω`, `${r} Ω`, `1 Ω`],
          answerKey: `${r / 2} Ω`,
          markingScheme: [{ step: `1/R = 1/${r} + 1/${r} => R = ${r / 2} Ω`, marks: 1 }]
        };
      }
    },
    {
      type: 'SHORT', marks: 2, difficulty: 'Easy',
      build: (v) => {
        const vVolt = 12;
        const r = 3 + (v % 3);
        const i = (vVolt / r).toFixed(1);
        return {
          prompt: `State Ohm’s Law. If a ${vVolt} V battery is connected across a ${r} Ω resistor, calculate the current flowing.`,
          options: [],
          answerKey: `V ∝ I at constant temperature; I = ${vVolt}/${r} = ${i} A.`,
          markingScheme: [
            { step: 'State Ohm’s Law with constant temperature condition', marks: 1 },
            { step: `Compute I = V/R = ${i} A`, marks: 1 }
          ]
        };
      }
    },
    {
      type: 'LONG', marks: 4, difficulty: 'Hard',
      build: () => ({
        prompt: `Derive the expression for equivalent resistance of three resistors R₁, R₂, and R₃ connected in parallel. State Joule’s law of heating.`,
        options: [],
        answerKey: 'I = I₁ + I₂ + I₃ => V/Rp = V/R₁ + V/R₂ + V/R₃ => 1/Rp = 1/R₁ + 1/R₂ + 1/R₃; H = I²Rt.',
        markingScheme: [
          { step: 'Show voltage V stays constant across parallel branches', marks: 1 },
          { step: 'Apply I = I₁ + I₂ + I₃ and Ohm’s law to derive 1/Rp', marks: 2 },
          { step: 'State Joule’s law formula H = I²Rt cleanly', marks: 1 }
        ]
      })
    }
  ],
  'Magnetic Effects of Electric Current': [
    {
      type: 'MCQ', marks: 1, difficulty: 'Easy',
      build: () => ({
        prompt: `Which rule determines the direction of force on a current-carrying conductor placed in a magnetic field?`,
        options: ['Fleming’s Left-Hand Rule', 'Right-Hand Thumb Rule', 'Fleming’s Right-Hand Rule', 'Ampere’s Rule'],
        answerKey: 'Fleming’s Left-Hand Rule',
        markingScheme: [{ step: 'Forefinger: Field, Middle: Current, Thumb: Force', marks: 1 }]
      })
    },
    {
      type: 'SHORT', marks: 2, difficulty: 'Medium',
      build: () => ({
        prompt: `List two properties of magnetic field lines. Why do two magnetic field lines never intersect each other?`,
        options: [],
        answerKey: 'Closed continuous loops, never cross; intersection would imply two directions of field at one point.',
        markingScheme: [
          { step: 'List two properties (closed curves, density shows strength)', marks: 1 },
          { step: 'Explain compass needle cannot point in two directions simultaneously', marks: 1 }
        ]
      })
    },
    {
      type: 'LONG', marks: 4, difficulty: 'Hard',
      build: () => ({
        prompt: `What is a solenoid? Describe the magnetic field inside a current-carrying solenoid and explain the purpose of an earth wire and fuse in domestic circuits.`,
        options: [],
        answerKey: 'Helical coil acting like bar magnet with uniform internal field; earth wire prevents shock; fuse prevents overload.',
        markingScheme: [
          { step: 'Define solenoid and uniform parallel field lines inside', marks: 1.5 },
          { step: 'Explain earth wire low-resistance path for leakage current', marks: 1.25 },
          { step: 'Explain fuse melting on short-circuit/overload', marks: 1.25 }
        ]
      })
    }
  ],
  'Our Environment': [
    {
      type: 'MCQ', marks: 1, difficulty: 'Easy',
      build: () => ({
        prompt: `In a food chain Grass → Deer → Lion, if 5000 J of energy is available to grass, how much reaches the lion under the 10% law?`,
        options: ['50 J', '500 J', '5 J', '5000 J'],
        answerKey: '50 J',
        markingScheme: [{ step: '5000 J → 500 J (Deer) → 50 J (Lion)', marks: 1 }]
      })
    },
    {
      type: 'SHORT', marks: 2, difficulty: 'Easy',
      build: () => ({
        prompt: `What is biological magnification? Why are human beings most affected by it?`,
        options: [],
        answerKey: 'Progressive accumulation of non-biodegradable toxins at higher trophic levels; humans occupy top trophic level.',
        markingScheme: [
          { step: 'Define progressive concentration of persistent toxins', marks: 1 },
          { step: 'Humans are at the apex of food chains', marks: 1 }
        ]
      })
    },
    {
      type: 'LONG', marks: 4, difficulty: 'Medium',
      build: () => ({
        prompt: `How is ozone formed in the stratosphere? Name the synthetic chemicals responsible for ozone depletion and suggest two biodegradable waste management practices.`,
        options: [],
        answerKey: 'UV splits O₂ into O atoms, O + O₂ → O₃; CFCs deplete ozone; composting and segregation.',
        markingScheme: [
          { step: 'Write UV photodissociation of O₂ and O + O₂ → O₃', marks: 1.5 },
          { step: 'Identify CFCs (chlorofluorocarbons)', marks: 1 },
          { step: 'Describe two effective waste management methods', marks: 1.5 }
        ]
      })
    }
  ]
};

function generateQuestions() {
  const list = [];
  let qCounter = 1;

  for (const meta of ALL_TOPICS) {
    const templates = TOPIC_TEMPLATES[meta.topic];
    for (let i = 0; i < meta.count; i++) {
      const tpl = templates[i % templates.length];
      const variant = Math.floor(i / templates.length);
      const built = tpl.build(variant);
      const id = `Q${String(qCounter).padStart(3, '0')}`;
      qCounter += 1;

      list.push({
        id,
        board: 'CBSE',
        classLevel: 'Class 10',
        subject: meta.subject,
        chapter: meta.chapter,
        topic: meta.topic,
        type: tpl.type,
        marks: tpl.marks,
        difficulty: tpl.difficulty,
        prompt: built.prompt,
        options: built.options,
        answerKey: built.answerKey,
        markingScheme: built.markingScheme,
        status: 'APPROVED'
      });
    }
  }

  // Add 10 PENDING questions (Q311-Q320: 5 Mathematics, 5 Science)
  const pendingTopics = [
    ...MATH_TOPICS.slice(0, 5),
    ...SCIENCE_TOPICS.slice(0, 5)
  ];
  pendingTopics.forEach((meta, idx) => {
    const tpl = TOPIC_TEMPLATES[meta.topic][(idx + 1) % 3];
    const built = tpl.build(idx + 3);
    const id = `Q${String(qCounter).padStart(3, '0')}`;
    qCounter += 1;
    list.push({
      id,
      board: 'CBSE',
      classLevel: 'Class 10',
      subject: meta.subject,
      chapter: meta.chapter,
      topic: meta.topic,
      type: tpl.type,
      marks: tpl.marks,
      difficulty: tpl.difficulty,
      prompt: built.prompt,
      options: built.options,
      answerKey: built.answerKey,
      markingScheme: built.markingScheme,
      status: 'PENDING'
    });
  });

  return list;
}

export const INITIAL_QUESTIONS = generateQuestions();

const BATCH_A_NAMES = [
  'Aarav Sharma', 'Ananya Verma', 'Vivaan Nair', 'Ishita Kulkarni', 'Aditya Rao',
  'Saanvi Iyer', 'Rohan Deshmukh', 'Meenakshi Pillai', 'Karthik Subramanian', 'Neha Gupta',
  'Siddharth Joshi', 'Tanvi Chatterjee', 'Pranav Menon', 'Aishwarya Reddy', 'Devansh Patel',
  'Shruti Bansal', 'Arjun Malhotra', 'Nandini Krishnan', 'Kabir Mehta', 'Pooja Sengupta',
  'Harshvardhan Singh', 'Divya Sundaram', 'Varun Kapoor', 'Lakshmi Narayanan', 'Nikhil Bhatia',
  'Sneha Agarwal', 'Yashwant Rao', 'Aditi Joshi', 'Kavya Narayanan', 'Rohan Kulkarni'
];

const BATCH_B_NAMES = [
  'Diya Menon', 'Reyansh Iyer', 'Anjali Sharma', 'Dhruv Nair', 'Keerthana Raj',
  'Omkar Kulkarni', 'Pallavi Deshpande', 'Shaurya Gupta', 'Bhavna Pillai', 'Tejaswini Reddy',
  'Aryan Joshi', 'Vaishnavi Patel', 'Kushal Verma', 'Rhea Chatterjee', 'Surya Prakash',
  'Manasi Deshmukh', 'Abhinav Rao', 'Janani Krishnan', 'Tushar Mehta', 'Shreya Banerjee',
  'Vikramaditya Singh', 'Gayathri Sundaram', 'Raghav Kapoor', 'Deepika Subramanian', 'Kiran Bhatia',
  'Swati Agarwal', 'Mihir Kulkarni', 'Aarohi Sen', 'Tarun Nair', 'Nithya Ramesh'
];

// Core 8 topics surfaced prominently in student history (with Aarav's exact required metrics)
const STUDENT_TRACKED_TOPICS = [
  { subject: 'Mathematics', chapter: 'Polynomials', topic: 'Factorisation' },
  { subject: 'Science', chapter: 'Chemical Reactions & Equations', topic: 'Chemical Reactions & Equations' },
  { subject: 'Mathematics', chapter: 'Triangles', topic: 'Similarity & Geometry' },
  { subject: 'Science', chapter: 'Electricity', topic: 'Electricity' },
  { subject: 'Mathematics', chapter: 'Introduction to Trigonometry', topic: 'Trigonometric Identities' },
  { subject: 'Science', chapter: 'Life Processes', topic: 'Life Processes' },
  { subject: 'Science', chapter: 'Light – Reflection & Refraction', topic: 'Light – Reflection & Refraction' },
  { subject: 'Mathematics', chapter: 'Probability', topic: 'Probability' }
];

function buildStudentHistory(batch, index, rng) {
  // Aarav Sharma (Batch A, STU_A01) exact required history
  if (batch === 'Batch A' && index === 0) {
    return [
      { subject: 'Mathematics', chapter: 'Polynomials', topic: 'Factorisation', earned: 4, possible: 12, gradedQuestions: 6, attempts: 3 },
      { subject: 'Science', chapter: 'Chemical Reactions & Equations', topic: 'Chemical Reactions & Equations', earned: 3, possible: 8, gradedQuestions: 4, attempts: 2 },
      { subject: 'Mathematics', chapter: 'Triangles', topic: 'Similarity & Geometry', earned: 5, possible: 10, gradedQuestions: 4, attempts: 2 },
      { subject: 'Science', chapter: 'Electricity', topic: 'Electricity', earned: 5, possible: 9, gradedQuestions: 4, attempts: 2 },
      { subject: 'Mathematics', chapter: 'Introduction to Trigonometry', topic: 'Trigonometric Identities', earned: 9, possible: 12, gradedQuestions: 5, attempts: 3 },
      { subject: 'Science', chapter: 'Life Processes', topic: 'Life Processes', earned: 8, possible: 10, gradedQuestions: 4, attempts: 2 },
      { subject: 'Science', chapter: 'Light – Reflection & Refraction', topic: 'Light – Reflection & Refraction', earned: 6, possible: 10, gradedQuestions: 4, attempts: 2 },
      { subject: 'Mathematics', chapter: 'Probability', topic: 'Probability', earned: 0, possible: 0, gradedQuestions: 0, attempts: 0 }
    ];
  }

  // Batch A: 2 new students (STU_A29, STU_A30) with "No evidence yet" across all topics
  if (batch === 'Batch A' && index >= 28) {
    return STUDENT_TRACKED_TOPICS.map((t) => ({
      ...t,
      earned: 0,
      possible: 0,
      gradedQuestions: 0,
      attempts: 0
    }));
  }

  // Varied deterministic mastery profiles for remaining 57 students (including Diya Menon STU_B01)
  return STUDENT_TRACKED_TOPICS.map((t, tIdx) => {
    // Leave occasional topic untested for realistic sparse coverage
    if ((index + tIdx) % 7 === 6) {
      return { ...t, earned: 0, possible: 0, gradedQuestions: 0, attempts: 0 };
    }
    const possible = 8 + Math.floor(rng() * 5) * 2; // 8, 10, 12, 14, 16
    const ratio = 0.3 + rng() * 0.62;
    const earned = Math.min(possible, Math.max(1, Math.round(possible * ratio)));
    const gradedQuestions = 3 + Math.floor(rng() * 4);
    const attempts = 2 + Math.floor(rng() * 2);
    return { ...t, earned, possible, gradedQuestions, attempts };
  });
}

function generateStudents() {
  const rng = createRng(202610);
  const students = [];

  BATCH_A_NAMES.forEach((name, idx) => {
    const num = String(idx + 1).padStart(2, '0');
    const isNew = idx >= 28;
    students.push({
      id: `STU_A${num}`,
      name,
      role: 'STUDENT',
      board: 'CBSE',
      classLevel: 'Class 10',
      subject: 'Mathematics & Science',
      batch: 'Batch A',
      questionBankAccess: false,
      isNewStudent: isNew,
      topicHistory: buildStudentHistory('Batch A', idx, rng)
    });
  });

  BATCH_B_NAMES.forEach((name, idx) => {
    const num = String(idx + 1).padStart(2, '0');
    students.push({
      id: `STU_B${num}`,
      name,
      role: 'STUDENT',
      board: 'CBSE',
      classLevel: 'Class 10',
      subject: 'Mathematics & Science',
      batch: 'Batch B',
      questionBankAccess: false,
      isNewStudent: false,
      topicHistory: buildStudentHistory('Batch B', idx, rng)
    });
  });

  return students;
}

export const STUDENTS = generateStudents();
export const INITIAL_USERS = [...TEACHERS, ...STUDENTS];

export const INITIAL_AUDIT_LOG = [
  {
    id: 'AUD_01',
    timestamp: '2026-12-16 09:00',
    actor: 'Gajavanan R (Admin)',
    action: 'Configured CBSE Class 10 Mathematics & Science centre policy (Batch A: 30, Batch B: 30).'
  },
  {
    id: 'AUD_02',
    timestamp: '2026-12-16 09:10',
    actor: 'Gajavanan R (Admin)',
    action: 'Enabled Question Bank write/import access for Meera Nair, Raghavendra Iyer, and Ananya Krishnan.'
  },
  {
    id: 'AUD_03',
    timestamp: '2026-12-16 09:20',
    actor: 'Gajavanan R (Admin)',
    action: 'Locked Question Bank access for all 60 Class 10 student accounts (STU_A01–STU_B30).'
  }
];

function generateCompletedTests() {
  const rng = createRng(994411);
  const mathTestDefs = [
    { suffix: '01', title: 'Weekly Maths Test 1 — Algebra & Polynomials', subject: 'Mathematics', date: '2026-11-08', topics: ['Factorisation', 'Discriminant & Roots', 'Pair of Linear Equations'] },
    { suffix: '03', title: 'Weekly Maths Test 2 — Geometry & Coordinate', subject: 'Mathematics', date: '2026-11-22', topics: ['Similarity & Geometry', 'Coordinate Geometry', 'Circles'] },
    { suffix: '05', title: 'Weekly Maths Test 3 — Trigonometry & Mensuration', subject: 'Mathematics', date: '2026-12-06', topics: ['Trigonometric Identities', 'Arithmetic Progressions', 'Surface Areas & Volumes'] }
  ];
  const scienceTestDefs = [
    { suffix: '02', title: 'Weekly Science Test 1 — Chemical Reactions & Acids', subject: 'Science', date: '2026-11-15', topics: ['Chemical Reactions & Equations', 'Acids, Bases & Salts', 'Metals & Non-Metals'] },
    { suffix: '04', title: 'Weekly Science Test 2 — Biology & Life Processes', subject: 'Science', date: '2026-11-29', topics: ['Life Processes', 'Control & Coordination', 'Reproduction'] },
    { suffix: '06', title: 'Weekly Science Test 3 — Electricity & Optics', subject: 'Science', date: '2026-12-13', topics: ['Electricity', 'Light – Reflection & Refraction', 'Magnetic Effects of Electric Current'] }
  ];

  const allTestDefs = [...mathTestDefs, ...scienceTestDefs].sort((a, b) => a.suffix.localeCompare(b.suffix));
  const tests = [];

  for (const batch of ['Batch A', 'Batch B']) {
    const batchLetter = batch === 'Batch A' ? 'A' : 'B';
    const batchStudents = STUDENTS.filter((s) => s.batch === batch);

    for (const def of allTestDefs) {
      const testId = `TEST_${batchLetter}${def.suffix}`;
      // Pick 10 board-pattern questions (4 MCQ 1m, 4 SHORT 2m, 2 LONG 4m = 20 marks) from INITIAL_QUESTIONS
      const pool = INITIAL_QUESTIONS.filter((q) => q.status === 'APPROVED' && q.subject === def.subject);
      const mcqs = pool.filter((q) => q.type === 'MCQ' && def.topics.includes(q.topic)).slice(0, 4);
      const shorts = pool.filter((q) => q.type === 'SHORT' && def.topics.includes(q.topic)).slice(0, 4);
      const longs = pool.filter((q) => q.type === 'LONG' && def.topics.includes(q.topic)).slice(0, 2);

      // Pad if any topic count was tight
      const padFromSubject = (arr, type, needed) => {
        if (arr.length >= needed) return arr;
        const extras = pool.filter((q) => q.type === type && !arr.some((a) => a.id === q.id));
        return [...arr, ...extras].slice(0, needed);
      };
      const paperItems = [
        ...padFromSubject(mcqs, 'MCQ', 4),
        ...padFromSubject(shorts, 'SHORT', 4),
        ...padFromSubject(longs, 'LONG', 2)
      ];

      const attemptsByStudent = {};
      for (const stu of batchStudents) {
        if (stu.isNewStudent) continue; // 2 new students have no completed test attempts

        let totalScore = 0;
        const items = paperItems.map((q) => {
          // Bias Aarav's weak topics accurately
          let masteryBias = 0.72;
          if (stu.id === 'STU_A01') {
            if (q.topic === 'Factorisation' || q.topic === 'Chemical Reactions & Equations') masteryBias = 0.35;
            else if (q.topic === 'Similarity & Geometry' || q.topic === 'Electricity') masteryBias = 0.52;
            else masteryBias = 0.78;
          } else {
            masteryBias = 0.45 + rng() * 0.48;
          }

          let awardedMarks = 0;
          if (q.type === 'MCQ') {
            awardedMarks = rng() < masteryBias ? 1 : 0;
          } else if (q.type === 'SHORT') {
            const roll = rng();
            awardedMarks = roll < masteryBias * 0.65 ? 2 : roll < masteryBias + 0.15 ? 1 : 0;
          } else {
            const roll = rng();
            awardedMarks = roll < masteryBias * 0.5 ? 4 : roll < masteryBias ? 3 : roll < masteryBias + 0.2 ? 2 : 1;
          }
          totalScore += awardedMarks;

          const lost = q.marks - awardedMarks;
          const typedAnswer = q.type === 'MCQ'
            ? (awardedMarks === q.marks ? q.answerKey : (q.options.find((o) => o !== q.answerKey) || q.options[0]))
            : (awardedMarks === q.marks
                ? `Complete step-by-step derivation leading to: ${q.answerKey}`
                : `Started working on ${q.topic} formula, skipped intermediate verification step.`);

          const stepFeedback = lost === 0
            ? `Full ${q.marks}/${q.marks} awarded. All marking scheme steps satisfied.`
            : `Lost ${lost} mark(s) in ${q.topic}: ${q.markingScheme[q.markingScheme.length - 1]?.step || 'Final justification/unit missing'}.`;

          return {
            qId: q.id,
            topic: q.topic,
            type: q.type,
            prompt: q.prompt,
            maxMarks: q.marks,
            awardedMarks,
            typedAnswer,
            stepFeedback
          };
        });

        attemptsByStudent[stu.id] = {
          studentId: stu.id,
          testId,
          title: def.title,
          subject: def.subject,
          date: def.date,
          totalScore,
          maxMarks: 20,
          items
        };
      }

      tests.push({
        id: testId,
        batch,
        title: def.title,
        subject: def.subject,
        date: def.date,
        maxMarks: 20,
        attemptsByStudent
      });
    }
  }

  return tests;
}

export const COMPLETED_BATCH_TESTS = generateCompletedTests();

// 42 concise teacher-authored topic revision notes (21 Mathematics + 21 Science)
function generateTopicNotes() {
  const noteSeeds = [
    // Mathematics (21)
    ['Mathematics', 'Real Numbers', 'Euclid & Fundamental Theorem', 'Meera Nair', 'Prime Factorisation for HCF & LCM', 'Every composite number expresses uniquely as a product of primes. HCF uses smallest powers of common primes, whereas LCM uses greatest powers of all primes involved.', 'HCF(a, b) × LCM(a, b) = a × b (valid for two positive integers)', 'Applying HCF × LCM = Product directly to three numbers—it only holds for two numbers.'],
    ['Mathematics', 'Real Numbers', 'Euclid & Fundamental Theorem', 'Ananya Krishnan', 'Proving Irrationality by Contradiction', 'Assume √p is rational in lowest terms a/b (gcd = 1). Squaring shows prime p divides both a and b, contradicting coprimality.', 'If prime p divides a², then p divides a', 'Forgetting to state that a and b are coprime integers at the start of the proof.'],
    ['Mathematics', 'Polynomials', 'Factorisation', 'Meera Nair', 'Splitting the Middle Term', 'For ax² + bx + c, find two numbers whose sum is b and product is a·c. Factor by grouping to reveal linear binomials.', 'Sum of zeroes α + β = -b/a; Product αβ = c/a', 'Forgetting to multiply a and c before finding factor pairs when a ≠ 1.'],
    ['Mathematics', 'Polynomials', 'Factorisation', 'Ananya Krishnan', 'Zeroes & Remainder Verification', 'A linear factor (x - r) corresponds to root x = r. Always verify roots by substituting back into the original quadratic.', 'P(x) = k[x² - (α + β)x + αβ]', 'Dropping negative signs when forming x² - (sum)x + product.'],
    ['Mathematics', 'Pair of Linear Equations', 'Pair of Linear Equations', 'Meera Nair', 'Consistency Conditions', 'Compare ratios of coefficients a₁/a₂, b₁/b₂, and c₁/c₂ to classify lines as intersecting, parallel, or coincident.', 'Intersecting: a₁/a₂ ≠ b₁/b₂ | Parallel: a₁/a₂ = b₁/b₂ ≠ c₁/c₂', 'Confusing no-solution parallel lines with infinitely many coincident solutions.'],
    ['Mathematics', 'Pair of Linear Equations', 'Pair of Linear Equations', 'Ananya Krishnan', 'Elimination & Substitution Method', 'Multiply equations by suitable constants to match one variable’s coefficient, then add or subtract to isolate the other.', 'Always verify (x, y) in BOTH original equations', 'Sign errors when subtracting an entire equation during elimination.'],
    ['Mathematics', 'Quadratic Equations', 'Discriminant & Roots', 'Meera Nair', 'Discriminant & Nature of Roots', 'The discriminant D = b² - 4ac governs whether roots are real and distinct (D > 0), real and equal (D = 0), or non-real (D < 0).', 'x = (-b ± √(b² - 4ac)) / (2a)', 'Writing b² + 4ac instead of b² - 4ac when c is negative.'],
    ['Mathematics', 'Quadratic Equations', 'Discriminant & Roots', 'Ananya Krishnan', 'Word Problem Equation Setup', 'Assign x clearly with units, translate rates/times carefully, and discard physically invalid negative roots after solving.', 'Time = Distance / Speed', 'Keeping negative roots for speed, age, or length in the final answer.'],
    ['Mathematics', 'Arithmetic Progressions', 'Arithmetic Progressions', 'Meera Nair', 'nth Term of an AP', 'An arithmetic progression adds a constant common difference d at each step. Find d by subtracting any term from its successor.', 'aₙ = a + (n - 1)d', 'Using n instead of (n - 1) when multiplying by common difference d.'],
    ['Mathematics', 'Arithmetic Progressions', 'Arithmetic Progressions', 'Ananya Krishnan', 'Sum of First n Terms', 'Use the first-and-last term formula when l is known, or the standard d formula when total terms n and common difference d are given.', 'Sₙ = (n/2)[2a + (n - 1)d] = (n/2)(a + l)', 'Forgetting the factor of 2 in 2a inside the Sₙ bracket.'],
    ['Mathematics', 'Triangles', 'Similarity & Geometry', 'Meera Nair', 'Basic Proportionality Theorem (Thales)', 'A line drawn parallel to one side of a triangle divides the other two sides in the exact same ratio.', 'If DE || BC, then AD/DB = AE/EC', 'Using AD/AB = AE/EC instead of matching corresponding segments AD/DB = AE/EC.'],
    ['Mathematics', 'Triangles', 'Similarity & Geometry', 'Ananya Krishnan', 'Criteria for Triangle Similarity', 'Triangles are similar via AA, SSS, or SAS similarity. Corresponding vertices must be ordered identically before writing side ratios.', 'area(ΔABC) / area(ΔDEF) = (AB/DE)²', 'Forgetting to square the side ratio when comparing areas of similar triangles.'],
    ['Mathematics', 'Coordinate Geometry', 'Coordinate Geometry', 'Meera Nair', 'Distance Formula Precision', 'Compute Euclidean distance between (x₁, y₁) and (x₂, y₂) using the square root of summed squared differences.', 'd = √[(x₂ - x₁)² + (y₂ - y₁)²]', 'Miscomputing (-a - b)² as negative; squaring always produces a positive term.'],
    ['Mathematics', 'Coordinate Geometry', 'Coordinate Geometry', 'Ananya Krishnan', 'Section & Midpoint Formula', 'A point dividing segment AB in ratio m₁:m₂ weights opposite coordinates. Midpoint is the special case m₁ = m₂ = 1.', 'P(x, y) = ((m₁x₂ + m₂x₁)/(m₁ + m₂), (m₁y₂ + m₂y₁)/(m₁ + m₂))', 'Pairing m₁ with x₁ instead of cross-multiplying m₁ with x₂.'],
    ['Mathematics', 'Introduction to Trigonometry', 'Trigonometric Identities', 'Meera Nair', 'Three Pythagorean Identities', 'Convert complex expressions into sin θ and cos θ when stuck, then apply the fundamental identities systematically.', 'sin²θ + cos²θ = 1 | 1 + tan²θ = sec²θ | 1 + cot²θ = cosec²θ', 'Writing sec²θ + tan²θ = 1 instead of sec²θ - tan²θ = 1.'],
    ['Mathematics', 'Introduction to Trigonometry', 'Trigonometric Identities', 'Ananya Krishnan', 'Standard Angles & LHS-to-RHS Proofs', 'Keep LHS and RHS strictly separate during identity proofs; never cross-multiply across the equals sign to prove an identity.', 'tan θ = sin θ / cos θ; cot θ = cos θ / sin θ', 'Assuming LHS = RHS at step 1 and cancelling terms across both sides.'],
    ['Mathematics', 'Circles', 'Circles', 'Meera Nair', 'Tangent-Radius Perpendicularity', 'At the point of contact, the tangent to a circle is always perpendicular to the radius drawn through that point.', '∠OTP = 90° => OP² = OT² + PT²', 'Confusing the hypotenuse OP (centre to external point) with the tangent PT.'],
    ['Mathematics', 'Circles', 'Circles', 'Ananya Krishnan', 'Equal Tangents from External Point', 'Two tangents drawn from an external point P to a circle are equal in length and subtend equal angles at the centre.', 'PA = PB and ∠APO = ∠BPO', 'Assuming chord AB is bisected by OP without noting OP ⊥ AB.'],
    ['Mathematics', 'Surface Areas & Volumes', 'Surface Areas & Volumes', 'Meera Nair', 'Combined Solids Surface Area', 'When joining solids (e.g., cylinder + hemisphere), only include exposed outer curved faces—exclude hidden flat circular interfaces.', 'Cone CSA = πrl (l = √(r² + h²)); Hemisphere CSA = 2πr²', 'Adding full TSA of each solid instead of subtracting glued circular bases.'],
    ['Mathematics', 'Statistics', 'Statistics', 'Ananya Krishnan', 'Grouped Mean & Empirical Mode', 'For grouped tables, use class midpoints xᵢ = (lower + upper)/2. Use the empirical rule to cross-check central tendency.', 'Mode = 3 Median - 2 Mean', 'Mixing up class frequencies f₁, f₀, f₂ around the modal class.'],
    ['Mathematics', 'Probability', 'Probability', 'Meera Nair', 'Complementary Events & Cards', 'The probability of an event plus its complement always equals 1. Know the 52-card deck breakdown (13 per suit, 12 face cards).', 'P(E) + P(not E) = 1; 0 ≤ P(E) ≤ 1', 'Counting Aces as face cards—only Jack, Queen, and King are face cards (12 total).'],

    // Science (21)
    ['Science', 'Chemical Reactions & Equations', 'Chemical Reactions & Equations', 'Raghavendra Iyer', 'Balancing & Conservation of Mass', 'Total atoms of each element must match on reactant and product sides. Adjust stoichiometric coefficients only, never subscripts.', 'Count atoms in order: Metals → Non-metals → H → O', 'Changing chemical formulas (e.g., H₂O to H₂O₂) while balancing equations.'],
    ['Science', 'Chemical Reactions & Equations', 'Chemical Reactions & Equations', 'Ananya Krishnan', 'Redox Identification', 'Oxidation is gain of O or loss of H; reduction is loss of O or gain of H. The substance oxidised acts as the reducing agent.', 'Oxidised = Reducing Agent | Reduced = Oxidising Agent', 'Swapping oxidising agent and substance oxidised in redox questions.'],
    ['Science', 'Acids, Bases & Salts', 'Acids, Bases & Salts', 'Raghavendra Iyer', 'pH Scale & Ionisation in Water', 'Acids release H₃O⁺ only in aqueous medium. Lower pH (< 7) indicates higher H⁺ concentration; pH > 7 is basic.', 'Acid + Base → Salt + Water (Neutralisation)', 'Adding water to concentrated acid instead of acid slowly to water with stirring.'],
    ['Science', 'Acids, Bases & Salts', 'Acids, Bases & Salts', 'Ananya Krishnan', 'Important Industrial Salts', 'Memorise exact formulas and water of crystallisation for Washing Soda, Baking Soda, Bleaching Powder, and Plaster of Paris.', 'CaSO₄·½H₂O + 1½H₂O → CaSO₄·2H₂O (Gypsum)', 'Writing CaSO₄·2H₂O as Plaster of Paris instead of Gypsum.'],
    ['Science', 'Metals & Non-Metals', 'Metals & Non-Metals', 'Raghavendra Iyer', 'Reactivity Series & Extraction', 'More reactive metals displace less reactive ones. Electrolytic reduction extracts K–Al; carbon reduction extracts Zn–Cu.', 'Metal + Water/Steam → Metal Hydroxide/Oxide + H₂', 'Assuming copper reacts with dilute HCl—Cu sits below H in reactivity.'],
    ['Science', 'Metals & Non-Metals', 'Metals & Non-Metals', 'Ananya Krishnan', 'Electrolytic Refining & Corrosion', 'Impure metal forms the anode and pure thin metal strip forms the cathode. Galvanisation coats iron with zinc for sacrificial protection.', 'Anode: Impure Cu | Cathode: Pure Cu | Mud: Au/Ag', 'Reversing anode and cathode labels in electrolytic refining diagrams.'],
    ['Science', 'Carbon & Its Compounds', 'Carbon & Its Compounds', 'Raghavendra Iyer', 'Catenation & Homologous Series', 'Carbon’s tetravalency and catenation form long chains. Consecutive homologous members differ by –CH₂– and 14 u mass.', 'Alkanes: CₙH₂ₙ₊₂ | Alkenes: CₙH₂ₙ | Alkynes: CₙH₂ₙ₋₂', 'Writing C₁ alkene (methene)—alkenes and alkynes start from n = 2.'],
    ['Science', 'Carbon & Its Compounds', 'Carbon & Its Compounds', 'Ananya Krishnan', 'Esterification, Saponification & Micelles', 'Ethanol + ethanoic acid yields sweet-smelling ester. Soaps form micelles with oil-loving tails inside and water-loving heads outside.', 'CH₃COOH + C₂H₅OH ⇌ CH₃COOC₂H₅ + H₂O', 'Confusing esterification (acid + alcohol) with saponification (ester + NaOH).'],
    ['Science', 'Life Processes', 'Life Processes', 'Raghavendra Iyer', 'Photosynthesis & Stomatal Control', 'Chlorophyll captures light energy to split water and reduce CO₂ to glucose. Guard cells regulate stomatal opening via turgidity.', '6CO₂ + 6H₂O → C₆H₁₂O₆ + 6O₂', 'Saying oxygen comes from CO₂—oxygen released during photosynthesis comes from photolysis of water.'],
    ['Science', 'Life Processes', 'Life Processes', 'Ananya Krishnan', 'Human Double Circulation & Nephron', 'Right heart pumps deoxygenated blood to lungs; left heart pumps oxygenated blood to body. Nephrons filter urea via Bowman’s capsule.', 'Pulmonary artery carries deoxygenated blood', 'Writing that all arteries carry oxygenated blood (pulmonary artery is the exception).'],
    ['Science', 'Control & Coordination', 'Control & Coordination', 'Raghavendra Iyer', 'Reflex Arc & Synapse', 'Reflex arcs bypass conscious brain deliberation at the spinal cord for speed. Neurotransmitters bridge synaptic gaps chemically.', 'Receptor → Sensory → Spinal Cord → Motor → Effector', 'Reversing sensory and motor neuron pathways in reflex diagrams.'],
    ['Science', 'Control & Coordination', 'Control & Coordination', 'Ananya Krishnan', 'Plant Tropic Movements & Hormones', 'Auxin accumulates on the shaded side causing bending toward light. Abscisic acid inhibits growth and induces wilting.', 'Phototropism (light) | Geotropism (gravity) | Hydrotropism (water)', 'Confusing growth-promoting cytokinin/gibberellin with growth-inhibiting abscisic acid.'],
    ['Science', 'How Do Organisms Reproduce?', 'Reproduction', 'Raghavendra Iyer', 'Asexual Modes & Vegetative Propagation', 'Binary fission splits symmetrically (Amoeba); Hydra uses budding; Planaria uses regeneration; Bryophyllum propagates via leaf buds.', 'Vegetative propagation preserves exact parental traits', 'Confusing regeneration in Planaria with true reproduction in higher animals.'],
    ['Science', 'How Do Organisms Reproduce?', 'Reproduction', 'Ananya Krishnan', 'Double Fertilisation & Contraception', 'In flowers, pollen tubes carry male gametes to ovule; ovary becomes fruit and ovule becomes seed. Barrier methods also prevent STDs.', 'Ovule → Seed | Ovary → Fruit', 'Swapping ovule and ovary fates after fertilisation.'],
    ['Science', 'Heredity', 'Heredity', 'Raghavendra Iyer', 'Mendel’s Laws & Ratios', 'Dominant traits express in heterozygous F₁ (Tt). F₂ monohybrid yields 3:1 phenotypic and 1:2:1 genotypic ratio.', 'Dihybrid F₂ phenotypic ratio = 9:3:3:1', 'Reporting 1:2:1 when asked for the phenotypic ratio (3:1).'],
    ['Science', 'Heredity', 'Heredity', 'Ananya Krishnan', 'Sex Determination in Humans', 'Females carry XX and produce only X ova; males carry XY and produce 50% X and 50% Y sperm.', 'XX = Female | XY = Male (50% probability)', 'Stating mothers determine the sex of the child.'],
    ['Science', 'Light – Reflection & Refraction', 'Light – Reflection & Refraction', 'Raghavendra Iyer', 'Cartesian Sign Convention', 'Measure all distances from the pole or optical centre. Object distance u is always negative; concave f is negative, convex f is positive.', 'Mirror: 1/f = 1/v + 1/u | Lens: 1/f = 1/v - 1/u', 'Using the mirror plus sign (+) in the thin lens formula (which uses minus).'],
    ['Science', 'Light – Reflection & Refraction', 'Light – Reflection & Refraction', 'Ananya Krishnan', 'Refractive Index & Lens Power', 'Snell’s law links sin i / sin r to refractive index. Lens power in dioptres requires focal length strictly in metres.', 'P = 1 / f(in m) = 100 / f(in cm)', 'Dividing 1 by focal length in centimetres instead of converting to metres.'],
    ['Science', 'Electricity', 'Electricity', 'Raghavendra Iyer', 'Ohm’s Law & Resistivity', 'Resistance R depends on length and area, whereas resistivity ρ depends strictly on material and temperature.', 'V = I·R | R = ρ·(L / A)', 'Thinking cutting a wire changes its resistivity ρ—only R changes.'],
    ['Science', 'Electricity', 'Electricity', 'Ananya Krishnan', 'Series, Parallel & Electric Power', 'In series, current I is identical; in parallel, voltage V is identical and R_eq is smaller than the smallest individual resistor.', 'P = VI = I²R = V²/R | H = I²Rt', 'Adding parallel resistances directly instead of summing reciprocals 1/R₁ + 1/R₂.'],
    ['Science', 'Magnetic Effects of Electric Current', 'Magnetic Effects of Electric Current', 'Raghavendra Iyer', 'Right-Hand Thumb & Fleming’s Left-Hand Rules', 'Right-Hand Thumb gives field circle direction around a wire; Fleming’s Left-Hand Rule gives mechanical force direction on a wire.', 'Force ⊥ Field ⊥ Current (mutually perpendicular)', 'Mixing up Fleming’s Left-Hand Rule (motor/force) with Right-Hand Thumb Rule (field).'],
    ['Science', 'Our Environment', 'Our Environment', 'Ananya Krishnan', '10% Energy Law & Ozone Layer', 'Only 10% of energy transfers between consecutive trophic levels, limiting chains to 3–4 steps. Stratospheric O₃ blocks harmful UV rays.', 'Energy flows unidirectionally; 90% lost as heat/life processes', 'Describing energy flow in ecosystems as cyclic like nutrients.']
  ];

  // Note: noteSeeds currently has 21 + 22 = 43 items (exceeds "At Least 42", let's keep 42 exact or 43—42 exact matches KPI nicely: 21 Maths + 21 Science = 42!)
  const trimmedSeeds = noteSeeds.slice(0, 42);
  return trimmedSeeds.map((n, idx) => ({
    id: `NOTE_${String(idx + 1).padStart(2, '0')}`,
    subject: n[0],
    chapter: n[1],
    topic: n[2],
    authorName: n[3],
    title: n[4],
    keyConcept: n[5],
    formulaOrRule: n[6],
    commonMistakeToAvoid: n[7]
  }));
}

export const INITIAL_TOPIC_NOTES = generateTopicNotes();

export const BP_CBSE_10_MATH_20 = {
  id: 'BP_CBSE_10_MATH_20',
  subject: 'Mathematics',
  title: 'CBSE Class 10 Mathematics — Weekly 20-Mark Blueprint',
  totalMarks: 20,
  requiredCounts: {
    MCQ_1: 4,
    SHORT_2: 4,
    LONG_4: 2
  },
  coreTopics: ['Factorisation', 'Discriminant & Roots', 'Pair of Linear Equations', 'Arithmetic Progressions'],
  coreTopicLabel: 'Algebra (Polynomials / Linear / Quadratic / AP)',
  requiredCorePercent: 40
};

export const BP_CBSE_10_SCI_20 = {
  id: 'BP_CBSE_10_SCI_20',
  subject: 'Science',
  title: 'CBSE Class 10 Science — Weekly 20-Mark Blueprint',
  totalMarks: 20,
  requiredCounts: {
    MCQ_1: 4,
    SHORT_2: 4,
    LONG_4: 2
  },
  coreTopics: ['Chemical Reactions & Equations', 'Acids, Bases & Salts', 'Electricity', 'Light – Reflection & Refraction'],
  coreTopicLabel: 'Physical & Chemical Sciences Core',
  requiredCorePercent: 40
};

// Active assigned 10-question, 20-mark, 30-minute weekly paper per batch (PV_2026_W13).
// answerKey and markingScheme are intentionally omitted so students cannot inspect answers in DOM or state.
export const ACTIVE_PAPERS_BY_BATCH = {
  'Batch A': {
    id: 'PV_2026_W13',
    batch: 'Batch A',
    title: 'CBSE Class 10 Mathematics & Science — Weekly Assessment (W13 • Batch A)',
    durationSeconds: 1800,
    totalMarks: 20,
    questions: [
      { id: 'P1', number: 1, subject: 'Mathematics', type: 'MCQ', marks: 1, topic: 'Factorisation', prompt: 'Find the zeroes of the quadratic polynomial x² - 7x + 12.', options: ['3 and 4', '-3 and -4', '2 and 6', '1 and 12'] },
      { id: 'P2', number: 2, subject: 'Mathematics', type: 'MCQ', marks: 1, topic: 'Discriminant & Roots', prompt: 'For what value of k does x² + 6x + k = 0 have real and equal roots?', options: ['9', '6', '3', '12'] },
      { id: 'P3', number: 3, subject: 'Science', type: 'MCQ', marks: 1, topic: 'Chemical Reactions & Equations', prompt: 'Which gas is evolved when dilute hydrochloric acid reacts with zinc granules?', options: ['Hydrogen (H₂)', 'Oxygen (O₂)', 'Chlorine (Cl₂)', 'Nitrogen (N₂)'] },
      { id: 'P4', number: 4, subject: 'Science', type: 'MCQ', marks: 1, topic: 'Electricity', prompt: 'Two resistors each of resistance 6 Ω are connected in parallel. What is their equivalent resistance?', options: ['3 Ω', '12 Ω', '6 Ω', '1 Ω'] },
      { id: 'P5', number: 5, subject: 'Mathematics', type: 'SHORT', marks: 2, topic: 'Factorisation', prompt: 'Factorise 6x² - x - 2 by splitting the middle term and verify the sum of zeroes.' },
      { id: 'P6', number: 6, subject: 'Mathematics', type: 'SHORT', marks: 2, topic: 'Similarity & Geometry', prompt: 'In ΔPQR, ST || QR. If PS = 2 cm, SQ = 4 cm and PT = 3 cm, find TR.' },
      { id: 'P7', number: 7, subject: 'Science', type: 'SHORT', marks: 2, topic: 'Chemical Reactions & Equations', prompt: 'Balance the chemical equation Fe + H₂O → Fe₃O₄ + H₂ and state the law satisfied.' },
      { id: 'P8', number: 8, subject: 'Science', type: 'SHORT', marks: 2, topic: 'Electricity', prompt: 'State Ohm’s Law. If a 12 V battery is connected across a 4 Ω resistor, calculate the current.' },
      { id: 'P9', number: 9, subject: 'Mathematics', type: 'LONG', marks: 4, topic: 'Trigonometric Identities', prompt: 'Prove that (sin A + cosec A)² + (cos A + sec A)² = 7 + tan² A + cot² A.' },
      { id: 'P10', number: 10, subject: 'Science', type: 'LONG', marks: 4, topic: 'Light – Reflection & Refraction', prompt: 'An object 4 cm tall is placed 30 cm in front of a concave mirror of focal length 15 cm. Find image distance, nature, and height.' }
    ]
  },
  'Batch B': {
    id: 'PV_2026_W13',
    batch: 'Batch B',
    title: 'CBSE Class 10 Mathematics & Science — Weekly Assessment (W13 • Batch B)',
    durationSeconds: 1800,
    totalMarks: 20,
    questions: [
      { id: 'P1', number: 1, subject: 'Mathematics', type: 'MCQ', marks: 1, topic: 'Discriminant & Roots', prompt: 'For what value of k does x² + 8x + k = 0 have real and equal roots?', options: ['16', '8', '4', '32'] },
      { id: 'P2', number: 2, subject: 'Mathematics', type: 'MCQ', marks: 1, topic: 'Probability', prompt: 'Two coins are tossed simultaneously. Find the probability of getting at least one head.', options: ['3/4', '1/2', '1/4', '1'] },
      { id: 'P3', number: 3, subject: 'Science', type: 'MCQ', marks: 1, topic: 'Acids, Bases & Salts', prompt: 'Which salt is formed when baking soda (NaHCO₃) is heated during cooking?', options: ['Sodium carbonate (Na₂CO₃)', 'Calcium chloride', 'Sodium hydroxide', 'Bleaching powder'] },
      { id: 'P4', number: 4, subject: 'Science', type: 'MCQ', marks: 1, topic: 'Life Processes', prompt: 'Which site in human lungs provides the main surface for gaseous exchange?', options: ['Alveoli', 'Bronchi', 'Trachea', 'Nasal cavity'] },
      { id: 'P5', number: 5, subject: 'Mathematics', type: 'SHORT', marks: 2, topic: 'Arithmetic Progressions', prompt: 'Find the sum of the first 12 terms of the AP 5, 8, 11, ...' },
      { id: 'P6', number: 6, subject: 'Mathematics', type: 'SHORT', marks: 2, topic: 'Coordinate Geometry', prompt: 'Find the coordinates of the midpoint of the segment joining A(2, 3) and B(6, 9).' },
      { id: 'P7', number: 7, subject: 'Science', type: 'SHORT', marks: 2, topic: 'Acids, Bases & Salts', prompt: 'Why does dry HCl gas not change dry litmus paper, whereas aqueous HCl turns blue litmus red?' },
      { id: 'P8', number: 8, subject: 'Science', type: 'SHORT', marks: 2, topic: 'Control & Coordination', prompt: 'Why is iodised salt advisable? Which gland and hormone are affected by iodine deficiency?' },
      { id: 'P9', number: 9, subject: 'Mathematics', type: 'LONG', marks: 4, topic: 'Circles', prompt: 'Prove that the lengths of tangents drawn from an external point to a circle are equal.' },
      { id: 'P10', number: 10, subject: 'Science', type: 'LONG', marks: 4, topic: 'Life Processes', prompt: 'Explain double circulation in human beings and why separating oxygenated and deoxygenated blood is necessary.' }
    ]
  }
};

export const INITIAL_ATTEMPT_ATT_8801 = {
  id: 'ATT_8801',
  paperId: 'PV_2026_W13',
  batch: 'Batch A',
  studentId: 'STU_A01',
  studentName: 'Aarav Sharma',
  submittedAt: '2026-12-16 10:42',
  released: false,
  objectiveQuestions: [
    { id: 'P1', subject: 'Mathematics', topic: 'Factorisation', maxMarks: 1, awardedMarks: 1, status: 'GRADED', studentAnswer: '3 and 4' },
    { id: 'P2', subject: 'Mathematics', topic: 'Discriminant & Roots', maxMarks: 1, awardedMarks: 0, status: 'GRADED', studentAnswer: '6' },
    { id: 'P3', subject: 'Science', topic: 'Chemical Reactions & Equations', maxMarks: 1, awardedMarks: 1, status: 'GRADED', studentAnswer: 'Hydrogen (H₂)' },
    { id: 'P4', subject: 'Science', topic: 'Electricity', maxMarks: 1, awardedMarks: 1, status: 'GRADED', studentAnswer: '3 Ω' }
  ],
  writtenQuestions: [
    {
      id: 'P5',
      subject: 'Mathematics',
      topic: 'Factorisation',
      maxMarks: 2,
      awardedMarks: null,
      status: 'PENDING_TEACHER',
      prompt: 'Factorise 6x² - x - 2 by splitting the middle term and verify the sum of zeroes.',
      studentAnswer: '6x² - 4x + 3x - 2 = 0 => 2x(3x - 2) + 1(3x - 2) = 0 => x = 2/3, -1/2. Sum = 1/6.',
      markingScheme: [
        { step: 'Split middle term accurately into -4x + 3x and factorise (2x+1)(3x-2)', marks: 1 },
        { step: 'Compute zeroes 2/3, -1/2 and verify -b/a = 1/6', marks: 1 }
      ]
    },
    {
      id: 'P7',
      subject: 'Science',
      topic: 'Chemical Reactions & Equations',
      maxMarks: 2,
      awardedMarks: null,
      status: 'PENDING_TEACHER',
      prompt: 'Balance the chemical equation Fe + H₂O → Fe₃O₄ + H₂ and state the law satisfied.',
      studentAnswer: '3Fe + 4H₂O → Fe₃O₄ + 4H₂. Balanced equations follow Conservation of Mass.',
      markingScheme: [
        { step: 'Correct balanced equation: 3Fe + 4H₂O → Fe₃O₄ + 4H₂', marks: 1 },
        { step: 'State Law of Conservation of Mass', marks: 1 }
      ]
    },
    {
      id: 'P9',
      subject: 'Mathematics',
      topic: 'Trigonometric Identities',
      maxMarks: 4,
      awardedMarks: null,
      status: 'PENDING_TEACHER',
      prompt: 'Prove that (sin A + cosec A)² + (cos A + sec A)² = 7 + tan² A + cot² A.',
      studentAnswer: 'LHS = sin²A + cosec²A + 2 + cos²A + sec²A + 2 = 1 + 4 + (1+cot²A) + (1+tan²A) = 7 + tan²A + cot²A.',
      markingScheme: [
        { step: 'Expand both squares accurately and use sin A·cosec A = 1, cos A·sec A = 1', marks: 1.5 },
        { step: 'Group sin²A + cos²A = 1', marks: 1 },
        { step: 'Substitute cosec²A = 1 + cot²A and sec²A = 1 + tan²A to obtain RHS', marks: 1.5 }
      ]
    },
    {
      id: 'P10',
      subject: 'Science',
      topic: 'Light – Reflection & Refraction',
      maxMarks: 4,
      awardedMarks: null,
      status: 'PENDING_TEACHER',
      prompt: 'An object 4 cm tall is placed 30 cm in front of a concave mirror of focal length 15 cm. Find image distance, nature, and height.',
      studentAnswer: 'u = -30 cm, f = -15 cm. 1/v = -1/15 + 1/30 = -1/30 => v = -30 cm. Real, inverted, height = -4 cm.',
      markingScheme: [
        { step: 'Apply New Cartesian Sign Convention (u = -30 cm, f = -15 cm)', marks: 1 },
        { step: 'Solve mirror formula 1/v = 1/f - 1/u to get v = -30 cm', marks: 1.5 },
        { step: 'Compute magnification m = -1, height h′ = -4 cm, nature Real & Inverted', marks: 1.5 }
      ]
    }
  ]
};


export const TEACHER_ACTIVITY = [
  {
    id: 'tch_01',
    name: 'Meera Nair',
    loginId: 'Meer198814',
    subject: 'Class 10 Mathematics',
    lastActive: '12 mins ago',
    approvedQuestions: 124,
    pendingQuestions: 4,
    papersPublished: 7,
    papersRange: 'W07–W13',
    answersGraded: 168,
    pendingGrading: 2,
    pendingAttemptId: 'ATT_8801',
    topicNotesAuthored: 16,
    recentActions: [
      'Published PV_2026_W13 for Batch A & B',
      'Approved 5 Quadratic Equations questions'
    ]
  },
  {
    id: 'tch_02',
    name: 'Raghavendra Iyer',
    loginId: 'Ragh198522',
    subject: 'Class 10 Science',
    lastActive: '28 mins ago',
    approvedQuestions: 112,
    pendingQuestions: 3,
    papersPublished: 6,
    papersRange: 'W08–W13',
    answersGraded: 154,
    pendingGrading: 1,
    pendingAttemptId: null,
    topicNotesAuthored: 15,
    recentActions: [
      'Released Batch B Science W12 results',
      'Published Electricity revision note'
    ]
  },
  {
    id: 'tch_03',
    name: 'Ananya Krishnan',
    loginId: 'Anan199109',
    subject: 'Class 10 Mathematics & Science',
    lastActive: '1 hour ago',
    approvedQuestions: 74,
    pendingQuestions: 3,
    papersPublished: 4,
    papersRange: 'W10–W13',
    answersGraded: 96,
    pendingGrading: 0,
    pendingAttemptId: null,
    topicNotesAuthored: 11,
    recentActions: [
      'Audited weak-topic practice recommendations for Batch A',
      'Added Chemical Reactions marking rubric'
    ]
  }
];

function computeStudentLoginId(fullName, batch, batchIdx) {
  const firstWord = (fullName || 'User').trim().split(/\s+/)[0] || 'User';
  const padded = firstWord.padEnd(4, 'x');
  const prefix4 = padded.slice(0, 1).toUpperCase() + padded.slice(1, 4).toLowerCase();
  const num = String(batchIdx).padStart(2, '0');
  const yearCode = batch === 'Batch B' ? '2012' : '2011';
  return `${prefix4}${yearCode}${num}`;
}

const LAST_ACTIVE_POOL = [
  '5 mins ago',
  '19 mins ago',
  '34 mins ago',
  '1 hour ago',
  '2 hours ago',
  'Yesterday'
];

const W13_STATUS_POOL = [
  'Submitted (Pending Written Marking)',
  'In Progress (Autosaved v4)',
  'Graded & Released',
  'Not Started'
];

let _bA = 0;
let _bB = 0;

export const STUDENT_ACTIVITY = STUDENTS.map((s, globalIdx) => {
  const isB = s.batch === 'Batch B';
  const batchIdx = isB ? ++_bB : ++_bA;
  const loginId = computeStudentLoginId(s.name, s.batch, batchIdx);
  const isNew = !!s.isNewStudent || (s.topicHistory?.length || 0) === 0;

  let avgMasteryPercent = null;
  let weakestTopic = 'No evidence yet';
  if (!isNew && s.topicHistory?.length) {
    const scores = s.topicHistory.map((t) => {
      const att = t.attempts || 1;
      const cor = t.correct || 0;
      return Math.round((cor / att) * 100);
    });
    avgMasteryPercent = Math.round(scores.reduce((a, b) => a + b, 0) / scores.length);
    const minIdx = scores.indexOf(Math.min(...scores));
    const weak = s.topicHistory[minIdx];
    weakestTopic = `${weak.topic} (${scores[minIdx]}%)`;
  }

  let w13Status = W13_STATUS_POOL[globalIdx % W13_STATUS_POOL.length];
  if (s.id === 'STU_A01') w13Status = 'Submitted (Pending Written Marking)';
  if (s.id === 'STU_B01') w13Status = 'In Progress (Autosaved v4)';
  if (isNew) w13Status = 'Not Started';

  return {
    id: s.id,
    name: s.name,
    loginId,
    batch: s.batch,
    lastActive: isNew ? '14 mins ago' : LAST_ACTIVE_POOL[globalIdx % LAST_ACTIVE_POOL.length],
    completedTestsCount: isNew ? 0 : 6,
    w13Status,
    avgMasteryPercent,
    weakestTopic
  };
});

export const RECENT_STUDENT_EVENTS = [
  {
    id: 'EVT_1',
    time: '5 mins ago',
    text: 'Aarav Sharma (Aara201101 • Batch A) submitted Weekly Assessment W13 (Autosave v12)'
  },
  {
    id: 'EVT_2',
    time: '11 mins ago',
    text: 'Diya Menon (Diya201201 • Batch B) is attempting W13 (Question 7/10, 1 flagged)'
  },
  {
    id: 'EVT_3',
    time: '14 mins ago',
    text: 'Kavya Narayanan (Kavy201129 • Batch A) signed in — No evidence yet'
  },
  {
    id: 'EVT_4',
    time: '26 mins ago',
    text: 'Rohan Verma (Roha201104 • Batch A) completed Factorisation practice set (6/8)'
  },
  {
    id: 'EVT_5',
    time: '42 mins ago',
    text: 'Sneha Iyer (Sneh201202 • Batch B) submitted Weekly Assessment W13 (Autosave v9)'
  }
];
