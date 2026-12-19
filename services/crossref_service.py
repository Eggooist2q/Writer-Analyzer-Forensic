from services.http import get_json
BASE = "https://api.crossref.org/works"
def by_doi(doi, email=""):
    d = get_json(f"{BASE}/{doi}", {"mailto": email} if email else None)
    return _norm(d["message"]) if d and "message" in d else None
def search(text, email=""):
    p = {"query.bibliographic": text[:300], "rows": 3}
    if email: p["mailto"] = email
    d = get_json(BASE, p)
    return [_norm(i) for i in (d or {}).get("message", {}).get("items", [])]
def _norm(m):
    year = None
    for k in ("published-print", "published-online", "issued", "created"):
        dp = (m.get(k) or {}).get("date-parts")
        if dp and dp[0] and dp[0][0]: year = dp[0][0]; break
    return {"source": "Crossref", "title": (m.get("title") or [""])[0], "doi": m.get("DOI", ""),
            "year": year, "authors": [a.get("family", "") for a in m.get("author", []) if a.get("family")]}
