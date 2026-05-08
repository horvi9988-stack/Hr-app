import asyncio
import os
import uuid
import logging

from app.config import settings

logger = logging.getLogger("services.file")


async def extract_text_from_pdf(file_path: str) -> str:
    """Extract text from a PDF file using pdfplumber. Runs in thread pool."""
    def _extract():
        import pdfplumber

        text_parts = []
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    text_parts.append(text)
        return "\n\n".join(text_parts)

    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, _extract)


async def extract_text_from_docx(file_path: str) -> str:
    """Extract text from a DOCX file. Runs in thread pool."""
    def _extract():
        from docx import Document

        doc = Document(file_path)
        return "\n".join(para.text for para in doc.paragraphs if para.text.strip())

    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, _extract)


async def save_upload(file_content: bytes, original_filename: str) -> tuple[str, str]:
    """Save an uploaded file and return (saved_path, extracted_text).

    Supports: .pdf, .txt, .docx
    """
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

    ext = os.path.splitext(original_filename)[1].lower()
    if ext not in (".pdf", ".txt", ".docx", ".doc"):
        raise ValueError(f"Unsupported file type: {ext}. Use PDF, TXT, or DOCX.")

    saved_filename = f"{uuid.uuid4().hex}_{original_filename}"
    saved_path = os.path.join(settings.UPLOAD_DIR, saved_filename)

    with open(saved_path, "wb") as f:
        f.write(file_content)

    logger.info("Saved upload: %s (%d bytes)", saved_filename, len(file_content))

    # Extract text
    text = ""
    if ext == ".pdf":
        text = await extract_text_from_pdf(saved_path)
    elif ext in (".docx", ".doc"):
        text = await extract_text_from_docx(saved_path)
    elif ext == ".txt":
        text = file_content.decode("utf-8", errors="replace")

    logger.info("Extracted %d chars from %s", len(text), original_filename)
    return saved_path, text
