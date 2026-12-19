"""Pembersihan teks: membuang karakter tak relevan, mempertahankan tanda baca & batas paragraf."""
import re, unicodedata

_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b-\u200f\ufeff]")
_HYPHEN_BREAK = re.compile(r"(\w)-\n(\w)")
_PAGE_NUM = re.compile(r"^\s*(\d{1,4}|page \d+|halaman \d+)\s*$", re.I)

def clean_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _CTRL.sub("", text)
    text = text.replace("\u2018", "'").replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    text = _HYPHEN_BREAK.sub(r"\1\2", text)
    lines = [l.rstrip() for l in text.split("\n") if not _PAGE_NUM.match(l)]
    text = "\n".join(lines)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()

def reflow_pdf_lines(text: str) -> str:
    """Gabungkan baris PDF yang terpotong menjadi paragraf (baris kosong = batas paragraf)."""
    out, buf = [], []
    for line in text.split("\n"):
        s = line.strip()
        if not s:
            if buf: out.append(" ".join(buf)); buf = []
            continue
        if buf and re.search(r"[.!?:]$", buf[-1]) and (s[:1].isupper() or s.startswith("##")) and len(buf[-1]) < 60:
            out.append(" ".join(buf)); buf = []
        buf.append(s)
    if buf: out.append(" ".join(buf))
    return "\n\n".join(out)
