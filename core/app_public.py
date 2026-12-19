"""Entry point VERSI PUBLIK untuk Streamlit Community Cloud.
Perbedaan dari app.py (versi desktop):
  - Tanpa SQLite/riwayat lintas-sesi -> hasil hanya di st.session_state, hilang saat reload.
  - Tanpa verifikasi referensi online & tanpa classifier ML (lihat core/colab_engine.py) agar tidak butuh
    koneksi keluar / klaim validitas model yang belum teruji di layanan bersama.
  - Batas ukuran file & jumlah analisis per sesi lebih ketat (lihat ui_common_public.py).
Deploy: set "Main file path" ke app_public.py saat membuat app di share.streamlit.io.
"""
import streamlit as st
from ui_common_public import setup
setup()
st.title("AI Writing Forensic Analyzer — Demo Publik")
st.markdown("""
Skrining awal **karakteristik tulisan** untuk menilai kemungkinan keterlibatan AI pada dokumen PDF, DOCX, dan TXT.

> ⚠️ Versi demo ini untuk dicoba publik. Untuk analisis dokumen sensitif atau yang butuh verifikasi referensi dan classifier ML,
> gunakan versi desktop (unduh source code lengkap) yang berjalan sepenuhnya di komputer Anda sendiri.
""")
c1, c2 = st.columns(2)
c1.page_link("pages/2_New_Analysis.py", label="Mulai analisis baru", icon="➕")
c2.page_link("pages/3_Analysis_Results.py", label="Lihat hasil sesi ini", icon="📄")
