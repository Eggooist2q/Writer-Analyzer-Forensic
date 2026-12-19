import streamlit as st
import config
from ui_common_public import setup, add_result, MAX_PUBLIC_MB, MAX_DOCS_PER_SESSION
from core.document_processor import extract_document, DocumentError
from core.colab_engine import run_analysis   # mesin tanpa verifikasi referensi & tanpa ML (lihat catatan di bawah)
setup("New Analysis")
st.title("➕ New Analysis")
if st.session_state.get("public_count", 0) >= MAX_DOCS_PER_SESSION:
    st.error(f"Batas {MAX_DOCS_PER_SESSION} analisis per sesi tercapai. Muat ulang halaman untuk sesi baru."); st.stop()
settings = config.load_settings(); settings["reference_check_online"] = False; settings["llm_enabled"] = False
files = st.file_uploader(f"Unggah dokumen (PDF, DOCX, TXT · maks {MAX_PUBLIC_MB} MB)", type=["pdf", "docx", "txt"], accept_multiple_files=True)
lang = st.selectbox("Bahasa dokumen", ["id", "en"], format_func=lambda x: {"id": "Bahasa Indonesia", "en": "English"}[x])
st.caption("Versi publik ini menganalisis karakteristik tulisan saja — tanpa verifikasi daftar pustaka dan tanpa classifier ML "
          "(alasan: butuh koneksi keluar / model belum tervalidasi untuk layanan bersama). Untuk versi lengkap, jalankan aplikasi secara lokal.")
infos = []
for f in files or []:
    data = f.getvalue()
    if len(data) > MAX_PUBLIC_MB * 1024 * 1024:
        st.error(f"{f.name}: melebihi batas {MAX_PUBLIC_MB} MB untuk versi publik."); continue
    try:
        d = extract_document(f.name, data, settings); infos.append((f.name, data, d))
        st.markdown(f"<div class='card'><b>{f.name}</b><br><span class='small'>{d.file_type.upper()} · {len(data)/1024:.1f} KB · "
                    f"{d.page_count} halaman</span></div>", unsafe_allow_html=True)
    except DocumentError as e: st.error(f"{f.name}: {e}")
if infos and st.button("▶ Start Analysis", type="primary"):
    for name, data, _ in infos:
        try:
            r = run_analysis(name, data, settings, lang); add_result(r)
            st.success(f"{name}: {r['evaluation']['level']}")
        except DocumentError as e: st.error(f"{name}: {e}")
        except Exception as e: st.exception(e)
        finally: del data   # pastikan referensi ke bytes dokumen tidak bertahan setelah selesai (dihapus dari memori)
    st.page_link("pages/3_Analysis_Results.py", label="Lihat hasil →", icon="📄")
