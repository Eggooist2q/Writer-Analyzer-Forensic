"""Segmentasi dokumen: paragraf, kalimat, heading, dan bagian akademik (heuristik)."""
from __future__ import annotations
import re
from core.text_cleaner import clean_text, reflow_pdf_lines

SECTION_PATTERNS = {
    "abstrak": r"^(abstrak|abstract|ringkasan|intisari)\b",
    "pendahuluan": r"^((bab\s+[i1]\b.*)|(\d\.?\s*)?(pendahuluan|introduction|latar belakang))",
    "tinjauan_pustaka": r"^((bab\s+(ii|2)\b.*)|(\d\.?\s*)?(tinjauan pustaka|kajian pustaka|landasan teori|literature review|related work))",
    "metode": r"^((bab\s+(iii|3)\b.*)|(\d\.?\s*)?(metode|metodologi|methods?|methodology|bahan dan metode|metode penelitian))",
    "hasil_pembahasan": r"^((bab\s+(iv|4)\b.*)|(\d\.?\s*)?(hasil|pembahasan|results?|discussion))",
    "kesimpulan": r"^((bab\s+(v|5)\b.*)|(\d\.?\s*)?(kesimpulan|simpulan|penutup|conclusions?|saran))",
    "daftar_pustaka": r"^(daftar pustaka|daftar rujukan|referensi|references|bibliography|pustaka)\b",
}
SECTION_LABELS = {"judul": "Judul", "abstrak": "Abstrak", "pendahuluan": "Pendahuluan",
    "tinjauan_pustaka": "Tinjauan Pustaka", "metode": "Metode Penelitian",
    "hasil_pembahasan": "Hasil dan Pembahasan", "kesimpulan": "Kesimpulan",
    "daftar_pustaka": "Daftar Pustaka", "lainnya": "Tidak dikenali"}

_ABBR = r"(?:dkk|dll|dsb|yth|Prof|Dr|No|Vol|hlm|et al|e\.g|i\.e|vs|Fig|Tab|mg|ml|St)"
_SENT_SPLIT = re.compile(r"(?<!\b" + r")(?<!\b".join(["dkk","dll","dsb","Prof","Dr","No","Vol","hlm","vs","Fig","al"]) + r")(?<=[.!?])\s+(?=[\"'(\[]?[A-Z0-9])")

def split_sentences(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", text).strip()
    if not text: return []
    parts = _SENT_SPLIT.split(text)
    return [p.strip() for p in parts if len(p.strip()) > 1]

def tokenize(text: str) -> list[str]:
    return re.findall(r"[A-Za-zÀ-ÿ]+(?:[-'][A-Za-zÀ-ÿ]+)*", text.lower())

def is_heading(par: str) -> bool:
    s = par.strip()
    if s.startswith("## "): return True
    if len(s) > 120 or len(s.split()) > 14: return False
    if re.search(r"[.,;]$", s): return False
    if re.match(r"^(bab\s+[ivx\d]+|\d+(\.\d+)*\.?\s+[A-Za-z])", s, re.I): return True
    if s.isupper() and len(s) > 3: return True
    return any(re.match(p, s.lower()) for p in SECTION_PATTERNS.values())

def detect_section(heading: str):
    h = heading.lower().lstrip("# ").strip()
    for key, pat in SECTION_PATTERNS.items():
        if re.match(pat, h): return key
    return None

def segment_document(pages: list[dict], file_type: str = "txt") -> dict:
    """Mengembalikan {paragraphs, headings, sections, unrecognized, title}."""
    paragraphs, headings = [], []
    pid = 0
    for pg in pages:
        txt = clean_text(pg["text"])
        if file_type == "pdf":
            txt = reflow_pdf_lines(txt)
        for raw in re.split(r"\n\s*\n", txt):
            raw = raw.strip()
            if not raw: continue
            if is_heading(raw):
                headings.append({"text": raw.lstrip("# ").strip(), "page": pg["page"], "before_paragraph": pid + 1})
                continue
            # paragraf panjang tanpa baris kosong dari TXT: pecah per baris jika tiap baris berupa kalimat
            pid += 1
            paragraphs.append({"id": pid, "page": pg["page"], "text": re.sub(r"\s*\n\s*", " ", raw)})
    # Tentukan judul: heading pertama / paragraf pertama pendek
    title = headings[0]["text"] if headings and headings[0]["before_paragraph"] == 1 else ""
    if not title and paragraphs and len(paragraphs[0]["text"].split()) <= 20:
        title = paragraphs[0]["text"]
    # Assign sections
    current = "lainnya"; hidx = 0
    for p in paragraphs:
        while hidx < len(headings) and headings[hidx]["before_paragraph"] <= p["id"]:
            sec = detect_section(headings[hidx]["text"])
            if sec: current = sec
            hidx += 1
        # deteksi heading inline mis. "Abstrak: ..."
        m = re.match(r"^(abstrak|abstract)\s*[:.\-–]\s*", p["text"], re.I)
        if m: current = "abstrak"
        p["section"] = current
        p["sentences"] = split_sentences(p["text"])
        p["words"] = len(tokenize(p["text"]))
    sections = {}
    for p in paragraphs:
        sections.setdefault(p["section"], []).append(p["id"])
    found = [k for k in SECTION_PATTERNS if k in sections]
    missing = [SECTION_LABELS[k] for k in SECTION_PATTERNS if k not in sections]
    return {"title": title, "paragraphs": paragraphs, "headings": headings, "sections": sections,
            "sections_found": [SECTION_LABELS[k] for k in found], "sections_missing": missing,
            "unrecognized_paragraphs": sections.get("lainnya", [])}
