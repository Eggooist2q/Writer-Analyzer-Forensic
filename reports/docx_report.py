"""Laporan DOCX (python-docx)."""
import io
from docx import Document
from docx.shared import Pt, RGBColor
from reports.report_content import CAT, METHOD, summary_lines, section_label

def build_docx(r) -> bytes:
    d = Document(); st = d.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(10)
    t = d.add_heading("Laporan Analisis Forensik Tulisan", 0)
    d.add_paragraph("Skrining awal indikasi keterlibatan AI dalam penulisan")
    doc = r["document"]; d.add_paragraph(f"Dokumen: {doc['filename']}\nDianalisis: {r['analyzed_at']} | Versi {r['app_version']}")
    p = d.add_paragraph(r["disclaimer"]); p.runs[0].italic = True; d.add_page_break()
    d.add_heading("2. Informasi Dokumen", 1)
    tb = d.add_table(rows=0, cols=2); tb.style = "Light Grid Accent 1"
    for a, b in [("Nama file", doc["filename"]), ("Tipe", doc["file_type"].upper()), ("Halaman", doc["page_count"]), ("Kata dianalisis", doc["analyzed_word_count"]),
                 ("Paragraf", doc["paragraph_count"]), ("OCR", "Ya" if doc["ocr_used"] else "Tidak"), ("Bagian dikenali", ", ".join(r["segmentation"]["sections_found"]) or "-"),
                 ("Bagian tidak dikenali", ", ".join(r["segmentation"]["sections_missing"]) or "-")]:
        c = tb.add_row().cells; c[0].text = str(a); c[1].text = str(b)
    d.add_heading("3. Ringkasan Eksekutif", 1)
    for x in summary_lines(r): d.add_paragraph(x, style="List Bullet")
    d.add_heading("4. Metodologi Analisis", 1); d.add_paragraph(METHOD)
    d.add_heading("5. Ringkasan Hasil", 1)
    tb = d.add_table(rows=1, cols=3); tb.style = "Light Grid Accent 1"; tb.rows[0].cells[0].text, tb.rows[0].cells[1].text, tb.rows[0].cells[2].text = "Komponen", "Skor", "Bobot"
    for k, v in r["evaluation"]["components"].items():
        c = tb.add_row().cells; c[0].text = k; c[1].text = f"{v:.2f}"; c[2].text = f"{r['evaluation']['weights_used'].get(k,0):.2f}"
    for key, title in CAT:
        d.add_heading(title, 1); inds = [i for i in r["evidence"]["indicators"] if i["category"] == key]
        if not inds: d.add_paragraph("Tidak ada indikator (modul nonaktif, teks tidak memadai, atau tidak ada data).")
        for i in inds:
            d.add_heading(f"{i['name']}: {i['value']}" + (f" [skor {i['score']:.2f} — {i['level']}]" if i["score"] is not None else " [konteks]"), 3)
            d.add_paragraph(i["interpretation"])
            if i.get("locations"): d.add_paragraph("Lokasi: " + ", ".join(f"P{l.get('paragraph')}" for l in i["locations"][:20]))
            for q in i.get("evidence", [])[:3]:
                pq = d.add_paragraph(f"“{q}”"); pq.runs[0].italic = True
            pl = d.add_paragraph("Keterbatasan: " + i["limitation"]); pl.runs[0].font.color.rgb = RGBColor(0x55, 0x55, 0x55)
        if key == "reference":
            for x in [x for x in r["reference"].get("references", []) if x["status"] != "Verified"][:40]:
                d.add_paragraph(f"[{x['status']}] P{x['paragraph']}: {x['raw'][:220]} — {x['note']}", style="List Bullet")
    d.add_heading("11. Hasil AI Classifier", 1); ml = r["ml"]
    d.add_paragraph(f"Status model: {ml['status']}. Label: {ml.get('label')}. " + (f"Probabilitas: {ml['probability']:.2f}. " if ml.get("probability") is not None else "") + ml.get("message", ""))
    d.add_heading("12. Bukti per Paragraf", 1)
    for f in r["evidence"]["paragraph_findings"][:60]:
        d.add_heading(f"Paragraf {f['paragraph']} (hal. {f['page']}, {section_label(f['section'])}) — prioritas {f['priority']}", 3)
        d.add_paragraph("Temuan: " + "; ".join(f"[{x['category']}] {x['indicator']}" for x in f["flags"]))
        pq = d.add_paragraph(f"“{f['excerpt']}”"); pq.runs[0].italic = True
    d.add_heading("13. Keterbatasan", 1)
    for x in r["limitations"]: d.add_paragraph(x, style="List Bullet")
    d.add_heading("14. Kesimpulan", 1)
    d.add_paragraph(f"Berdasarkan indikator yang dapat diukur, dokumen ini berada pada kategori: {r['evaluation']['level']}. Kategori ini bukan bukti bahwa dokumen dibuat AI; paragraf prioritas tinggi disarankan ditelaah manual.")
    b = io.BytesIO(); d.save(b); return b.getvalue()
