"""Hybrid search, pure logic (no network): BM25 + vector cosine, merged with RRF.

Same formulas as the D26 lesson. Kept free of cloud calls so it can be unit tested.
"""
import math
import re
from collections import Counter


def tokenize(text):
    """English/digits: whole runs (E1024, SKU-77812). Chinese has no spaces: use 2-char bigrams."""
    tokens = [t.lower() for t in re.findall(r"[A-Za-z0-9][A-Za-z0-9\-]*", text)]
    for run in re.findall(r"[一-鿿]+", text):
        tokens += [run[i:i + 2] for i in range(len(run) - 1)] or [run]
    return tokens


class BM25:
    """Score = sum of IDF(term) x saturated term frequency. Rare terms weigh more."""

    def __init__(self, docs, k1=1.5, b=0.75):
        self.k1, self.b = k1, b
        self.tf = [Counter(tokenize(d)) for d in docs]
        self.len = [sum(c.values()) for c in self.tf]
        self.avg = (sum(self.len) / len(self.len)) if self.len else 0
        df = Counter(t for c in self.tf for t in c)
        n = len(docs)
        self.idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}

    def score(self, query, i):
        s = 0.0
        for t in set(tokenize(query)):
            f = self.tf[i].get(t, 0)
            if f:
                norm = self.k1 * (1 - self.b + self.b * self.len[i] / self.avg)
                s += self.idf[t] * f * (self.k1 + 1) / (f + norm)
        return s

    def rank(self, query):
        scores = [(self.score(query, i), i) for i in range(len(self.tf))]
        return [i for s, i in sorted(scores, reverse=True) if s > 0]   # 0 = no shared term


def cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def vector_rank(qvec, vecs):
    return sorted(range(len(vecs)), key=lambda i: cosine(qvec, vecs[i]), reverse=True)


def rrf(rankings, k=60):
    """Each list gives 1/(k + position). Uses positions only, so BM25 and cosine scales don't matter."""
    fused = Counter()
    for ranking in rankings:
        for pos, i in enumerate(ranking, start=1):
            fused[i] += 1 / (k + pos)
    return [i for i, _ in fused.most_common()]
