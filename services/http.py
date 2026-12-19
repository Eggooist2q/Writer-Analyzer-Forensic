import json, urllib.request, urllib.parse, urllib.error

class HTTPError(Exception): pass

def get_json(url, params=None, headers=None, timeout=12):
    if params: url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "AIWritingForensicAnalyzer/1.0", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404: return None
        raise HTTPError(f"HTTP {e.code}") from e
    except Exception as e:
        raise HTTPError(str(e)) from e

def post_json(url, payload, headers=None, timeout=120):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                 headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception as e:
        raise HTTPError(str(e)) from e
