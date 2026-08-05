#!/usr/bin/env python3
"""Temporal alluvial of research themes, linked by citation lineage.

Cluster papers INDEPENDENTLY within each time period, then connect a period's
clusters to the next period's by citation LINEAGE — how many papers in the later
cluster cite papers in the earlier cluster (genealogical descent). This shows
each theme's lifespan: when it is born, how long it persists, where it splits or
merges — the thing a static Sankey/era view can't show.

Output: data/viz/alluvial.json
"""
import json
import re
import sys
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

import igraph as ig
import leidenalg
import numpy as np
from scipy.sparse import csr_matrix
from sklearn.decomposition import TruncatedSVD
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import normalize

import argparse
_ap = argparse.ArgumentParser()
_ap.add_argument("--resolution", type=float, default=1.0)
_ap.add_argument("--out", default="alluvial.json")
_args, _ = _ap.parse_known_args()

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data" / "corpus" / "openalex_scisci.jsonl"
IDX = ROOT / "data" / "index"
OUT = ROOT / "data" / "viz" / _args.out
from scisci_config import LLM_BASE  # noqa: E402
from scisci_config import GEN_MODEL as MODEL  # noqa: E402

# kriss-chem: KRISS corpus year mass sits 2000-2024 (SciSci skewed recent) —
# periods rebalanced so each holds ~3-5k papers instead of 55% in period 1.
PERIODS = [(0, 2004), (2005, 2009), (2010, 2014), (2015, 2019), (2020, 2030)]
PLABEL = ["~2004", "2005–09", "2010–14", "2015–19", "2020–"]

ALPHA = 0.6      # weight on semantic embedding; (1-ALPHA) on bibliographic coupling
KNN = 15         # neighbours per paper in the similarity graph
RESOLUTION = _args.resolution  # Leiden resolution (higher = more, finer communities)
MIN_SIZE = 25    # communities smaller than this fold into the nearest large one
STOP =set("the a an of and to in for on with from by is are be this that we our using use "
           "based study research paper analysis data results approach scientific science can "
           "new using an via toward towards".split())


def llm(prompt, max_tokens=900):
    body = json.dumps({"model": MODEL, "messages": [{"role": "user", "content": prompt}],
                       "temperature": 0.2, "max_tokens": max_tokens}).encode()
    req = urllib.request.Request(f"{LLM_BASE}/chat/completions", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=150) as r:
        return json.load(r)["choices"][0]["message"]["content"]


def main():
    ids = json.load((IDX / "ids.json").open())
    emb = np.load(IDX / "embeddings.npy")
    corpus = {json.loads(l)["id"]: json.loads(l) for l in CORPUS.open()}
    pos = {w: i for i, w in enumerate(ids)}

    def period_of(y):
        for pi, (lo, hi) in enumerate(PERIODS):
            if lo <= (y or 0) <= hi:
                return pi
        return None

    # cluster within each period
    period_papers = defaultdict(list)
    for w in ids:
        p = period_of(corpus[w].get("year"))
        if p is not None:
            period_papers[p].append(w)

    def fused_features(ps):
        """concat(√α·semantic-emb, √(1-α)·SVD(paper×reference)). BC is lag-immune;
        the embedding term covers papers with few/no references."""
        X = normalize(emb[[pos[w] for w in ps]])
        ref_ids, rows, cols = {}, [], []
        for i, w in enumerate(ps):
            for r in corpus[w].get("referenced_works") or []:
                rows.append(i)
                cols.append(ref_ids.setdefault(r, len(ref_ids)))
        if ref_ids:
            R = csr_matrix((np.ones(len(rows), np.float32), (rows, cols)),
                           shape=(len(ps), len(ref_ids)))
            k = min(200, R.shape[1] - 1, len(ps) - 1)
            bc = normalize(TruncatedSVD(n_components=max(k, 2), random_state=42).fit_transform(R))
        else:
            bc = np.zeros((len(ps), 2), np.float32)
        return np.hstack([np.sqrt(ALPHA) * X, np.sqrt(1 - ALPHA) * bc])

    def leiden_labels(ps):
        """Leiden community detection on a k-NN graph over the fused BC+embedding
        features — the scientometric standard (CWTS). Cluster count is data-driven
        (not a fixed K); tiny communities fold into the nearest large one."""
        F = normalize(fused_features(ps))
        nn = NearestNeighbors(n_neighbors=min(KNN + 1, len(ps)), metric="cosine").fit(F)
        dist, idx = nn.kneighbors(F)
        edges, weights = [], []
        for i in range(len(ps)):
            for d, j in zip(dist[i][1:], idx[i][1:]):        # skip self
                edges.append((i, int(j)))
                weights.append(float(1 - d))                 # cosine similarity
        g = ig.Graph(n=len(ps), edges=edges)
        g.es["weight"] = weights
        part = leidenalg.find_partition(
            g, leidenalg.RBConfigurationVertexPartition,
            weights="weight", resolution_parameter=RESOLUTION, seed=42)
        lab = np.array(part.membership)
        # fold tiny communities into nearest large-community centroid
        sizes = {c: int((lab == c).sum()) for c in set(lab)}
        big = [c for c, s in sizes.items() if s >= MIN_SIZE]
        if big and len(big) < len(sizes):
            cent = {c: F[lab == c].mean(0) for c in big}
            C = np.array([cent[c] for c in big])
            for i in range(len(ps)):
                if sizes[lab[i]] < MIN_SIZE:
                    lab[i] = big[int(np.argmax(C @ F[i]))]
        # relabel contiguous
        remap = {c: k for k, c in enumerate(sorted(set(lab)))}
        return np.array([remap[c] for c in lab])

    nodes = []
    paper_node = {}       # paper -> node key (period,cluster)
    for pi in range(len(PERIODS)):
        ps = period_papers[pi]
        lab = leiden_labels(ps)
        for w, c in zip(ps, lab):
            paper_node[w] = (pi, int(c))
        for c in sorted(set(lab)):
            members = [ps[j] for j in range(len(ps)) if lab[j] == c]
            if not members:
                continue
            cen = emb[[pos[w] for w in members]].mean(0)   # cluster mean embedding
            cen = cen / (np.linalg.norm(cen) + 1e-9)
            prox = emb[[pos[w] for w in members]] @ cen
            near = [members[j] for j in np.argsort(prox)[::-1][:12]]
            top = sorted(near, key=lambda w: -(corpus[w].get("cited_by_count") or 0))[:6]
            toks = Counter()
            for w in members:
                for t in re.findall(r"[a-zA-Z][a-zA-Z-]{3,}", (corpus[w].get("title") or "").lower()):
                    if t not in STOP:
                        toks[t] += 1
            nodes.append({"key": f"{pi}:{c}", "period": pi, "size": len(members),
                          "terms": [t for t, _ in toks.most_common(5)],
                          "top": [{"id": w, "t": corpus[w]["title"], "y": corpus[w].get("year"),
                                   "cc": corpus[w].get("cited_by_count") or 0} for w in top]})
        print(f"period {pi} ({PLABEL[pi]}): {len(ps)} papers, {len(set(lab))} Leiden communities",
              file=sys.stderr)

    # lineage links: T+1 cluster B cites T cluster A
    flow = Counter()
    for w, r in corpus.items():
        if w not in paper_node:
            continue
        bp, bc = paper_node[w]
        for ref in r.get("referenced_works") or []:
            if ref in paper_node:
                ap, ac = paper_node[ref]
                if ap == bp - 1:                    # consecutive-period descent
                    flow[(f"{ap}:{ac}", f"{bp}:{bc}")] += 1
    # keep each target's top-3 lineage parents
    by_t = defaultdict(list)
    for (s, t), v in flow.items():
        by_t[t].append((s, v))
    links = []
    for t, lst in by_t.items():
        for s, v in sorted(lst, key=lambda x: -x[1])[:3]:
            if v >= 3:
                links.append({"s": s, "t": t, "v": v})

    # grounded LLM label per node
    for n in nodes:
        papers = "\n".join(f"- {p['t']} ({p['y']})" for p in n["top"])
        prompt = (f"Representative papers of one research theme ({PLABEL[n['period']]}, "
                  f"terms: {', '.join(n['terms'])}):\n{papers}\n\n"
                  f"Give a 2-5 word KOREAN theme label grounded in these papers. "
                  f'Respond ONLY JSON: {{"label":"..."}}')
        try:
            out = llm(prompt)
            s, e = out.find("{"), out.rfind("}")
            n["label"] = json.loads(out[s:e + 1]).get("label", ", ".join(n["terms"][:2]))
        except Exception:
            n["label"] = ", ".join(n["terms"][:2])
    print(f"labeled {len(nodes)} period-clusters", file=sys.stderr)

    out = {"period_labels": PLABEL, "nodes": nodes, "links": links}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(f"alluvial: {len(nodes)} nodes, {len(links)} lineage links -> {OUT}")


if __name__ == "__main__":
    main()
