"""Laporan PDF (ReportLab) — desain visual: cover ringkasan, gauge skor, bar kategori, kartu indikator & paragraf."""
import io
from xml.sax.saxutils import escape
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak,
                                KeepTogether, Flowable, CondPageBreak)
from reports.report_content import METHOD, section_label

# ---------- Palet ----------
NAVY = colors.HexColor("#0F1E3D"); BLUE = colors.HexColor("#2F6FED"); INK = colors.HexColor("#1F2A44")
MUTED = colors.HexColor("#6B7489"); LINE = colors.HexColor("#E3E7EF"); SOFT = colors.HexColor("#F5F7FB")
GREEN = colors.HexColor("#2E9E5B"); YELLOW = colors.HexColor("#E0A800"); RED = colors.HexColor("#D64545"); GRAY = colors.HexColor("#8A93A6")
LEVEL_COLOR = {"low": GREEN, "mid": YELLOW, "high": RED, "none": GRAY}
LEVEL_SOFT = {"low": "#E7F5EC", "mid": "#FFF6DB", "high": "#FDE8E8", "none": "#EEF0F4"}
IND_COLOR = {"rendah": GREEN, "sedang": YELLOW, "tinggi": RED, "info": GRAY}
PRIO_COLOR = {"tinggi": RED, "sedang": colors.HexColor("#F08A24"), "rendah": YELLOW}
CAT_ID = {"linguistic": "Linguistik", "structural": "Struktur", "content": "Substansi", "consistency": "Konsistensi",
          "reference": "Referensi", "ml": "Classifier ML"}
CAT_DESC = {"linguistic": "Kalimat, kosakata, frasa & kata transisi", "structural": "Pola paragraf, pembuka & penutup",
            "content": "Data, sitasi, kedalaman & pengulangan isi", "consistency": "Perubahan gaya antarbagian"}
CAT_ORDER = ["linguistic", "structural", "content", "consistency", "reference"]

def _hex(c): return "#%02x%02x%02x" % tuple(int(v * 255) for v in (c.red, c.green, c.blue))

# ---------- Styles ----------
_ss = getSampleStyleSheet()
def S(name, **kw):
    base = dict(fontName="Helvetica", fontSize=9.2, leading=12.8, textColor=INK); base.update(kw)
    return ParagraphStyle(name, parent=_ss["Normal"], **base)
H1 = S("H1", fontName="Helvetica-Bold", fontSize=15, leading=19, textColor=NAVY, spaceBefore=4, spaceAfter=8)
H2 = S("H2", fontName="Helvetica-Bold", fontSize=10.5, leading=13.5, textColor=NAVY)
N = S("N"); SM = S("SM", fontSize=8, leading=10.5, textColor=MUTED); SMI = S("SMI", fontSize=8.3, leading=11, textColor=INK, fontName="Helvetica-Oblique")
WH = S("WH", textColor=colors.white); LBL = S("LBL", fontSize=7.5, leading=9, textColor=MUTED, fontName="Helvetica-Bold")
BIG = S("BIG", fontName="Helvetica-Bold", fontSize=17, leading=20, textColor=NAVY)

def P(t, st=N): return Paragraph(escape(str(t)), st)
def PH(t, st=N): return Paragraph(t, st)  # sudah ber-markup

def chip(text, color, soft=None):
    soft = soft or "#FFFFFF"
    return f"<font backColor='{soft}' color='{_hex(color)}'><b>&nbsp;{escape(text)}&nbsp;</b></font>"

# ---------- Flowables ----------
class Gauge(Flowable):
    """Bar horizontal 0–1 dengan zona rendah/sedang/tinggi dan penanda skor."""
    def __init__(self, score, low, high, width=15.5 * cm, height=1.5 * cm):
        super().__init__(); self.score, self.low, self.high, self.w, self.h = score, low, high, width, height
    def wrap(self, *a): return self.w, self.h
    def draw(self):
        c = self.canv; y = 0.55 * cm; bh = 0.32 * cm; W = self.w
        for a, b, col in ((0, self.low, "#CFEBDA"), (self.low, self.high, "#FBE7B0"), (self.high, 1, "#F6CACA")):
            c.setFillColor(colors.HexColor(col)); c.rect(a * W, y, (b - a) * W, bh, stroke=0, fill=1)
        c.setFont("Helvetica", 7); c.setFillColor(MUTED)
        for v in (0, self.low, self.high, 1):
            c.drawCentredString(v * W, y - 0.35 * cm, f"{v:.2f}".rstrip("0").rstrip(".") if v not in (0, 1) else str(int(v)))
        c.setFont("Helvetica-Bold", 7); c.setFillColor(GREEN); c.drawCentredString(self.low / 2 * W, y + bh + 0.12 * cm, "RENDAH")
        c.setFillColor(colors.HexColor("#A07800")); c.drawCentredString((self.low + self.high) / 2 * W, y + bh + 0.12 * cm, "SEDANG")
        c.setFillColor(RED); c.drawCentredString((self.high + 1) / 2 * W, y + bh + 0.12 * cm, "TINGGI")
        if self.score is not None:
            x = max(0, min(1, self.score)) * W
            c.setFillColor(NAVY); c.setStrokeColor(colors.white); c.setLineWidth(1.5)
            c.circle(x, y + bh / 2, 0.22 * cm, stroke=1, fill=1)

class ScoreBar(Flowable):
    def __init__(self, score, width=6.2 * cm, height=0.34 * cm):
        super().__init__(); self.s, self.w, self.h = score, width, height
    def wrap(self, *a): return self.w, self.h
    def draw(self):
        c = self.canv; c.setFillColor(colors.HexColor("#EDF0F5")); c.roundRect(0, 0, self.w, self.h, self.h / 2, stroke=0, fill=1)
        if self.s is None: return
        col = GREEN if self.s < 0.33 else YELLOW if self.s < 0.66 else RED
        c.setFillColor(col); c.roundRect(0, 0, max(self.h, self.s * self.w), self.h, self.h / 2, stroke=0, fill=1)

# ---------- Komponen ----------
def card(rows, accent=None, bg=SOFT, pad=8, width=17 * cm):
    """rows: list of flowables (satu kolom). accent = warna strip kiri."""
    data = [[r] for r in rows]
    t = Table(data, colWidths=[width])
    st = [("BACKGROUND", (0, 0), (-1, -1), bg), ("LEFTPADDING", (0, 0), (-1, -1), pad + (4 if accent else 0)),
          ("RIGHTPADDING", (0, 0), (-1, -1), pad), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
          ("TOPPADDING", (0, 0), (-1, 0), pad), ("BOTTOMPADDING", (0, -1), (-1, -1), pad)]
    if accent is not None: st.append(("LINEBEFORE", (0, 0), (0, -1), 4, accent))
    t.setStyle(TableStyle(st)); return t

def kpi_tiles(items, width=17 * cm):
    KS = S("ks", fontSize=7.5, leading=19, textColor=MUTED)
    cells = [[PH(f"<b>{escape(k.upper())}</b><br/>"
                 f"<font size=15 color='{_hex(NAVY)}'><b>{escape(str(v))}</b></font>", KS) for k, v in items]]
    t = Table(cells, colWidths=[width / len(items)] * len(items))
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), SOFT), ("LINEAFTER", (0, 0), (-2, -1), 2, colors.white),
                           ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8), ("LEFTPADDING", (0, 0), (-1, -1), 10)]))
    return t

def category_table(r):
    rows = [[PH("<b>Kategori</b>", SM), PH("<b>Skor karakteristik</b>", SM), "", PH("<b>Bobot</b>", SM), PH("<b>Dinilai</b>", SM)]]
    wu = r["evaluation"].get("weights_used", {})
    for k in ("linguistic", "structural", "content", "consistency"):
        v = r["category_scores"].get(k, {}); s = v.get("score")
        rows.append([PH(f"<b>{CAT_ID[k]}</b><br/><font size=7.5 color='{_hex(MUTED)}'>{CAT_DESC[k]}</font>", N),
                     ScoreBar(s), PH("<b>-</b>" if s is None else f"<b>{s:.2f}</b>", N),
                     P(f"{wu.get(k, 0):.2f}" if k in wu else "tidak dipakai", SM), P(f"{v.get('n_scored', 0)} indikator", SM)])
    t = Table(rows, colWidths=[5.6 * cm, 6.6 * cm, 1.3 * cm, 1.8 * cm, 1.7 * cm])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE),
                           ("TOPPADDING", (0, 1), (-1, -1), 7), ("BOTTOMPADDING", (0, 1), (-1, -1), 7)]))
    return t

def indicator_card(i):
    col = IND_COLOR.get(i.get("level", "info"), GRAY)
    lvl = "konteks" if i["score"] is None else f"{i['level']} · {i['score']:.2f}"
    head = Table([[PH(f"<b>{escape(i['name'])}</b>", H2), PH(chip(lvl.upper(), col, "#FFFFFF"), S("r", alignment=2, fontSize=7.5))]],
                 colWidths=[12.6 * cm, 3.6 * cm])
    head.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    rows = [head, PH(f"<font color='{_hex(MUTED)}'>Nilai terukur:</font> <b>{escape(str(i['value']))}</b> {escape(i.get('unit',''))}", N),
            P(i["interpretation"], N)]
    for q in i.get("evidence", [])[:2]:
        rows.append(PH(f"<font color='{_hex(BLUE)}'><b>“</b></font> {escape(q)}", SMI))
    if i.get("locations"):
        locs = ", ".join(f"P{l.get('paragraph')}" for l in i["locations"][:18]) + (" …" if len(i["locations"]) > 18 else "")
        rows.append(PH(f"<font color='{_hex(MUTED)}'><b>Lokasi:</b></font> {escape(locs)}", SM))
    rows.append(PH(f"<font color='{_hex(MUTED)}'><b>Keterbatasan:</b> {escape(i['limitation'])}</font>", SM))
    return KeepTogether([card(rows, accent=col, bg=colors.white if i["score"] is None else SOFT), Spacer(1, 6)])

def context_table(inds):
    rows = [[PH("<b>Indikator konteks</b>", SM), PH("<b>Nilai</b>", SM), PH("<b>Keterangan</b>", SM)]]
    for i in inds:
        rows.append([P(i["name"], SM), P(str(i["value"])[:120], SM), P(i["interpretation"][:260], SM)])
    t = Table(rows, colWidths=[4.6 * cm, 4.2 * cm, 8.2 * cm], repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), SOFT), ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    return t

def paragraph_card(f):
    col = PRIO_COLOR.get(f["priority"], YELLOW)
    chips = " ".join(chip(CAT_ID.get(c, c), NAVY, "#E8EEFC") for c in sorted({x["category"] for x in f["flags"]}))
    rows = [PH(f"<b>Paragraf {f['paragraph']}</b> <font color='{_hex(MUTED)}' size=8>· hal {f['page']} · {escape(section_label(f['section']))}</font>"
               f"&nbsp;&nbsp;{chip('PRIORITAS ' + f['priority'].upper(), col)}", N),
            PH(chips, S("c", fontSize=7.5, leading=11)),
            PH("<br/>".join("• " + escape(x["indicator"]) for x in f["flags"][:6]), SM),
            PH(f"<font color='{_hex(BLUE)}'><b>“</b></font> {escape(f['excerpt'])}", SMI)]
    return KeepTogether([card(rows, accent=col), Spacer(1, 6)])

# ---------- Builder ----------
def build_pdf(r) -> bytes:
    buf = io.BytesIO(); e = r["evaluation"]; d = r["document"]; key = e.get("level_key", "none")
    th = {"low": 0.35, "high": 0.60}
    try:
        import config; th = config.load_settings()["thresholds"]
    except Exception: pass
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2.2 * cm, bottomMargin=1.8 * cm,
                            title="Laporan AI Writing Forensic Analyzer", author="AI Writing Forensic Analyzer")
    def first(c, _d):
        c.saveState(); c.setFillColor(NAVY); c.rect(0, A4[1] - 6.2 * cm, A4[0], 6.2 * cm, stroke=0, fill=1)
        c.setFillColor(BLUE); c.rect(0, A4[1] - 6.35 * cm, A4[0], 0.15 * cm, stroke=0, fill=1)
        c.setFillColor(colors.HexColor("#9FB4E8")); c.setFont("Helvetica-Bold", 8.5)
        c.drawString(2 * cm, A4[1] - 1.6 * cm, "AI WRITING FORENSIC ANALYZER")
        c.setFillColor(colors.white); c.setFont("Helvetica-Bold", 22); c.drawString(2 * cm, A4[1] - 2.8 * cm, "Laporan Analisis Tulisan")
        c.setFont("Helvetica", 10.5); c.setFillColor(colors.HexColor("#D5DEF2"))
        c.drawString(2 * cm, A4[1] - 3.6 * cm, "Skrining awal indikasi keterlibatan AI dalam penulisan")
        c.setFont("Helvetica", 9); fn = d["filename"] if len(d["filename"]) < 70 else d["filename"][:67] + "…"
        c.drawString(2 * cm, A4[1] - 4.8 * cm, f"Dokumen: {fn}")
        c.drawString(2 * cm, A4[1] - 5.35 * cm, f"Dianalisis: {r['analyzed_at'].replace('T', ' ')}   ·   Versi {r['app_version']}")
        footer(c, _d); c.restoreState()
    def footer(c, _d):
        c.saveState(); c.setStrokeColor(LINE); c.line(2 * cm, 1.35 * cm, A4[0] - 2 * cm, 1.35 * cm)
        c.setFont("Helvetica", 7.3); c.setFillColor(MUTED)
        c.drawString(2 * cm, 0.95 * cm, "Skrining awal berbasis indikator — bukan bukti kepenulisan")
        c.drawRightString(A4[0] - 2 * cm, 0.95 * cm, f"Halaman {_d.page}"); c.restoreState()
    def later(c, _d):
        c.saveState(); c.setFillColor(NAVY); c.rect(0, A4[1] - 0.35 * cm, A4[0], 0.35 * cm, stroke=0, fill=1)
        c.setFont("Helvetica-Bold", 7.5); c.setFillColor(MUTED); c.drawString(2 * cm, A4[1] - 1.2 * cm, "LAPORAN ANALISIS TULISAN")
        c.setFont("Helvetica", 7.5); c.drawRightString(A4[0] - 2 * cm, A4[1] - 1.2 * cm, d["filename"][:60]); c.restoreState(); footer(c, _d)

    E = [Spacer(1, 4.6 * cm)]
    # ---- Kartu verdict ----
    lc = LEVEL_COLOR[key]
    score_txt = "—" if e.get("score") is None else f"{e['score']:.2f}"
    VL = S("vl", fontSize=8, leading=30, textColor=MUTED); VR = S("vr", fontSize=8, leading=32, textColor=MUTED, alignment=2)
    verdict = Table([[PH(f"<b>HASIL KESELURUHAN</b><br/>"
                         f"<font size=22 color='{_hex(lc)}'><b>{escape(e['level'])}</b></font>", VL),
                      PH(f"<b>SKOR INDIKASI</b><br/>"
                         f"<font size=26 color='{_hex(NAVY)}'><b>{score_txt}</b></font><font size=9> / 1</font>", VR)],
                     [Gauge(e.get("score"), th["low"], th["high"]), ""]], colWidths=[11 * cm, 6 * cm])
    verdict.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(LEVEL_SOFT[key])), ("SPAN", (0, 1), (1, 1)),
                                 ("LINEBEFORE", (0, 0), (0, -1), 5, lc), ("LEFTPADDING", (0, 0), (-1, -1), 14), ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                                 ("TOPPADDING", (0, 0), (-1, 0), 12), ("BOTTOMPADDING", (0, 1), (-1, 1), 10), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    E += [verdict, Spacer(1, 4)]
    E.append(P("Skor indikasi bukan probabilitas bahwa dokumen dibuat AI, melainkan ringkasan berbobot dari indikator karakteristik tulisan.", SM))
    for x in e.get("reasons", []): E.append(PH(f"<font color='{_hex(MUTED)}'>ⓘ {escape(x)}</font>", SM))
    E.append(Spacer(1, 10))
    pf = r["evidence"]["paragraph_findings"]
    n_hi = sum(1 for f in pf if f["priority"] == "tinggi"); n_mid = sum(1 for f in pf if f["priority"] == "sedang")
    E.append(kpi_tiles([("Kata dianalisis", f"{d['analyzed_word_count']:,}".replace(",", ".")), ("Paragraf", d["paragraph_count"]),
                        ("Paragraf ditandai", len(pf)), ("Prioritas tinggi/sedang", f"{n_hi} / {n_mid}")]))
    E.append(Spacer(1, 14))
    E.append(P("Skor per kategori", H1)); E.append(category_table(r)); E.append(Spacer(1, 12))
    # ---- Temuan utama ----
    top = sorted([i for i in r["evidence"]["indicators"] if i.get("score") is not None and i["score"] >= 0.33], key=lambda i: -i["score"])[:5]
    E.append(P("Temuan utama", H1))
    if top:
        rows = [[PH(f"<font color='white'><b>{i['score']:.2f}</b></font>", S("x", fontSize=9, alignment=1, backColor=IND_COLOR[i['level']], borderPadding=3)),
                 PH(f"<b>{escape(i['name'])}</b> <font color='{_hex(MUTED)}' size=7.5>· {CAT_ID.get(i['category'], i['category'])}</font><br/>"
                    f"<font size=8>{escape(i['interpretation'][:210])}{'…' if len(i['interpretation']) > 210 else ''}</font>", N)] for i in top]
        t = Table(rows, colWidths=[1.6 * cm, 15.4 * cm])
        t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
                               ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
        E.append(t)
    else:
        E.append(card([P("Tidak ada indikator dengan skor sedang atau tinggi. Karakteristik tulisan tidak menunjukkan pola yang menonjol.", N)], accent=GREEN))
    # ---- Informasi dokumen ----
    E.append(CondPageBreak(6 * cm)); E.append(Spacer(1, 8)); E.append(P("Informasi dokumen", H1))
    sf = " ".join(chip(s, GREEN, "#E7F5EC") for s in r["segmentation"]["sections_found"]) or "-"
    sm = " ".join(chip(s, GRAY, "#EEF0F4") for s in r["segmentation"]["sections_missing"]) or "-"
    info = [("Nama file", escape(d["filename"])), ("Tipe · ukuran · halaman", f"{d['file_type'].upper()} · {d['size_bytes']/1024:.1f} KB · {d['page_count']} halaman"),
            ("OCR", "Ya" if d.get("ocr_used") else "Tidak"), ("Bagian dikenali", sf), ("Bagian tidak dikenali", sm)]
    t = Table([[PH(f"<b>{a}</b>", SM), PH(b, S("v", fontSize=8.5, leading=13))] for a, b in info], colWidths=[4.5 * cm, 12.5 * cm])
    t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    E.append(t)

    # ---- Detail per kategori ----
    num = 1
    for k in CAT_ORDER:
        inds = [i for i in r["evidence"]["indicators"] if i["category"] == k]
        if k == "reference" and not r["reference"].get("total"): continue
        E.append(CondPageBreak(9 * cm)); E.append(Spacer(1, 10))
        sc = r["category_scores"].get(k, {}).get("score")
        sub = "" if sc is None else f"  <font size=10 color='{_hex(MUTED)}'>skor {sc:.2f}</font>"
        E.append(PH(f"{num}. Analisis {CAT_ID[k]}{sub}", H1)); num += 1
        if k in CAT_DESC: E.append(P(CAT_DESC[k], SM)); E.append(Spacer(1, 6))
        if not inds:
            E.append(card([P("Tidak ada indikator: modul nonaktif atau teks tidak memadai.", N)])); continue
        for i in [i for i in inds if i["score"] is not None]: E.append(indicator_card(i))
        ctx = [i for i in inds if i["score"] is None]
        if ctx: E += [Spacer(1, 2), context_table(ctx)]
        if k == "reference":
            refs = [x for x in r["reference"].get("references", []) if x["status"] != "Verified"][:40]
            if refs:
                rows = [["P", "Status", "Referensi", "Catatan"]] + [[str(x["paragraph"]), x["status"], P(x["raw"][:200], SM), P(x["note"][:160], SM)] for x in refs]
                t = Table(rows, colWidths=[1 * cm, 2.8 * cm, 8.2 * cm, 5 * cm], repeatRows=1)
                t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                                       ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
                E.append(t)
    # ---- Classifier ----
    ml = r["ml"]
    if ml.get("probability") is not None or ml.get("status") not in ("Tidak digunakan",):
        E.append(CondPageBreak(5 * cm)); E.append(P(f"{num}. Classifier ML", H1)); num += 1
        E.append(card([PH(f"<b>Status:</b> {escape(ml['status'])} &nbsp; <b>Label:</b> {escape(str(ml.get('label')))}" +
                          (f" &nbsp; <b>p =</b> {ml['probability']:.2f}" if ml.get("probability") is not None else ""), N),
                       P(ml.get("message", ""), SM)], accent=BLUE))
    # ---- Paragraf ----
    E.append(CondPageBreak(9 * cm)); E.append(Spacer(1, 10)); E.append(P(f"{num}. Paragraf yang perlu diperiksa", H1)); num += 1
    legend = " ".join(chip(f"PRIORITAS {p.upper()}", PRIO_COLOR[p]) + f" <font size=7.5 color='{_hex(MUTED)}'>{t}</font>&nbsp;&nbsp;"
                      for p, t in (("tinggi", "≥3 kategori"), ("sedang", "2 kategori"), ("rendah", "1 kategori")))
    E.append(PH(legend, S("lg", fontSize=8, leading=12))); E.append(Spacer(1, 8))
    if not pf: E.append(card([P("Tidak ada paragraf yang ditandai.", N)], accent=GREEN))
    for f in pf[:60]: E.append(paragraph_card(f))
    if len(pf) > 60: E.append(P(f"… dan {len(pf) - 60} paragraf lain (lihat CSV per paragraf).", SM))
    # ---- Penutup ----
    E.append(CondPageBreak(8 * cm)); E.append(P(f"{num}. Kesimpulan", H1)); num += 1
    E.append(card([PH(f"Berdasarkan indikator yang dapat diukur, dokumen ini berada pada kategori <b><font color='{_hex(lc)}'>{escape(e['level'])}</font></b>. "
                      "Kategori ini menunjukkan sejauh mana karakteristik tulisan menyerupai pola yang umum pada teks hasil AI, "
                      "<b>bukan bukti</b> bahwa dokumen dibuat AI. Mulailah telaah manual dari paragraf berprioritas tinggi.", N)], accent=lc,
                  bg=colors.HexColor(LEVEL_SOFT[key])))
    E.append(Spacer(1, 10)); E.append(P(f"{num}. Keterbatasan", H1)); num += 1
    E.append(PH("<br/>".join("• " + escape(x) for x in r["limitations"]), S("lim", fontSize=8.6, leading=12.5)))
    E.append(Spacer(1, 10)); E.append(P(f"{num}. Metodologi", H1)); E.append(P(METHOD, SM))
    doc.build(E, onFirstPage=first, onLaterPages=later)
    return buf.getvalue()
