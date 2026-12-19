"""Ekstraksi dokumen PDF/DOCX/TXT secara lokal + OCR opsional."""
from __future__ import annotations
import io
from dataclasses import dataclass, field, asdict
from pathlib import Path
import config

class DocumentError(Exception):
    pass

@dataclass
class ExtractedDocument:
    filename: str
    file_type: str
    size_bytes: int
    pages: list = field(default_factory=list)      # [{"page": n, "text": str}]
    page_count: int = 0
    metadata: dict = field(default_factory=dict)
    is_scanned: bool = False
    ocr_used: bool = False
    warnings: list = field(default_factory=list)

    @property
    def full_text(self) -> str:
        return "\n\n".join(p["text"] for p in self.pages)

    def to_dict(self):
        d = asdict(self); d["word_count"] = len(self.full_text.split()); return d

def validate_file(filename: str, size_bytes: int) -> None:
    ext = Path(filename).suffix.lower()
    if ext not in config.ALLOWED_EXTENSIONS:
        raise DocumentError(f"Format '{ext}' tidak didukung. Gunakan PDF, DOCX, atau TXT.")
    if size_bytes == 0:
        raise DocumentError("File kosong (0 byte).")
    if size_bytes > config.MAX_FILE_MB * 1024 * 1024:
        raise DocumentError(f"Ukuran file melebihi batas {config.MAX_FILE_MB} MB.")

def _check_magic(ext: str, data: bytes):
    if ext == ".pdf" and not data[:5] == b"%PDF-":
        raise DocumentError("File bukan PDF yang valid.")
    if ext == ".docx" and not data[:2] == b"PK":
        raise DocumentError("File bukan DOCX yang valid.")

def _extract_txt(data: bytes) -> list:
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return [{"page": 1, "text": data.decode(enc)}]
        except UnicodeDecodeError:
            continue
    raise DocumentError("Encoding TXT tidak dapat dibaca.")

def _extract_docx(data: bytes, doc: ExtractedDocument) -> list:
    try:
        import docx  # python-docx; tidak mengeksekusi macro
    except ImportError as e:
        raise DocumentError("python-docx belum terinstal.") from e
    try:
        d = docx.Document(io.BytesIO(data))
    except Exception as e:
        raise DocumentError(f"DOCX tidak dapat dibuka: {e}") from e
    lines = []
    for p in d.paragraphs:
        t = p.text.strip()
        if not t:
            continue
        style = (p.style.name or "").lower() if p.style is not None else ""
        if style.startswith("heading") or style.startswith("judul") or style == "title":
            lines.append(f"## {t}")
        else:
            lines.append(t)
    tables = []
    for ti, tbl in enumerate(d.tables):
        rows = [" | ".join(c.text.strip() for c in r.cells) for r in tbl.rows]
        tables.append({"index": ti + 1, "rows": len(rows)})
    cp = d.core_properties
    doc.metadata = {"author": cp.author or "", "created": str(cp.created or ""),
                    "modified": str(cp.modified or ""), "last_modified_by": cp.last_modified_by or "",
                    "title": cp.title or "", "tables": len(tables)}
    # DOCX tidak memiliki halaman tetap; nomor halaman = 1 (lokasi memakai nomor paragraf)
    doc.warnings.append("DOCX tidak menyimpan nomor halaman; lokasi temuan memakai nomor paragraf.")
    return [{"page": 1, "text": "\n\n".join(lines)}]

def _ocr_page(page, settings) -> str:
    try:
        import pytesseract
        from PIL import Image
    except ImportError:
        raise DocumentError("OCR membutuhkan pytesseract + Tesseract (lihat docs/INSTALL_WINDOWS.md).")
    if settings.get("tesseract_cmd"):
        pytesseract.pytesseract.tesseract_cmd = settings["tesseract_cmd"]
    pix = page.get_pixmap(dpi=300)
    img = Image.open(io.BytesIO(pix.tobytes("png")))
    return pytesseract.image_to_string(img, lang=settings.get("ocr_language", "ind+eng"))

def _extract_pdf(data: bytes, doc: ExtractedDocument, settings: dict) -> list:
    try:
        import fitz  # PyMuPDF
    except ImportError as e:
        raise DocumentError("PyMuPDF belum terinstal (pip install pymupdf).") from e
    try:
        pdf = fitz.open(stream=data, filetype="pdf")
    except Exception as e:
        raise DocumentError(f"PDF tidak dapat dibuka: {e}") from e
    if pdf.needs_pass:
        raise DocumentError("PDF terenkripsi/berpassword.")
    m = pdf.metadata or {}
    doc.metadata = {k: m.get(k, "") for k in ("author", "title", "creator", "producer", "creationDate", "modDate")}
    pages, empty = [], 0
    for i, pg in enumerate(pdf):
        t = pg.get_text("text") or ""
        if len(t.strip()) < 20:
            empty += 1
        pages.append({"page": i + 1, "text": t})
    doc.page_count = len(pages)
    if pages and empty / len(pages) >= 0.6:
        doc.is_scanned = True
        if settings.get("ocr_enabled", True):
            try:
                pages = [{"page": i + 1, "text": _ocr_page(pg, settings)} for i, pg in enumerate(pdf)]
                doc.ocr_used = True
                doc.warnings.append("Teks diperoleh melalui OCR; kesalahan pengenalan karakter dapat memengaruhi analisis.")
            except DocumentError as e:
                doc.warnings.append(f"PDF terdeteksi hasil pemindaian, OCR gagal: {e}")
        else:
            doc.warnings.append("PDF terdeteksi berbasis gambar; OCR dinonaktifkan di Settings.")
    return pages

def extract_document(filename: str, data: bytes, settings: dict | None = None) -> ExtractedDocument:
    settings = settings or config.load_settings()
    validate_file(filename, len(data))
    ext = Path(filename).suffix.lower()
    _check_magic(ext, data)
    doc = ExtractedDocument(filename=Path(filename).name, file_type=ext[1:], size_bytes=len(data))
    if ext == ".txt":
        doc.pages = _extract_txt(data)
    elif ext == ".docx":
        doc.pages = _extract_docx(data, doc)
    else:
        doc.pages = _extract_pdf(data, doc, settings)
    doc.page_count = doc.page_count or len(doc.pages)
    if not doc.full_text.strip():
        raise DocumentError("Tidak ada teks yang dapat diekstraksi dari dokumen"
                            + (" (PDF berbasis gambar; aktifkan/instal OCR)." if doc.is_scanned else "."))
    return doc
