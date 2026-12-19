"""Group short text labels into clusters of related ones. Port of R/clustering.R.

Ward's method on normalized vectors; vectors from the embedding endpoint if configured, else a
local TF-IDF over the labels' words.
"""
from __future__ import annotations

import re

import numpy as np

from . import llm
from .util import message

_STOP = {"of", "the", "and", "or", "in", "on", "to", "a", "an", "for", "with", "by", "vs", "from", "as", "at", "its"}


def embed_texts(texts):
    try:
        v = llm.embed(list(texts))
    except Exception as e:                  # noqa: BLE001
        message(f"  embeddings unavailable ({e}); using text similarity")
        return None
    if v is None or len(v) != len(texts):
        return None
    return np.array(v, dtype=float)


def tfidf_vectors(texts) -> np.ndarray:
    toks = []
    for t in texts:
        w = [x for x in re.split(r"\s+", re.sub(r"[^A-Za-z ]", " ", t).lower()) if x and x not in _STOP]
        w = [re.sub(r"(ies|es|s|ing|ed|ation|ment)$", "", x) for x in w]
        toks.append([x for x in w if x])
    vocab = sorted({w for t in toks for w in t})
    idx = {w: i for i, w in enumerate(vocab)}
    m = np.zeros((len(texts), max(1, len(vocab))))
    for i, t in enumerate(toks):
        for w in t:
            m[i, idx[w]] += 1
    idf = np.log((1 + len(texts)) / (1 + (m > 0).sum(axis=0))) + 1
    return m * idf


def cluster_texts(texts, per_cluster=15, max_k=30) -> dict:
    from scipy.cluster.hierarchy import fcluster, linkage
    texts = list(texts)
    n = len(texts)
    if n < 3:
        return dict(cluster=[1] * n, method="single group")
    m = embed_texts(texts)
    method = "text similarity (TF-IDF)" if m is None else "embeddings: " + llm.ep().embed["model"]
    if m is None:
        m = tfidf_vectors(texts)
    nrm = np.sqrt((m ** 2).sum(axis=1))
    nrm[nrm == 0] = 1
    m = m / nrm[:, None]
    k = max(2, min(max_k, round(n / per_cluster), n - 1))
    cl = fcluster(linkage(m, method="ward"), k, criterion="maxclust")
    # number the clusters in order of first appearance, as R's cutree does
    order = {}
    return dict(cluster=[order.setdefault(c, len(order) + 1) for c in cl], method=method)
