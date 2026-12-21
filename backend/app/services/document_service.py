import io
import zipfile
from pathlib import Path
from typing import List, Optional, Tuple
from xml.etree import ElementTree

from fastapi import HTTPException, UploadFile, status
from PIL import Image, UnidentifiedImageError
from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from app.core.config import get_settings

settings = get_settings()

SYLLABUS_ALLOWED_EXTENSIONS = {".pdf", ".docx", ".jpg", ".jpeg", ".png", ".txt"}
ANSWER_ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}


def ensure_upload_dir() -> Path:
    path = Path(settings.UPLOAD_DIR)
    path.mkdir(parents=True, exist_ok=True)
    return path


async def validate_and_read_upload(
    file: UploadFile,
    allowed_extensions: set[str],
) -> Tuple[str, str, bytes]:
    if not file or not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No file uploaded.",
        )

    ext = Path(file.filename).suffix.lower()
    if ext not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(allowed_extensions))}.",
        )

    content = await file.read()
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum size of {settings.MAX_UPLOAD_MB} MB.",
        )

    file_type = ext.lstrip(".")
    if file_type == "jpeg":
        file_type = "jpg"

    # Structural validation of file content
    if file_type == "pdf":
        if not content.lstrip().startswith(b"%PDF"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid PDF file header. Please upload a valid PDF document.",
            )
    elif file_type == "docx":
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as zf:
                if "word/document.xml" not in zf.namelist():
                    raise ValueError("Missing word/document.xml")
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or corrupted DOCX file.",
            ) from exc
    elif file_type in {"jpg", "png"}:
        try:
            img = Image.open(io.BytesIO(content))
            img.verify()
        except (UnidentifiedImageError, Exception) as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or corrupted image file.",
            ) from exc

    return file.filename, file_type, content


def extract_text_or_images_from_document(
    file_type: str,
    content: bytes,
) -> Tuple[str, List[Tuple[str, bytes]]]:
    """
    Extracts text from PDF, DOCX, or TXT.
    For JPG/PNG or scanned PDFs with little text, returns image bytes (mime, bytes)
    so the AI vision OCR service can read them.
    """
    images_for_ocr: List[Tuple[str, bytes]] = []

    if file_type == "txt":
        for enc in ("utf-8", "utf-16", "latin-1"):
            try:
                text = content.decode(enc).strip()
                if not text:
                    raise HTTPException(status_code=400, detail="Text syllabus file is empty.")
                return text[: settings.AI_MAX_INPUT_CHARS], []
            except UnicodeDecodeError:
                continue
        raise HTTPException(status_code=400, detail="Could not decode text file encoding.")

    if file_type in {"jpg", "png"}:
        mime = "image/png" if file_type == "png" else "image/jpeg"
        return "", [(mime, content)]

    if file_type == "docx":
        text_parts: List[str] = []
        try:
            import docx  # python-docx
            doc = docx.Document(io.BytesIO(content))
            for para in doc.paragraphs:
                if para.text.strip():
                    text_parts.append(para.text.strip())
            for table in doc.tables:
                for row in table.rows:
                    row_vals = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                    if row_vals:
                        text_parts.append(" | ".join(row_vals))
        except ImportError:
            # Pure-stdlib XML fallback
            with zipfile.ZipFile(io.BytesIO(content)) as zf:
                xml_bytes = zf.read("word/document.xml")
            root = ElementTree.fromstring(xml_bytes)
            for elem in root.iter():
                if elem.tag.endswith("}t") and elem.text:
                    text_parts.append(elem.text)
        extracted = "\n".join(text_parts).strip()
        if not extracted:
            raise HTTPException(status_code=400, detail="DOCX syllabus contains no readable text.")
        return extracted[: settings.AI_MAX_INPUT_CHARS], []

    if file_type == "pdf":
        extracted = ""
        page_images: List[Tuple[str, bytes]] = []
        try:
            import fitz  # PyMuPDF
            doc = fitz.open(stream=content, filetype="pdf")
            if doc.page_count == 0:
                raise HTTPException(status_code=400, detail="PDF contains 0 pages.")
            chunks = []
            for idx, page in enumerate(doc):
                chunks.append(page.get_text("text").strip())
                # Prepare up to 5 pages as PNG for OCR fallback if PDF is scanned
                if idx < 5:
                    pix = page.get_pixmap(dpi=150)
                    page_images.append(("image/png", pix.tobytes("png")))
            extracted = "\n\n".join(c for c in chunks if c).strip()
        except HTTPException:
            raise
        except ImportError:
            try:
                reader = PdfReader(io.BytesIO(content))
                if len(reader.pages) == 0:
                    raise HTTPException(status_code=400, detail="PDF contains 0 pages.")
                chunks = [(p.extract_text() or "").strip() for p in reader.pages]
                extracted = "\n\n".join(c for c in chunks if c).strip()
            except HTTPException:
                raise
            except Exception as exc:
                raise HTTPException(status_code=400, detail=f"Invalid or unreadable PDF: {exc}") from exc
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid or unreadable PDF: {exc}") from exc

        # If extracted text is minimal (< 80 chars), treat as scanned PDF and pass page images for OCR
        if len(extracted) < 80 and page_images:
            return extracted, page_images
        if not extracted and not page_images:
            raise HTTPException(
                status_code=400,
                detail="PDF contains no extractable text or images.",
            )
        return extracted[: settings.AI_MAX_INPUT_CHARS], []

    raise HTTPException(status_code=400, detail=f"Unsupported file type: {file_type}")


def generate_question_paper_pdf(
    title: str,
    subject: str,
    batch: str,
    duration_minutes: int,
    total_marks: int,
    questions: List[dict],
) -> bytes:
    """Renders a clean, printable CBSE Class 10 board-pattern PDF question paper."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "MarkSenseTitle",
        parent=styles["Heading1"],
        fontSize=15,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=4,
    )
    meta_style = ParagraphStyle(
        "MarkSenseMeta",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#334155"),
        spaceAfter=10,
    )
    section_style = ParagraphStyle(
        "MarkSenseSection",
        parent=styles["Heading2"],
        fontSize=11,
        textColor=colors.HexColor("#4338ca"),
        spaceBefore=8,
        spaceAfter=4,
    )
    q_style = ParagraphStyle(
        "MarkSenseQuestion",
        parent=styles["Normal"],
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=4,
    )
    opt_style = ParagraphStyle(
        "MarkSenseOpt",
        parent=styles["Normal"],
        fontSize=9.5,
        leftIndent=14,
        leading=13,
        textColor=colors.HexColor("#334155"),
        spaceAfter=2,
    )

    story = [
        Paragraph("MarkSense Tuition Centre — CBSE Class 10 Assessment", meta_style),
        Paragraph(title, title_style),
        Paragraph(
            f"<b>Subject:</b> {subject} &nbsp;|&nbsp; <b>Batch:</b> {batch} &nbsp;|&nbsp; "
            f"<b>Duration:</b> {duration_minutes} mins &nbsp;|&nbsp; <b>Max Marks:</b> {total_marks}",
            meta_style,
        ),
        Paragraph("General Instructions: Attempt all questions cleanly. Show stepwise working for written answers.", meta_style),
        Spacer(1, 4),
    ]

    # Group by marks/type order
    section_labels = {
        "MCQ": "Section A — Objective Multiple Choice Questions",
        "1-mark": "Section A — Very Short Questions (1 Mark)",
        "SHORT": "Section B — Short Answer Questions",
        "2-mark": "Section B — Short Answer Questions (2 Marks)",
        "3-mark": "Section C — Short Answer II Questions (3 Marks)",
        "LONG": "Section D — Long Answer Questions",
        "4-mark": "Section D — Long Answer Questions (4 Marks)",
        "5-mark": "Section E — Long Answer / Case-Based Questions (5 Marks)",
    }

    last_section = None
    for idx, q in enumerate(questions, start=1):
        q_type = q.get("type") or q.get("question_type") or "SHORT"
        sec = section_labels.get(q_type, "Assessment Questions")
        if sec != last_section:
            story.append(Paragraph(sec, section_style))
            last_section = sec

        marks = q.get("marks", 1)
        topic = q.get("topic", "")
        prompt_text = str(q.get("prompt", "")).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        story.append(
            Paragraph(
                f"<b>Q{idx}.</b> {prompt_text} &nbsp;<i>[{marks} mark{'s' if marks != 1 else ''} • {topic}]</i>",
                q_style,
            )
        )
        options = q.get("options") or q.get("options_json") or []
        if options:
            labels = ["(A)", "(B)", "(C)", "(D)"]
            for opt_i, opt in enumerate(options):
                lbl = labels[opt_i] if opt_i < len(labels) else f"({opt_i + 1})"
                safe_opt = str(opt).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                story.append(Paragraph(f"{lbl} {safe_opt}", opt_style))
        story.append(Spacer(1, 3))

    doc.build(story)
    return buffer.getvalue()
