"""MODULE 6 — Reference Verifier."""
from __future__ import annotations
import re, difflib
from analyzers.common import Indicator, quote

DOI_RE = re.compile(r"\b(10\.\d{4,9}/[^\s\"<>]+)", re.I)
YEAR_RE = re.compile(r"\((\d{4})[a-z]?\)|\b(19\d{2}|20\d{2})[a-z]?\b")
STATUSES = ["Verified", "Partially Verified", "Mismatch", "Not Found", "Unable to Verify"]

def extract_references(seg: dict) -> list[dict]:
    paras = [p for p in seg["paragraphs"] if p["section"] == "daftar_pustaka"]
    refs = []
    for p in paras:
        # Pisahkan jika satu paragraf memuat banyak entri bernomor / baris
        chunks = re.split(r"(?=\[\d+\]\s)|(?<=\.)\s+(?=\d{1,3}\.\s+[A-Z])", p["text"])
        for c in chunks:
            c = c.strip()
            if len(c) >= 25: refs.append({"raw": c, "paragraph": p["id"], "page": p["page"]})
    return refs

def parse_reference(raw: str) -> dict:
    doi = DOI_RE.search(raw); doi = doi.group(1).rstrip(".,;)") if doi else ""
    ym = YEAR_RE.search(raw); year = int(ym.group(1) or ym.group(2)) if ym else None
    first_author = re.match(r"^\s*(?:\[\d+\]|\d+\.)?\s*([A-Z][A-Za-z'\-]+)", raw)
    # judul: teks setelah tahun sampai titik berikutnya (APA) atau dalam tanda kutip (IEEE)
    title = ""
    q = re.search(r'"([^"]{10,})"', raw)
    if q: title = q.group(1)
    elif ym:
        rest = raw[ym.end():].lstrip(").,: ")
        title = re.split(r"\.\s", rest, 1)[0]
    return {"doi": doi, "year": year, "first_author": first_author.group(1) if first_author else "", "title": title.strip(" ."),
            "doi_format_valid": bool(re.fullmatch(r"10\.\d{4,9}/\S+", doi)) if doi else None}

def _sim(a, b):
    a = re.sub(r"\W+", " ", (a or "").lower()).strip(); b = re.sub(r"\W+", " ", (b or "").lower()).strip()
    return difflib.SequenceMatcher(None, a, b).ratio() if a and b else 0.0

def compare(parsed, meta):
    ts = _sim(parsed["title"], meta["title"])
    ya = (parsed["year"] is not None and meta["year"] is not None and abs(parsed["year"] - meta["year"]) <= 1)
    au = bool(parsed["first_author"]) and parsed["first_author"].lower() in [a.lower() for a in meta["authors"]]
    checks = {"title": round(ts, 2), "year_match": ya, "author_match": au}
    score = (ts >= 0.85) + ya + au
    if ts >= 0.85 and score >= 2: status = "Verified"
    elif ts >= 0.6 or score >= 2: status = "Partially Verified"
    else: status = "Mismatch"
    return status, checks

def verify(seg: dict, settings: dict, online: bool, progress=None) -> dict:
    refs = extract_references(seg)
    in_text = len(re.findall(r"\([A-Z][A-Za-z\-]+[^()]{0,40}\d{4}\)|\[\d+\]", " ".join(p["text"] for p in seg["paragraphs"] if p["section"] != "daftar_pustaka")))
    results = []
    from services import crossref_service as cr, openalex_service as oa
    from services.http import HTTPError
    email = settings.get("contact_email", "")
    for i, r in enumerate(refs):
        p = parse_reference(r["raw"]); item = {**r, **p, "status": "Unable to Verify", "matched": None, "checks": {}, "note": ""}
        if progress: progress((i + 1) / max(1, len(refs)))
        if p["doi"] and p["doi_format_valid"] is False:
            item["note"] = "Format DOI tidak valid. "
        if not online:
            item["note"] += "Pemeriksaan online dinonaktifkan."
            results.append(item); continue
        try:
            cands = []
            if p["doi"]:
                for svc in (cr, oa):
                    m = svc.by_doi(p["doi"], email)
                    if m: cands.append(m); break
            if not cands:
                q = p["title"] if len(p["title"]) > 15 else r["raw"]
                cands = cr.search(q, email) + oa.search(q, email)
            if not cands:
                item["status"] = "Not Found"; item["note"] += "Tidak ditemukan di Crossref maupun OpenAlex (bukan berarti palsu; bisa berupa buku, prosiding lokal, atau sumber yang tidak terindeks)."
            else:
                best = max(cands, key=lambda m: _sim(p["title"] or r["raw"], m["title"]))
                st, ch = compare(p, best)
                if p["doi"] and best["doi"].lower() == p["doi"].lower() and st == "Mismatch":
                    item["note"] += "DOI terdaftar tetapi metadata judul/penulis/tahun berbeda. "
                if not p["doi"] and _sim(p["title"] or r["raw"], best["title"]) < 0.5:
                    st = "Not Found"; item["note"] += "Tidak ada kandidat yang cukup mirip."
                item.update(status=st, matched=best, checks=ch)
        except HTTPError as e:
            item["status"] = "Unable to Verify"; item["note"] += f"Gagal menghubungi layanan: {e}"
        results.append(item)
    counts = {s: sum(1 for x in results if x["status"] == s) for s in STATUSES}
    checked = len(results) - counts["Unable to Verify"]
    inds = []
    if results:
        prob = counts["Mismatch"] + counts["Not Found"]
        inds.append(Indicator("reference", "Referensi bermasalah (Mismatch + Not Found)", f"{prob}/{len(results)}",
            None, f"Rincian: {counts}. Sitasi dalam teks terdeteksi: {in_text}. Referensi fiktif/tidak cocok merupakan salah satu kegagalan khas LLM, namun 'Not Found' juga sering terjadi pada buku dan jurnal lokal.",
            "Satu database tidak mencakup semua publikasi; verifikasi manual tetap diperlukan.",
            locations=[{"paragraph": x["paragraph"], "page": x["page"]} for x in results if x["status"] in ("Mismatch", "Not Found")][:30],
            evidence=[quote(x["raw"], 160) for x in results if x["status"] in ("Mismatch", "Not Found")][:4]).to_dict())
    return {"references": results, "counts": counts, "total": len(results), "checked": checked, "online": online,
            "in_text_citations": in_text, "indicators": inds}
