"""Konten laporan bersama (dipakai PDF & DOCX) agar isi kedua format identik."""
from core.text_segmenter import SECTION_LABELS
CAT = [("linguistic", "6. Analisis Linguistik"), ("structural", "7. Analisis Struktural"), ("content", "8. Analisis Substansi"),
       ("reference", "9. Analisis Referensi"), ("consistency", "10. Analisis Konsistensi")]
METHOD = ("Dokumen diekstraksi secara lokal, dibersihkan, dan disegmentasi menjadi paragraf dan bagian akademik. Lima kelompok indikator "
          "dihitung secara independen (linguistik, struktural, substansi, referensi, konsistensi), ditambah classifier machine learning bila model "
          "terlatih tersedia. Setiap indikator dinormalisasi ke skala 0–1 terhadap ambang heuristik dan digabung dengan bobot yang dapat dikonfigurasi. "
          "Hasil Inconclusive/Tidak cukup bukti diberikan bila teks terlalu pendek atau komponen saling bertentangan. Skor bukan probabilitas.")
def summary_lines(r):
    e = r["evaluation"]; d = r["document"]; ml = r["ml"]
    out = [f"Tingkat indikasi keseluruhan: {e['level']}" + (f" (skor indikasi {e['score']:.2f}; bukan probabilitas)" if e.get("score") is not None else ""),
           f"Status AI classifier: {ml['status']} — {ml.get('label','Inconclusive')}"]
    for k, v in r["category_scores"].items():
        out.append(f"Skor karakteristik {k}: " + ("-" if v["score"] is None else f"{v['score']:.2f}") + f" ({v['n_scored']} indikator dinilai)")
    rc = r["reference"].get("counts") or {}
    if r["reference"].get("total"): out.append(f"Referensi: {r['reference']['total']} entri — " + ", ".join(f"{k}: {v}" for k, v in rc.items()))
    out += [f"Alasan: {x}" for x in e.get("reasons", [])]
    out.append(f"Paragraf yang disarankan untuk diperiksa: {len(r['evidence']['paragraph_findings'])}")
    return out
def section_label(k): return SECTION_LABELS.get(k, k)
