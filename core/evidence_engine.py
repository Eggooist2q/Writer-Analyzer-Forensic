"""MODULE 9 — Evidence Aggregation: indikator -> temuan per paragraf & ringkasan yang dapat ditelusuri."""
from __future__ import annotations
from collections import defaultdict

CAT_LABEL = {"linguistic": "Linguistik", "structural": "Struktural", "content": "Substansi", "consistency": "Konsistensi",
             "reference": "Referensi", "ml": "AI Classifier"}

def level_of(score):
    if score is None: return "info"
    return "tinggi" if score >= 0.66 else "sedang" if score >= 0.33 else "rendah"

def aggregate(seg, ling, struct, content, cons, ref, ml):
    all_inds = []
    for block in (ling, struct, content, cons, ref):
        all_inds += block.get("indicators", [])
    for i in all_inds: i["level"] = level_of(i.get("score"))
    # Temuan per paragraf
    per_para = defaultdict(list)
    for i in all_inds:
        if i.get("score") is not None and i["score"] < 0.33: continue
        for l in i.get("locations", []):
            if l.get("paragraph"): per_para[l["paragraph"]].append({"category": i["category"], "indicator": i["name"], "level": i["level"]})
    for pid, flags in ling.get("paragraph_flags", {}).items():
        for f in flags: per_para[int(pid)].append({"category": "linguistic", "indicator": f, "level": "sedang"})
    for pid in content.get("paragraphs_without_evidence", []):
        per_para[pid].append({"category": "content", "indicator": "paragraf panjang tanpa data/sitasi", "level": "rendah"})
    for pid, p in (ml.get("paragraph_probs") or {}).items():
        if p >= 0.7: per_para[int(pid)].append({"category": "ml", "indicator": f"probabilitas classifier {p:.2f}", "level": "sedang"})
    pmap = {p["id"]: p for p in seg["paragraphs"]}
    paragraph_findings = []
    for pid in sorted(per_para):
        p = pmap.get(pid)
        if not p: continue
        uniq = {(f["category"], f["indicator"]): f for f in per_para[pid]}.values()
        cats = {f["category"] for f in uniq}
        paragraph_findings.append({"paragraph": pid, "page": p["page"], "section": p["section"], "n_flags": len(uniq),
            "n_categories": len(cats), "priority": "tinggi" if len(cats) >= 3 else "sedang" if len(cats) == 2 else "rendah",
            "flags": list(uniq), "excerpt": " ".join(p["text"].split())[:300]})
    paragraph_findings.sort(key=lambda x: (-x["n_categories"], -x["n_flags"], x["paragraph"]))
    return {"indicators": all_inds, "paragraph_findings": paragraph_findings}
