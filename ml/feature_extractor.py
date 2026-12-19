"""Fitur statistik + TF-IDF (word & char n-gram) untuk classifier."""
from __future__ import annotations
import numpy as np, re, statistics
from sklearn.base import BaseEstimator, TransformerMixin
from core.text_segmenter import split_sentences, tokenize
from analyzers.linguistic_analyzer import mtld
from analyzers.lexicon import AI_STYLE_PHRASES, TRANSITIONS

STAT_NAMES = ["mean_sent_len", "sent_len_cv", "ttr", "mtld", "avg_word_len", "llm_phrase_rate", "transition_rate",
              "comma_rate", "digit_rate", "question_rate", "paren_rate", "long_word_ratio"]

def stat_features(text: str, lang="id") -> list[float]:
    L = "en" if lang == "en" else "id"
    s = split_sentences(text) or [text]; toks = tokenize(text) or ["x"]
    sl = [len(tokenize(x)) for x in s]; m = statistics.mean(sl) or 1
    mt = mtld(toks); low = text.lower(); n = len(toks)
    return [m, (statistics.pstdev(sl) / m) if len(sl) > 1 else 0, len(set(toks)) / n, 0 if mt != mt else mt,
            statistics.mean(len(t) for t in toks),
            sum(low.count(p) for p in AI_STYLE_PHRASES[L]) / n * 1000, sum(low.count(p) for p in TRANSITIONS[L]) / len(s),
            text.count(",") / len(s), len(re.findall(r"\d", text)) / max(1, len(text)) * 100,
            text.count("?") / len(s), text.count("(") / len(s), sum(len(t) >= 10 for t in toks) / n]

class StatFeatures(BaseEstimator, TransformerMixin):
    def __init__(self, lang="id"): self.lang = lang
    def fit(self, X, y=None): return self
    def transform(self, X): return np.array([stat_features(t, self.lang) for t in X], dtype=float)

def build_features(max_word=20000, max_char=30000):
    from sklearn.pipeline import FeatureUnion, make_pipeline
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.preprocessing import StandardScaler
    return FeatureUnion([
        ("word", TfidfVectorizer(ngram_range=(1, 2), max_features=max_word, sublinear_tf=True, min_df=2)),
        ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), max_features=max_char, sublinear_tf=True, min_df=2)),
        ("stat", make_pipeline(StatFeatures(), StandardScaler())),
    ])
