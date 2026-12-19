import streamlit as st, html
from ui_common_public import setup, current_result
from core.text_segmenter import SECTION_LABELS
setup("Document Explorer")
st.title("🧭 Document Explorer")
r = current_result()
if r:
    paras = r["paragraphs"]; pf = {f["paragraph"]: f for f in r["evidence"]["paragraph_findings"]}
    pages = sorted({p["page"] for p in paras})
    c1, c2, c3 = st.columns(3)
    page = c1.selectbox("Halaman", ["Semua"] + pages)
    cat = c2.multiselect("Filter kategori", ["linguistic", "structural", "content", "consistency", "reference", "ml"])
    only = c3.checkbox("Hanya paragraf bertanda", value=False)
    left, right = st.columns([3, 2])
    with right:
        st.subheader("Temuan")
        flist = [f for f in r["evidence"]["paragraph_findings"] if not cat or any(x["category"] in cat for x in f["flags"])]
        if flist:
            choice = st.radio("Klik temuan untuk menuju paragraf", [f["paragraph"] for f in flist],
                              format_func=lambda i: f"P{i} · {pf[i]['priority']} · {pf[i]['n_flags']} temuan", key="jump")
            f = pf[choice]
            st.markdown(f"**P{choice}** (hal {f['page']}, {SECTION_LABELS.get(f['section'], f['section'])})")
            for x in f["flags"]: st.markdown(f"- `{x['category']}` {x['indicator']}")
        else: choice = None; st.info("Tidak ada temuan untuk filter ini.")
    with left:
        st.subheader("Dokumen")
        if choice: st.caption(f"Paragraf terpilih: P{choice} (disorot biru)")
        for p in paras:
            if page != "Semua" and p["page"] != page: continue
            f = pf.get(p["id"])
            if cat and f and not any(x["category"] in cat for x in f["flags"]): f = None
            if only and not f: continue
            cls = f"para p-{f['priority']}" if f else "para"
            style = "background:#EAF1FF;" if p["id"] == choice else ""
            st.markdown(f"<div class='{cls}' style='{style}'><span class='small'>P{p['id']} · hal {p['page']} · {SECTION_LABELS.get(p['section'], p['section'])}</span><br>{html.escape(p['text'])}</div>", unsafe_allow_html=True)
