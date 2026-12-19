"""Struktur data indikator & utilitas bersama."""
from __future__ import annotations
import math, statistics
from dataclasses import dataclass, field, asdict

@dataclass
class Indicator:
    category: str            # linguistic | structural | content | consistency | reference | ml
    name: str
    value: float | str
    score: float | None      # 0..1 = kontribusi ke arah karakteristik khas teks AI; None = tidak dinilai
    interpretation: str
    limitation: str
    locations: list = field(default_factory=list)   # [{"paragraph": id, "page": n}]
    evidence: list = field(default_factory=list)    # kutipan aktual dari dokumen
    unit: str = ""
    def to_dict(self): return asdict(self)

def clamp(x, lo=0.0, hi=1.0): return max(lo, min(hi, x))

def ramp(x, a, b):
    """0 bila x<=a, 1 bila x>=b, linear di antaranya (a>b juga didukung)."""
    if a == b: return 0.0
    return clamp((x - a) / (b - a))

def cv(values):
    values = [v for v in values if v is not None]
    if len(values) < 2: return 0.0
    m = statistics.mean(values)
    return statistics.pstdev(values) / m if m else 0.0

def quote(text: str, n: int = 220) -> str:
    text = " ".join(text.split())
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + " …"

def loc(p): return {"paragraph": p["id"], "page": p["page"], "section": p.get("section", "")}
