"""Read one local case without executing attachments, macros or external links."""
import io
import json
import shutil
import zipfile
from email import policy
from email.parser import BytesParser
from pathlib import Path
from threading import RLock
from functools import wraps

# MuPDF calls (including OCR inside a PDF) must not race within a process.
_mupdf = RLock()

def serialized(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        with _mupdf:
            return fn(*args, **kwargs)
    return wrapped


MAX_BYTES = 10 * 1024 * 1024
MAX_TEXT = 12000


@serialized
def ocr(image):
    import subprocess
    from PIL import ImageOps
    binary = shutil.which("tesseract") or r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    if image.width * image.height > 24000000:
        raise ValueError("Crop the image to the relevant case first.")
    frame = ImageOps.exif_transpose(image).convert("RGBA")
    from PIL import Image
    background = Image.new("RGB", frame.size, "white")
    background.paste(frame, mask=frame.getchannel("A"))
    background.thumbnail((3000, 3000))
    if background.width < 1100 and background.height < 1500:
        background = background.resize((background.width*2, background.height*2))
    # Use exactly the same OCR engine and English data in both environments.
    # Native Tesseract remains a fallback for custom local installations.
    language = Path(__file__).with_name('tessdata')
    if (language / 'eng.traineddata').is_file() or not Path(binary).is_file():
        import pymupdf
        pix = pymupdf.Pixmap(pymupdf.csRGB, background.width, background.height,
                             background.tobytes(), False)
        encoded = pix.pdfocr_tobytes(language="eng", tessdata=str(language))
        with pymupdf.open(stream=encoded, filetype="pdf") as scan:
            return scan[0].get_text(sort=True)
    stream = io.BytesIO()
    background.save(stream, format="PNG")
    # Pipes avoid writing screenshots and recognized text into temporary files.
    result = subprocess.run([binary, "stdin", "stdout", "-l", "eng"],
                            input=stream.getvalue(), capture_output=True, timeout=15, check=True,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return result.stdout.decode("utf-8")


@serialized
def pdf_text(data):
    import pymupdf
    from PIL import Image
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        if doc.needs_pass:
            raise ValueError("Unlock the PDF before uploading it.")
        if len(doc) > 30:
            raise ValueError("Choose a PDF with up to 30 pages.")
        scanned = 0
        parts = []
        for page in doc:
            text = page.get_text(sort=True).strip()
            if not text and page.get_images():
                scanned += 1
                if scanned > 5:
                    raise ValueError("Use up to five scanned pages per case.")
                scale = min(3, 2400 / max(page.rect.width, page.rect.height))
                pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
                text = ocr(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))
            parts.append(text)
        return "\n".join(parts), bool(scanned)


def office(data, ext):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if len(z.infolist()) > 1500 or sum(f.file_size for f in z.infolist()) > 32000000:
            raise ValueError("Document is too complex. Export the case as text.")
    if ext == "docx":
        from docx import Document
        doc = Document(io.BytesIO(data))
        return "\n".join([p.text for p in doc.paragraphs] +
                         [c.text for table in doc.tables for row in table.rows for c in row.cells])
    from openpyxl import load_workbook
    book = load_workbook(io.BytesIO(data), read_only=True, data_only=True, keep_links=False)
    try:
        if len(book.sheetnames) > 10:
            raise ValueError("Include only the sheets for one case.")
        lines = []
        for sheet in book:
            if (sheet.max_row or 0) > 1000 or (sheet.max_column or 0) > 100:
                raise ValueError("Export a single case from this spreadsheet.")
            for row in sheet.iter_rows(values_only=True):
                lines.append(" ".join(str(v) for v in row if v is not None))
        return "\n".join(lines)
    finally:
        book.close()


def html_text(text):
    from bs4 import BeautifulSoup
    return BeautifulSoup(text, "html.parser").get_text(" ", strip=True)


def read_case(data, ext):
    from PIL import Image
    scanned = False
    if not data or len(data) > MAX_BYTES:
        raise ValueError("Choose a nonempty case file up to 10 MB.")
    if ext == "pdf" or data.startswith(b"%PDF-"):
        text, scanned = pdf_text(data)
    elif ext in {"png", "jpg", "jpeg", "webp", "tif", "tiff", "bmp", "gif"}:
        with Image.open(io.BytesIO(data)) as image:
            if getattr(image, "n_frames", 1) != 1:
                raise ValueError("Choose a single image or export the pages to PDF.")
            text, scanned = ocr(image), True
    elif ext in {"docx", "xlsx"}:
        text = office(data, ext)
    elif ext == "eml":
        message = BytesParser(policy=policy.default).parsebytes(data)
        part = message.get_body(preferencelist=("plain", "html"))
        body = part.get_content() if part else ""
        if part and part.get_content_subtype() == "html":
            body = html_text(body)
        text = str(message.get("subject", "")) + "\n" + body
    else:
        try:
            text = data.decode("utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig")
        except UnicodeError:
            raise ValueError("Unsupported file. Export it as PDF or UTF-8 text.") from None
        if any(ord(c) < 32 and c not in "\r\n\t\f" for c in text):
            raise ValueError("Unsupported file. Try a screenshot, PDF or text export.")
        if ext in ("html", "htm"):
            text = html_text(text)
        elif ext == "json":
            try:
                obj = json.loads(text)
            except json.JSONDecodeError:
                raise ValueError("Invalid JSON file. Check the export.") from None
            if isinstance(obj, dict):
                fields = [obj.get(k) for k in ("subject", "title", "description", "message", "body", "case", "text")]
                text = "\n".join(v for v in fields if isinstance(v, str)) or text
    text = text.strip()
    if not text:
        raise ValueError("No readable text found. Try a clearer screenshot or a text export.")
    if len(text) > MAX_TEXT:
        raise ValueError("Choose a single case with up to 12,000 characters.")
    return {"text": text, "ocr": scanned}
