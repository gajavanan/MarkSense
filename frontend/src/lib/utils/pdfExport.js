import { jsPDF } from 'jspdf';

/**
 * Normalize common Unicode math/science symbols to clean Helvetica-safe ASCII
 * so jsPDF's built-in font renders equations and units legibly without garbled glyphs.
 */
function normalizePdfText(value) {
  if (value === null || value === undefined) return '';
  return String(value)
    .replace(/\u2014|\u2013/g, '-') // em/en dash
    .replace(/\u2018|\u2019|\u2032/g, "'") // quotes / prime
    .replace(/\u201c|\u201d/g, '"')
    .replace(/\u2022/g, '*') // bullet
    .replace(/\u00d7/g, 'x') // multiplication
    .replace(/\u00f7/g, '/') // division
    .replace(/\u00b1/g, '+/-')
    .replace(/\u2260/g, '!=')
    .replace(/\u2264/g, '<=')
    .replace(/\u2265/g, '>=')
    .replace(/\u2192|\u21d2/g, '->')
    .replace(/\u221a/g, 'sqrt')
    .replace(/\u25b3/g, 'Triangle ')
    .replace(/\u03a9/g, ' ohm')
    .replace(/\u00b0/g, ' deg')
    .replace(/\u03c0/g, 'pi')
    .replace(/\u03b8/g, 'theta')
    .replace(/\u2070/g, '^0')
    .replace(/\u00b9/g, '^1')
    .replace(/\u00b2/g, '^2')
    .replace(/\u00b3/g, '^3')
    .replace(/\u2074/g, '^4')
    .replace(/\u2080/g, '0')
    .replace(/\u2081/g, '1')
    .replace(/\u2082/g, '2')
    .replace(/\u2083/g, '3')
    .replace(/\u2084/g, '4')
    .replace(/\u2085/g, '5')
    .replace(/[^\x20-\x7E\n]/g, ' ')
    .replace(/[ \t]+/g, ' ')
    .trim();
}

function sanitizeFilename(title) {
  return (
    String(title || 'MarkSense_Assessment')
      .replace(/\u2014|\u2013/g, '-')
      .replace(/[^a-zA-Z0-9_-]+/g, '_')
      .replace(/_+/g, '_')
      .replace(/^_|_$/g, '') || 'MarkSense_Assessment'
  );
}

function addPageFooters(doc) {
  const pageCount = doc.getNumberOfPages();
  const pageWidth = doc.internal.pageSize.getWidth();
  const pageHeight = doc.internal.pageSize.getHeight();
  for (let i = 1; i <= pageCount; i++) {
    doc.setPage(i);
    doc.setDrawColor(203, 213, 225);
    doc.setLineWidth(0.3);
    doc.line(14, pageHeight - 14, pageWidth - 14, pageHeight - 14);
    doc.setFont('helvetica', 'normal');
    doc.setFontSize(8);
    doc.setTextColor(100, 116, 139);
    doc.text(
      `Page ${i} of ${pageCount}  |  MarkSense Assessment System`,
      pageWidth / 2,
      pageHeight - 9,
      { align: 'center' }
    );
  }
}

function classifySections(questions = []) {
  const sectionA = [];
  const sectionB = [];
  const sectionC = [];

  for (const q of questions) {
    const type = String(q.type || '').toUpperCase();
    const sec = String(q.section || '').toLowerCase();
    const marks = Number(q.marks) || 0;

    if (type === 'MCQ' || sec.includes('section a') || marks === 1) {
      sectionA.push(q);
    } else if (type === 'LONG' || sec.includes('section c') || marks >= 4) {
      sectionC.push(q);
    } else {
      sectionB.push(q);
    }
  }

  return [
    { key: 'A', title: 'Section A - Objective MCQs (1 Mark each)', items: sectionA },
    { key: 'B', title: 'Section B - Short Answer Questions (2 Marks each)', items: sectionB },
    { key: 'C', title: 'Section C - Long Answer Questions (4 Marks each)', items: sectionC }
  ].filter((s) => s.items.length > 0);
}

function ensureSpace(doc, y, needed, topMargin = 18) {
  const pageHeight = doc.internal.pageSize.getHeight();
  if (y + needed > pageHeight - 20) {
    doc.addPage();
    return topMargin;
  }
  return y;
}

function formatMcqOptions(q) {
  if (Array.isArray(q.options) && q.options.length > 0) {
    return q.options.map((opt, idx) => {
      const clean = normalizePdfText(opt);
      if (/^\([A-D]\)/i.test(clean)) return clean;
      return `(${String.fromCharCode(65 + idx)}) ${clean}`;
    });
  }
  return [];
}

function normalizePrompt(prompt, sectionKey) {
  let clean = normalizePdfText(prompt);
  if (sectionKey === 'A') {
    clean = clean.replace(/^\[MCQ\]\s*/i, '');
  }
  return clean;
}

/**
 * Generates and downloads a board-formatted A4 Student Question Paper PDF.
 * Strictly omits all answerKey and markingScheme fields.
 */
export function downloadQuestionPaperPdf(paper) {
  if (!paper) return null;

  const doc = new jsPDF({ orientation: 'portrait', unit: 'mm', format: 'a4' });
  const pageWidth = doc.internal.pageSize.getWidth();
  const margin = 14;
  const contentWidth = pageWidth - margin * 2;

  const title = normalizePdfText(paper.title || 'CBSE Class 10 Assessment');
  const subject = normalizePdfText(paper.subject || 'Mathematics & Science');
  const batch = normalizePdfText(paper.batch || paper.targetBatch || 'Batch A & B');
  const questions = Array.isArray(paper.questions) ? paper.questions : [];
  const totalMarks =
    Number(paper.totalMarks) || questions.reduce((sum, q) => sum + (Number(q.marks) || 0), 0);
  const durationMinutes =
    Number(paper.durationMinutes) ||
    (paper.durationSeconds ? Math.round(Number(paper.durationSeconds) / 60) : 30);

  let y = 14;

  // Dark Navy Header Band
  doc.setFillColor(15, 23, 42);
  doc.roundedRect(margin, y, contentWidth, 24, 2, 2, 'F');
  doc.setFont('helvetica', 'bold');
  doc.setFontSize(9);
  doc.setTextColor(199, 210, 254);
  doc.text('CBSE Class 10  |  Mathematics & Science Tuition Centre', pageWidth / 2, y + 7, {
    align: 'center'
  });

  doc.setFontSize(14);
  doc.setTextColor(255, 255, 255);
  const titleLines = doc.splitTextToSize(title, contentWidth - 12);
  doc.text(titleLines[0], pageWidth / 2, y + 15, { align: 'center' });

  doc.setFont('helvetica', 'normal');
  doc.setFontSize(8.5);
  doc.setTextColor(226, 232, 240);
  doc.text('MarkSense Assessment System  |  Student Question Paper', pageWidth / 2, y + 20.5, {
    align: 'center'
  });

  y += 28;

  // Metadata Box
  doc.setDrawColor(203, 213, 225);
  doc.setFillColor(248, 250, 252);
  doc.roundedRect(margin, y, contentWidth, 20, 1.5, 1.5, 'FD');

  doc.setFont('helvetica', 'bold');
  doc.setFontSize(9);
  doc.setTextColor(30, 41, 59);
  doc.text(`Subject: ${subject}`, margin + 4, y + 6);
  doc.text(`Target Batch: ${batch}`, pageWidth / 2, y + 6, { align: 'center' });
  doc.text(`Maximum Marks: ${totalMarks} Marks`, pageWidth - margin - 4, y + 6, { align: 'right' });

  doc.setFont('helvetica', 'normal');
  doc.text(`Time Allowed: ${durationMinutes} Mins`, margin + 4, y + 12);
  doc.text(`Total Questions: ${questions.length}`, pageWidth / 2, y + 12, { align: 'center' });
  doc.text(`Date: ____ / ____ / 2026`, pageWidth - margin - 4, y + 12, { align: 'right' });

  // Student Name / Login ID Blank Lines
  doc.text('Student Name: ___________________________________', margin + 4, y + 17.5);
  doc.text('Login ID: ________________________', pageWidth - margin - 4, y + 17.5, {
    align: 'right'
  });

  y += 24;

  // General Instructions Box
  const sections = classifySections(questions);
  const breakdownParts = sections.map((s) => `Section ${s.key}: ${s.items.length} Q(s)`);
  doc.setFillColor(238, 242, 255);
  doc.setDrawColor(165, 180, 252);
  doc.roundedRect(margin, y, contentWidth, 21, 1.5, 1.5, 'FD');

  doc.setFont('helvetica', 'bold');
  doc.setFontSize(8.5);
  doc.setTextColor(55, 48, 163);
  doc.text('General Instructions:', margin + 4, y + 5.5);

  doc.setFont('helvetica', 'normal');
  doc.setFontSize(8);
  doc.setTextColor(30, 41, 59);
  doc.text(
    `1. All questions are compulsory. (${breakdownParts.join(' | ') || 'Board Pattern'}).`,
    margin + 4,
    y + 10.5
  );
  doc.text(
    '2. Show clear step-by-step working, formulas, and SI units for Short and Long Answer questions.',
    margin + 4,
    y + 14.5
  );
  doc.text(
    '3. There is no negative marking for incorrect responses in Section A.',
    margin + 4,
    y + 18.5
  );

  y += 27;

  // Questions grouped by Section
  let qCounter = 1;
  for (const sec of sections) {
    y = ensureSpace(doc, y, 16);

    doc.setFillColor(241, 245, 249);
    doc.setDrawColor(148, 163, 184);
    doc.rect(margin, y, contentWidth, 7.5, 'FD');
    doc.setFont('helvetica', 'bold');
    doc.setFontSize(9.5);
    doc.setTextColor(15, 23, 42);
    doc.text(sec.title, margin + 3, y + 5.2);
    y += 12;

    for (const q of sec.items) {
      const promptText = normalizePrompt(q.prompt, sec.key);
      const options = sec.key === 'A' ? formatMcqOptions(q) : [];
      const markLabel = `[${Number(q.marks) || 1} ${Number(q.marks) === 1 ? 'Mark' : 'Marks'}]`;

      doc.setFont('helvetica', 'normal');
      doc.setFontSize(9.5);
      const qLines = doc.splitTextToSize(`Q${qCounter}. ${promptText}`, contentWidth - 24);
      const optRows = options.length > 0 ? Math.ceil(options.length / 2) : 0;
      const estimatedHeight = qLines.length * 4.8 + optRows * 4.8 + 4;

      y = ensureSpace(doc, y, estimatedHeight);

      doc.setTextColor(15, 23, 42);
      doc.text(qLines, margin + 1, y);

      doc.setFont('helvetica', 'bold');
      doc.setFontSize(9);
      doc.setTextColor(51, 65, 85);
      doc.text(markLabel, pageWidth - margin, y, { align: 'right' });

      y += qLines.length * 4.8;

      if (options.length > 0) {
        doc.setFont('helvetica', 'normal');
        doc.setFontSize(8.8);
        doc.setTextColor(51, 65, 85);
        for (let i = 0; i < options.length; i += 2) {
          y = ensureSpace(doc, y, 5.5);
          doc.text(options[i], margin + 6, y);
          if (options[i + 1]) {
            doc.text(options[i + 1], pageWidth / 2 + 2, y);
          }
          y += 4.6;
        }
      }

      y += 3.5;
      qCounter++;
    }
    y += 2;
  }

  addPageFooters(doc);

  const filename = `${sanitizeFilename(paper.title)}.pdf`;
  doc.save(filename);
  return filename;
}

/**
 * Generates and downloads a Teacher-only Answer Key & Marking Scheme Rubric PDF.
 */
export function downloadAnswerKeyPdf(paper) {
  if (!paper) return null;

  const doc = new jsPDF({ orientation: 'portrait', unit: 'mm', format: 'a4' });
  const pageWidth = doc.internal.pageSize.getWidth();
  const margin = 14;
  const contentWidth = pageWidth - margin * 2;

  const title = normalizePdfText(paper.title || 'CBSE Class 10 Assessment');
  const subject = normalizePdfText(paper.subject || 'Mathematics & Science');
  const batch = normalizePdfText(paper.batch || paper.targetBatch || 'Batch A & B');
  const questions = Array.isArray(paper.questions) ? paper.questions : [];
  const totalMarks =
    Number(paper.totalMarks) || questions.reduce((sum, q) => sum + (Number(q.marks) || 0), 0);

  let y = 14;

  // Header Band (Teacher Only - Purple/Navy)
  doc.setFillColor(76, 29, 149);
  doc.roundedRect(margin, y, contentWidth, 22, 2, 2, 'F');
  doc.setFont('helvetica', 'bold');
  doc.setFontSize(8.5);
  doc.setTextColor(233, 213, 255);
  doc.text('CONFIDENTIAL  |  TEACHER ANSWER KEY & MARKING RUBRIC', pageWidth / 2, y + 6.5, {
    align: 'center'
  });

  doc.setFontSize(13);
  doc.setTextColor(255, 255, 255);
  doc.text(doc.splitTextToSize(title, contentWidth - 10)[0], pageWidth / 2, y + 13.5, {
    align: 'center'
  });

  doc.setFont('helvetica', 'normal');
  doc.setFontSize(8.5);
  doc.setTextColor(243, 232, 255);
  doc.text(
    `Subject: ${subject}   |   Batch: ${batch}   |   Total Marks: ${totalMarks}`,
    pageWidth / 2,
    y + 18.8,
    { align: 'center' }
  );

  y += 28;

  questions.forEach((q, idx) => {
    const qId = normalizePdfText(q.id || `Q${idx + 1}`);
    const marks = Number(q.marks) || 1;
    const answerText = normalizePdfText(
      q.answerKey || q.answer || 'Refer to standard CBSE step-by-step solution.'
    );
    const schemeItems = Array.isArray(q.markingScheme)
      ? q.markingScheme
      : Array.isArray(q.rubric)
        ? q.rubric
        : [];
    const explanation = normalizePdfText(q.explanation || '');

    doc.setFont('helvetica', 'normal');
    doc.setFontSize(8.5);
    const ansLines = doc.splitTextToSize(`Answer Key: ${answerText}`, contentWidth - 8);
    const expLines = explanation
      ? doc.splitTextToSize(`Explanation: ${explanation}`, contentWidth - 8)
      : [];
    const estHeight = 12 + ansLines.length * 4.2 + schemeItems.length * 4.5 + expLines.length * 4.0 + 6;

    y = ensureSpace(doc, y, Math.min(estHeight, 70));

    // Card header bar
    doc.setFillColor(241, 245, 249);
    doc.setDrawColor(203, 213, 225);
    doc.rect(margin, y, contentWidth, 6.8, 'FD');
    doc.setFont('helvetica', 'bold');
    doc.setFontSize(9);
    doc.setTextColor(15, 23, 42);
    const metaLabel = normalizePdfText(
      `${qId}  |  ${q.chapter || q.topic || subject}  |  ${q.difficulty || 'Standard'}`
    );
    doc.text(metaLabel, margin + 3, y + 4.7);
    doc.setTextColor(88, 28, 135);
    doc.text(`[${marks}m]`, pageWidth - margin - 3, y + 4.7, { align: 'right' });
    y += 10.5;

    // Answer Key
    doc.setFont('helvetica', 'bold');
    doc.setFontSize(8.8);
    doc.setTextColor(6, 95, 70);
    doc.text(ansLines, margin + 3, y);
    y += ansLines.length * 4.3 + 1;

    // Explanation if present
    if (expLines.length > 0) {
      doc.setFont('helvetica', 'normal');
      doc.setFontSize(8.2);
      doc.setTextColor(71, 85, 105);
      doc.text(expLines, margin + 3, y);
      y += expLines.length * 4.0 + 1;
    }

    // Marking Scheme Steps
    doc.setFont('helvetica', 'bold');
    doc.setFontSize(8.5);
    doc.setTextColor(30, 41, 59);
    doc.text('Step-by-Step Marking Scheme:', margin + 3, y);
    y += 4.3;

    doc.setFont('helvetica', 'normal');
    doc.setFontSize(8.2);
    if (schemeItems.length > 0) {
      schemeItems.forEach((s, sIdx) => {
        y = ensureSpace(doc, y, 5.5);
        const stepDesc = normalizePdfText(s.step || s.criterion || s.description || '');
        const stepMarks = s.marks !== undefined ? s.marks : '';
        const stepLines = doc.splitTextToSize(
          `Step ${sIdx + 1}: ${stepDesc} [${stepMarks}m]`,
          contentWidth - 10
        );
        doc.setTextColor(51, 65, 85);
        doc.text(stepLines, margin + 6, y);
        y += stepLines.length * 4.0;
      });
    } else {
      doc.setTextColor(100, 116, 139);
      doc.text(`Step 1: Full correct response as per answer key [${marks}m]`, margin + 6, y);
      y += 4.0;
    }

    y += 4;
    doc.setDrawColor(226, 232, 240);
    doc.line(margin, y - 1.5, pageWidth - margin, y - 1.5);
    y += 2;
  });

  addPageFooters(doc);

  const filename = `${sanitizeFilename(paper.title)}_Answer_Key_Rubric.pdf`;
  doc.save(filename);
  return filename;
}
