import io, pandas as pd
def indicators_csv(r) -> bytes:
    rows = [{"kategori": i["category"], "indikator": i["name"], "nilai": i["value"], "skor": i["score"], "level": i.get("level"),
             "interpretasi": i["interpretation"], "keterbatasan": i["limitation"],
             "lokasi": "; ".join(f"P{l.get('paragraph')}/hal{l.get('page','-')}" for l in i.get("locations", [])),
             "bukti": " || ".join(i.get("evidence", []))} for i in r["evidence"]["indicators"]]
    return pd.DataFrame(rows).to_csv(index=False).encode("utf-8-sig")
def paragraphs_csv(r) -> bytes:
    rows = [{"paragraf": f["paragraph"], "halaman": f["page"], "bagian": f["section"], "prioritas": f["priority"],
             "jumlah_kategori": f["n_categories"], "temuan": "; ".join(x["indicator"] for x in f["flags"]), "kutipan": f["excerpt"]}
            for f in r["evidence"]["paragraph_findings"]]
    return pd.DataFrame(rows).to_csv(index=False).encode("utf-8-sig")
def references_csv(r) -> bytes:
    rows = [{"paragraf": x["paragraph"], "status": x["status"], "doi": x["doi"], "tahun": x["year"], "penulis_pertama": x["first_author"],
             "judul_terdeteksi": x["title"], "judul_cocok": (x.get("matched") or {}).get("title", ""), "catatan": x["note"], "referensi": x["raw"]}
            for x in r["reference"].get("references", [])]
    return pd.DataFrame(rows).to_csv(index=False).encode("utf-8-sig")
