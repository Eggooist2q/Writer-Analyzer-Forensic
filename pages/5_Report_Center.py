import streamlit as st
from ui_common_public import setup, current_result
from reports.pdf_report import build_pdf
from reports.docx_report import build_docx
setup("Report Center")
st.title("🗂️ Report Center")
r = current_result()
if r:
    base = r["document"]["filename"].rsplit(".", 1)[0]
    st.write(f"Dokumen: **{r['document']['filename']}** · {r['evaluation']['level']}")
    st.caption("Versi publik ini hanya menyediakan ekspor PDF dan Word. Untuk CSV dan JSON lengkap, gunakan versi desktop.")
    c1, c2 = st.columns(2)
    try:
        pdf = build_pdf(r); c1.download_button("⬇ Export PDF", pdf, f"laporan_{base}.pdf", "application/pdf", type="primary")
    except Exception as e: c1.error(f"PDF gagal: {e}")
    try:
        c2.download_button("⬇ Export DOCX", build_docx(r), f"laporan_{base}.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    except Exception as e: c2.error(f"DOCX gagal: {e}")
    st.caption("Versi publik tidak menyimpan file ke server. Unduh laporan sekarang; sesi ini hilang saat halaman dimuat ulang.")
