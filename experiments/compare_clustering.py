#!/usr/bin/env python3
"""Did switching emb-only -> BC+emb -> Leiden actually improve clustering?
(applying our own 'test before believing' rule to our own methodology change.)

On the SAME papers (per period), cluster three ways and score with metrics that
capture BOTH coherence axes:
- silhouette on embeddings  -> semantic coherence
- citation containment      -> fraction of in-period references kept inside the
                               paper's own cluster (citation-community coherence)
- BC ratio                  -> mean shared-references, same-cluster vs cross-cluster
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

import igraph as ig
import leidenalg
import numpy as np
from scipy.sparse import csr_matrix
from sklearn.cluster import KMeans
from sklearn.decomposition import TruncatedSVD
from sklearn.metrics import silhouette_score
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import normalize

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data" / "corpus" / "openalex_scisci.jsonl"
IDX = ROOT / "data" / "index"
ALPHA, KNN, RES = 0.6, 15, 1.0
PERIODS = [(0, 2011), (2012, 2015), (2016, 2019), (2020, 2022), (2023, 2030)]


def fused(X, ps, corpus):
    ref_ids, rows, cols = {}, [], []
    for i, w in enumerate(ps):
        for r in corpus[w].get("referenced_works") or []:
            rows.append(i); cols.append(ref_ids.setdefault(r, len(ref_ids)))
    if ref_ids:
        R = csr_matrix((np.ones(len(rows), np.float32), (rows, cols)), shape=(len(ps), len(ref_ids)))
        k = min(200, R.shape[1] - 1, len(ps) - 1)
        bc = normalize(TruncatedSVD(n_components=max(k, 2), random_state=42).fit_transform(R))
    else:
        bc = np.zeros((len(ps), 2), np.float32)
    return np.hstack([np.sqrt(ALPHA) * X, np.sqrt(1 - ALPHA) * bc])


def leiden(F, k=KNN, res=RES):
    nn = NearestNeighbors(n_neighbors=min(k + 1, len(F)), metric="cosine").fit(F)
    dist, idx = nn.kneighbors(F)
    edges, wts = [], []
    for i in range(len(F)):
        for d, j in zip(dist[i][1:], idx[i][1:]):
            edges.append((i, int(j))); wts.append(float(1 - d))
    g = ig.Graph(n=len(F), edges=edges); g.es["weight"] = wts
    part = leidenalg.find_partition(g, leidenalg.RBConfigurationVertexPartition,
                                    weights="weight", resolution_parameter=res, seed=42)
    return np.array(part.membership)


def metrics(ps, lab, Xemb, corpus):
    S = set(ps); idx = {w: i for i, w in enumerate(ps)}
    sil = silhouette_score(Xemb, lab) if len(set(lab)) > 1 else 0.0
    # citation containment (in-period refs staying in same cluster)
    tot = inside = 0
    for w in ps:
        for r in corpus[w].get("referenced_works") or []:
            if r in S:
                tot += 1
                inside += (lab[idx[w]] == lab[idx[r]])
    contain = inside / tot if tot else 0.0
    return sil, contain, len(set(lab))


def main():
    ids = json.load((IDX / "ids.json").open())
    emb = np.load(IDX / "embeddings.npy")
    corpus = {json.loads(l)["id"]: json.loads(l) for l in CORPUS.open()}
    pos = {w: i for i, w in enumerate(ids)}

    def period_of(y):
        for pi, (lo, hi) in enumerate(PERIODS):
            if lo <= (y or 0) <= hi:
                return pi
    pp = defaultdict(list)
    for w in ids:
        p = period_of(corpus[w].get("year"))
        if p is not None:
            pp[p].append(w)

    print(f"{'period':8} {'method':14} {'K':>3} {'silhouette':>11} {'cite-contain':>13}")
    agg = defaultdict(lambda: [0, 0, 0])
    for pi in range(len(PERIODS)):
        ps = pp[pi]
        X = normalize(emb[[pos[w] for w in ps]])
        F = fused(X, ps, corpus)
        methods = {
            "emb-kmeans": KMeans(7, random_state=42, n_init=4).fit_predict(X),
            "bc+emb-kmeans": KMeans(7, random_state=42, n_init=4).fit_predict(F),
            "bc+emb-leiden": leiden(F),
        }
        for name, lab in methods.items():
            sil, contain, k = metrics(ps, lab, X, corpus)
            print(f"P{pi:<7} {name:14} {k:>3} {sil:>11.3f} {contain:>13.1%}")
            agg[name][0] += sil; agg[name][1] += contain; agg[name][2] += 1
    print("\n=== 평균 (5개 시기) ===")
    print(f"{'method':14} {'silhouette':>11} {'cite-contain':>13}")
    for name, (s, c, n) in agg.items():
        print(f"{name:14} {s/n:>11.3f} {c/n:>13.1%}")


if __name__ == "__main__":
    main()
