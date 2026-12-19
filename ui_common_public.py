"""Utilitas UI untuk versi publik: tanpa SQLite, hasil hanya di st.session_state (hilang saat reload)."""
import streamlit as st
from pathlib import Path
import config

LEVEL_CLASS = {"low": "b-low", "mid": "b-mid", "high": "b-high", "none": "b-none"}
MAX_PUBLIC_MB = 8          # lebih ketat dari versi desktop (25 MB) agar aman untuk RAM hosting gratis
MAX_DOCS_PER_SESSION = 15  # batas analisis per sesi browser agar satu pengguna tidak memonopoli server

def setup(title="AI Writing Forensic Analyzer"):
    st.set_page_config(page_title=title, page_icon="🔎", layout="wide")
    css_path = Path(config.BASE_DIR / "assets" / "styles.css")
    if css_path.exists():
        st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)
    else:
        # Tampilan tetap berjalan tanpa styles.css (mis. folder assets/ belum ter-upload ke repo);
        # beri tahu pengguna sekali saja alih-alih membuat seluruh halaman gagal (FileNotFoundError).
        st.warning("File assets/styles.css tidak ditemukan — tampilan memakai gaya bawaan Streamlit. "
                   "Pastikan folder assets/ sudah ikut diunggah ke repository.", icon="⚠️")
    if "public_results" not in st.session_state: st.session_state["public_results"] = []   # list of dict hasil
    if "public_count" not in st.session_state: st.session_state["public_count"] = 0
    with st.sidebar:
        st.markdown("### 🔎 AI Writing Forensic Analyzer")
        st.caption("Versi publik (demo) · tanpa riwayat tersimpan")
        st.warning(
            "**Privasi:** dokumen diproses sementara di server bersama ini untuk menghasilkan analisis, "
            "lalu dihapus dari memori segera setelah selesai — tidak disimpan ke disk atau database. "
            "Tidak ada riwayat antar-sesi: menutup atau memuat ulang tab menghapus semua hasil Anda. "
            "Jangan unggah dokumen yang berisi data pribadi sensitif (NIK, data pasien, dsb.).",
            icon="🔒")
        st.caption(f"Batas: {MAX_PUBLIC_MB} MB/file · {MAX_DOCS_PER_SESSION} analisis/sesi.")

def badge(level, key):
    return f"<span class='badge {LEVEL_CLASS.get(key,'b-none')}'>{level}</span>"

def add_result(r: dict):
    st.session_state["public_results"].insert(0, r); st.session_state["public_count"] += 1
    st.session_state["public_results"] = st.session_state["public_results"][:MAX_DOCS_PER_SESSION]

def current_result():
    hist = st.session_state.get("public_results", [])
    if not hist:
        st.info("Belum ada hasil pada sesi ini. Mulai di halaman **New Analysis**."); return None
    labels = [f"{i}. {h['document']['filename']} · {h['evaluation']['level']}" for i, h in enumerate(hist)]
    idx = st.sidebar.selectbox("Hasil pada sesi ini", range(len(hist)), format_func=lambda i: labels[i])
    return hist[idx]
