"""
Penyusun dataset otomatis untuk ml/train_model.py.

Struktur folder input (default data/datasets/raw/):
  raw/human/                      teks manusia (.txt/.docx/.pdf)
  raw/ai/<generator>/             keluaran AI apa adanya, mis. raw/ai/gpt-4o/
  raw/ai_edited/<generator>/      teks AI yang disunting manusia
  raw/ai_assisted/<generator>/    teks manusia yang dirapikan AI
  raw/meta.csv (opsional)         kolom: file,group,genre  (file = nama file tanpa folder)

Pasangan topik: beri nama file dengan prefix yang sama + "__", mis.
  human/disolusi_pct_01__andi.docx  dan  ai/gpt-4o/disolusi_pct_01__v1.txt
  -> keduanya ber-group "disolusi_pct_01" (selalu masuk train/test bersama).
Tanpa "__", group = nama file (tanpa ekstensi).

Pemakaian:
  python -m ml.build_dataset
  python -m ml.build_dataset --raw data/datasets/raw --out data/datasets/korpus.csv --min-words 150 --max-words 400 --genre laporan_praktikum
"""
from __future__ import annotations
import argparse, csv, hashlib, re
from collections import Counter, defaultdict
from pathlib import Path
import config
from core.document_processor import extract_document, DocumentError
from core.text_segmenter import segment_document, tokenize

LABEL_DIRS = ("human", "ai", "ai_edited", "ai_assisted")
SKIP_SECTIONS = {"daftar_pustaka", "judul"}

_MD = [
    (re.compile(r"```.*?```", re.S), " "),                 # blok kode
    (re.compile(r"^\s{0,3}#{1,6}\s*", re.M), ""),          # heading markdown
    (re.compile(r"\s#{2,6}\s+"), "\n\n"),                  # sisa heading di tengah baris
    (re.compile(r"\*\*(.+?)\*\*|__(.+?)__"), r"\1\2"),     # tebal
    (re.compile(r"(?<!\w)\*(?!\s)(.+?)(?<!\s)\*(?!\w)"), r"\1"),  # miring
    (re.compile(r"^\s*[-*•▪●]\s+", re.M), ""),              # bullet
    (re.compile(r"^\s*\d{1,2}[.)]\s+(?=[A-Z])", re.M), ""), # daftar bernomor
    (re.compile(r"^\s*>\s?", re.M), ""),                    # blockquote
    (re.compile(r"\[([^\]]+)\]\([^)]+\)"), r"\1"),          # link
    (re.compile(r"`([^`]+)`"), r"\1"),
    (re.compile(r"^\s*\|.*\|\s*$", re.M), ""),              # tabel markdown
    (re.compile(r"^\s*(-{3,}|\*{3,}|_{3,})\s*$", re.M), ""), # garis
    (re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2705]"), ""),  # emoji
]
_CHATBOT = re.compile(r"^(tentu|baik|berikut (adalah|ini)|semoga (membantu|bermanfaat)|apakah anda ingin|jika anda (ingin|membutuhkan)|sure|here is|i hope this)\b.*$", re.I | re.M)
_BAB = re.compile(r"^\s*(bab\s+[ivx\d]+.*|halaman\s+\d+|\d{1,4})\s*$", re.I | re.M)

def strip_markdown(text: str) -> str:
    for pat, rep in _MD:
        text = pat.sub(rep, text)
    text = _CHATBOT.sub("", text)      # kalimat pembuka/penutup chatbot
    text = _BAB.sub("", text)
    return text

def group_of(path: Path, meta: dict) -> str:
    if path.name in meta and meta[path.name].get("group"):
        return meta[path.name]["group"]
    stem = path.stem
    return stem.split("__", 1)[0] if "__" in stem else stem

def chunk_paragraphs(paras: list[str], min_w: int, max_w: int) -> list[str]:
    """Gabungkan paragraf berurutan menjadi potongan min_w..max_w kata; paragraf terlalu panjang dipecah per kalimat."""
    out, buf, n = [], [], 0
    def flush():
        nonlocal buf, n
        if n >= min_w: out.append(" ".join(buf))
        buf, n = [], 0
    for p in paras:
        wc = len(p.split())
        if wc > max_w:
            flush()
            sents = re.split(r"(?<=[.!?])\s+", p); sb, sn = [], 0
            for s in sents:
                sw = len(s.split())
                if sn + sw > max_w and sn >= min_w:
                    out.append(" ".join(sb)); sb, sn = [], 0
                sb.append(s); sn += sw
            if sn >= min_w: out.append(" ".join(sb))
            continue
        if n + wc > max_w: flush()
        buf.append(p); n += wc
    flush()
    return out

def read_meta(raw: Path) -> dict:
    mp = raw / "meta.csv"
    if not mp.exists(): return {}
    with mp.open(encoding="utf-8-sig") as f:
        return {r["file"].strip(): r for r in csv.DictReader(f) if r.get("file")}

def build(raw: Path, out: Path, min_w=150, max_w=400, genre="", lang="id", settings=None) -> dict:
    settings = settings or config.load_settings()
    meta = read_meta(raw)
    rows, seen, log = [], set(), []
    for label in LABEL_DIRS:
        base = raw / label
        if not base.exists(): continue
        for path in sorted(base.rglob("*")):
            if path.suffix.lower() not in config.ALLOWED_EXTENSIONS or not path.is_file(): continue
            rel = path.relative_to(base)
            generator = rel.parts[0] if (label != "human" and len(rel.parts) > 1) else ""
            try:
                doc = extract_document(path.name, path.read_bytes(), settings)
            except DocumentError as e:
                log.append(f"LEWATI {path.name}: {e}"); continue
            pages = [{"page": p["page"], "text": strip_markdown(p["text"])} for p in doc.pages]
            seg = segment_document(pages, doc.file_type)
            paras = [p["text"] for p in seg["paragraphs"]
                     if p["section"] not in SKIP_SECTIONS and p["words"] >= 15
                     and not re.search(r"\b(19|20)\d{2}\b.*\b(jurnal|journal|vol|doi|press|penerbit)\b", p["text"], re.I)]
            chunks = chunk_paragraphs(paras, min_w, max_w)
            g = group_of(path, meta)
            m = meta.get(path.name, {})
            added = 0
            for c in chunks:
                c = re.sub(r"\s+", " ", c).strip()
                h = hashlib.md5(" ".join(tokenize(c)).encode()).hexdigest()
                if h in seen: continue
                seen.add(h)
                rows.append({"text": c, "label": label, "group": g, "generator": generator,
                             "genre": m.get("genre") or genre, "lang": lang, "source_file": f"{label}/{rel.as_posix()}",
                             "words": len(c.split())})
                added += 1
            log.append(f"{label}/{rel.as_posix()}: {added} sampel (group={g})")
    out.parent.mkdir(parents=True, exist_ok=True)
    cols = ["text", "label", "group", "generator", "genre", "lang", "source_file", "words"]
    with out.open("w", encoding="utf-8", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=cols); wr.writeheader(); wr.writerows(rows)
    return {"rows": len(rows), "log": log, "summary": summarize(rows)}

def summarize(rows) -> dict:
    lab = Counter(r["label"] for r in rows)
    gen = Counter(r["generator"] or "-" for r in rows if r["label"] != "human")
    n_h = lab.get("human", 0); n_ai = sum(v for k, v in lab.items() if k != "human")
    groups = defaultdict(set)
    for r in rows: groups[r["group"]].add("human" if r["label"] == "human" else "ai")
    paired = sum(1 for s in groups.values() if len(s) == 2)
    warnings = []
    if n_h < 200 or n_ai < 200: warnings.append(f"Sampel < 200 per kelas (manusia {n_h}, AI {n_ai}): model akan berstatus Experimental.")
    if n_h and n_ai and max(n_h, n_ai) / min(n_h, n_ai) > 1.5: warnings.append("Kelas tidak seimbang (rasio > 1,5). Tambah sampel kelas yang lebih sedikit.")
    if len(gen) < 3: warnings.append(f"Hanya {len(gen)} generator AI. Disarankan minimal 3 agar uji lintas model bermakna.")
    if groups and paired / len(groups) < 0.3: warnings.append(f"Hanya {paired}/{len(groups)} group yang punya pasangan manusia–AI bertopik sama; model berisiko belajar topik, bukan gaya.")
    md_left = sum(1 for r in rows if re.search(r"\*\*|##|^- ", r["text"]))
    if md_left: warnings.append(f"{md_left} sampel masih mengandung sisa markdown; periksa manual.")
    if len(groups) < 20: warnings.append(f"Hanya {len(groups)} group. Pembagian train/test per group butuh lebih banyak dokumen sumber.")
    return {"per_label": dict(lab), "per_generator": dict(gen), "human": n_h, "ai_total": n_ai,
            "groups": len(groups), "paired_groups": paired, "warnings": warnings}

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Susun korpus.csv dari folder raw/")
    ap.add_argument("--raw", default=str(config.DATASET_DIR / "raw"))
    ap.add_argument("--out", default=str(config.DATASET_DIR / "korpus.csv"))
    ap.add_argument("--min-words", type=int, default=150); ap.add_argument("--max-words", type=int, default=400)
    ap.add_argument("--genre", default=""); ap.add_argument("--lang", default="id")
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args()
    raw = Path(a.raw)
    if not raw.exists():
        for d in LABEL_DIRS: (raw / d).mkdir(parents=True, exist_ok=True)
        print(f"Folder {raw} belum ada; struktur kosong sudah dibuat. Isi folder human/, ai/<generator>/, dst. lalu jalankan lagi."); raise SystemExit(0)
    res = build(raw, Path(a.out), a.min_words, a.max_words, a.genre, a.lang)
    if a.verbose: print("\n".join(res["log"]))
    s = res["summary"]
    print(f"\nTersimpan: {a.out}  ({res['rows']} sampel)")
    print(f"Per label    : {s['per_label']}"); print(f"Per generator: {s['per_generator']}")
    print(f"Group        : {s['groups']} (berpasangan manusia–AI: {s['paired_groups']})")
    for wmsg in s["warnings"]: print("PERINGATAN:", wmsg)
    print("\nLangkah berikutnya: python -m ml.train_model --data", a.out)
