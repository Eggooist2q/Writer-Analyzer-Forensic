import streamlit as st, pandas as pd, plotly.express as px, plotly.graph_objects as go
from ui_common_public import setup, badge, current_result
from core.text_segmenter import SECTION_LABELS
setup("Analysis Results")
st.title("📄 Analysis Results")
r = current_result()
if r:
    e = r["evaluation"]; ml = r["ml"]
    st.markdown(f"### {r['document']['filename']} &nbsp; {badge(e['level'], e['level_key'])}", unsafe_allow_html=True)
    st.caption(r["disclaimer"])
    c = st.columns(5)
    c[0].metric("Skor indikasi", "-" if e["score"] is None else f"{e['score']:.2f}")
    for i, k in enumerate(["linguistic", "structural", "content", "consistency"]):
        v = r["category_scores"][k]["score"]; c[i + 1].metric(k.capitalize(), "-" if v is None else f"{v:.2f}")
    for x in e.get("reasons", []): st.warning(x)
    st.markdown(f"<div class='card'><b>AI Classifier:</b> {ml['status']} — {ml.get('label')}" + (f" · p={ml['probability']:.2f}" if ml.get("probability") is not None else "") + f"<br><span class='small'>{ml.get('message','')}</span></div>", unsafe_allow_html=True)
    t1, t2, t3, t4, t5, t6 = st.tabs(["Indikator", "Visualisasi", "Per bagian", "Per paragraf", "Referensi", "Keterbatasan"])
    with t1:
        cats = st.multiselect("Kategori", ["linguistic", "structural", "content", "consistency", "reference"], default=["linguistic", "structural", "content", "consistency", "reference"])
        for i in [i for i in r["evidence"]["indicators"] if i["category"] in cats]:
            lv = i["level"]; tag = "" if i["score"] is None else f" · skor {i['score']:.2f} ({lv})"
            with st.expander(f"[{i['category']}] {i['name']}: {i['value']}{tag}"):
                st.write(i["interpretation"])
                if i.get("locations"): st.caption("Lokasi: " + ", ".join(f"P{l.get('paragraph')}" + (f" (hal {l['page']})" if l.get("page") else "") for l in i["locations"][:30]))
                for q in i.get("evidence", []): st.markdown(f"> {q}")
                st.caption("Keterbatasan: " + i["limitation"])
    with t2:
        lm = r["linguistic"].get("metrics", {})
        if lm.get("sentence_lengths"):
            st.plotly_chart(px.histogram(x=lm["sentence_lengths"], nbins=30, labels={"x": "Panjang kalimat (kata)"}, title="Distribusi panjang kalimat", color_discrete_sequence=["#2F6FED"]), use_container_width=True)
        sm = r["structural"].get("metrics", {})
        if sm.get("paragraph_lengths"):
            df = pd.DataFrame(sm["paragraph_lengths"], columns=["paragraf", "kata"])
            st.plotly_chart(px.bar(df, x="paragraf", y="kata", title="Panjang paragraf", color_discrete_sequence=["#0F1E3D"]), use_container_width=True)
        comp = e.get("components", {})
        if len(comp) >= 3:
            ks = list(comp); fig = go.Figure(go.Scatterpolar(r=[comp[k] for k in ks] + [comp[ks[0]]], theta=ks + [ks[0]], fill="toself", line_color="#2F6FED"))
            fig.update_layout(polar=dict(radialaxis=dict(range=[0, 1])), title="Profil komponen", height=380); st.plotly_chart(fig, use_container_width=True)
        if lm.get("transition_counts"):
            st.plotly_chart(px.bar(x=[a for a, _ in lm["transition_counts"]], y=[b for _, b in lm["transition_counts"]], title="Kata transisi", labels={"x": "", "y": "frekuensi"}, color_discrete_sequence=["#2F6FED"]), use_container_width=True)
    with t3:
        seg = r["segmentation"]; st.write("**Bagian dikenali:**", ", ".join(seg["sections_found"]) or "—")
        if seg["sections_missing"]: st.info("Bagian belum dikenali: " + ", ".join(seg["sections_missing"]))
        if seg["unrecognized_paragraphs"]: st.caption(f"{len(seg['unrecognized_paragraphs'])} paragraf tidak masuk bagian standar.")
        tb = r["consistency"].get("table", [])
        if tb:
            df = pd.DataFrame(tb); st.dataframe(df, use_container_width=True, hide_index=True)
            feat = st.selectbox("Bandingkan fitur", [c for c in df.columns if c not in ("block", "words")])
            st.plotly_chart(px.bar(df, x="block", y=feat, title=f"{feat} per {r['consistency'].get('mode','bagian')}", color_discrete_sequence=["#2F6FED"]), use_container_width=True)
    with t4:
        pf = r["evidence"]["paragraph_findings"]
        prio = st.multiselect("Prioritas", ["tinggi", "sedang", "rendah"], default=["tinggi", "sedang"])
        for f in [f for f in pf if f["priority"] in prio]:
            st.markdown(f"<div class='para p-{f['priority']}'><b>P{f['paragraph']}</b> · hal {f['page']} · {SECTION_LABELS.get(f['section'], f['section'])} · prioritas <b>{f['priority']}</b><br>"
                        f"<span class='small'>{'; '.join('['+x['category']+'] '+x['indicator'] for x in f['flags'])}</span><br>{f['excerpt']}</div>", unsafe_allow_html=True)
        if not pf: st.success("Tidak ada paragraf yang ditandai.")
    with t5:
        ref = r["reference"]
        if not ref.get("total"): st.info("Daftar pustaka tidak terdeteksi atau modul nonaktif.")
        else:
            st.write(ref["counts"]); 
            if not ref.get("online"): st.info("Verifikasi online nonaktif — semua entri berstatus 'Unable to Verify'. Aktifkan di New Analysis / Settings.")
            df = pd.DataFrame([{"P": x["paragraph"], "Status": x["status"], "DOI": x["doi"], "Tahun": x["year"], "Penulis": x["first_author"],
                                "Judul terdeteksi": x["title"], "Cocok dengan": (x.get("matched") or {}).get("title", ""), "Catatan": x["note"]} for x in ref["references"]])
            st.dataframe(df, use_container_width=True, hide_index=True)
    with t6:
        for x in r["limitations"]: st.markdown(f"- {x}")
        st.caption("Pipeline trace: " + " → ".join(f"{t['step']} ({t['t']}s)" for t in r.get("trace", [])))
