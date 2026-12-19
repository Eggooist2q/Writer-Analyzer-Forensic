from services.http import get_json
BASE = "https://api.openalex.org/works"
def by_doi(doi, email=""):
    d = get_json(f"{BASE}/https://doi.org/{doi}", {"mailto": email} if email else None)
    return _norm(d) if d else None
def search(text, email=""):
    p = {"search": text[:300], "per-page": 3}
    if email: p["mailto"] = email
    d = get_json(BASE, p)
    return [_norm(i) for i in (d or {}).get("results", [])]
def _norm(m):
    return {"source": "OpenAlex", "title": m.get("title") or m.get("display_name") or "",
            "doi": (m.get("doi") or "").replace("https://doi.org/", ""), "year": m.get("publication_year"),
            "authors": [(a.get("author") or {}).get("display_name", "").split()[-1] for a in m.get("authorships", []) if (a.get("author") or {}).get("display_name")]}
