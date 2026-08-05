#!/usr/bin/env python3
"""Add a 2D thematic layout + pruned flow to the micro-clusters.

Re-runs the same (seeded) k-means to recover centroids, lays the 40 clusters out
in 2D by thematic similarity (MDS on centroid cosine distance), and prunes the
dense inter-cluster flow to each cluster's strongest links. Merges with the
labels/desc already in clusters.json. -> clusters_viz.json
"""
import json
from pathlib import Path

import numpy as np
from sklearn.cluster import KMeans
from sklearn.manifold import MDS

ROOT = Path(__file__).resolve().parent.parent
IDX = ROOT / "data" / "index"
CL = json.load((ROOT / "data" / "viz" / "clusters.json").open())
OUT = ROOT / "data" / "viz" / "clusters_viz.json"
K = CL["k"]

CORPUS = ROOT / "data" / "corpus" / "openalex_scisci.jsonl"
emb = np.load(IDX / "embeddings.npy")
ids = json.load((IDX / "ids.json").open())
corpus = {json.loads(l)["id"]: json.loads(l) for l in CORPUS.open()}
km = KMeans(n_clusters=K, random_state=42, n_init=4).fit(emb)
cen = km.cluster_centers_
cen = cen / (np.linalg.norm(cen, axis=1, keepdims=True) + 1e-9)
D = 1 - cen @ cen.T
np.fill_diagonal(D, 0)
xy = MDS(n_components=2, dissimilarity="precomputed", random_state=42,
         normalized_stress="auto").fit_transform(D)
# normalize to [0,1]
xy -= xy.min(0)
xy /= (xy.max(0) + 1e-9)

# A/B verdict (experiments/kriss_umap_layout.py): paper-level UMAP medians give
# clearer semantic neighborhoods than centroid MDS (chemistry/standards regions
# separate; off-domain backfill isolates). If the probe output exists, it wins.
UMAP_XY = ROOT / "data" / "viz" / "umap_cluster_xy.json"
if UMAP_XY.exists():
    pos = json.load(UMAP_XY.open())
    for c in range(K):
        xy[c] = pos[str(c)]
    print("layout: using UMAP cluster coordinates (paper-level medians)")

# prune links: keep each cluster's top-3 outgoing + top-3 incoming
links = CL["links"]
by_out, by_in = {}, {}
for L in links:
    by_out.setdefault(L["s"], []).append(L)
    by_in.setdefault(L["t"], []).append(L)
keep = set()
for c in range(K):
    for L in sorted(by_out.get(c, []), key=lambda x: -x["v"])[:3]:
        keep.add((L["s"], L["t"]))
    for L in sorted(by_in.get(c, []), key=lambda x: -x["v"])[:3]:
        keep.add((L["s"], L["t"]))
pruned = [L for L in links if (L["s"], L["t"]) in keep]

# per-cluster total citations (for the "impact" layout axis) and recency
# (fraction of the cluster's papers published 2020+). The KRISS instance uses an
# institutional share here; this corpus has only 2.8% seed-author papers, so that
# metric would be all-zero — recency is the informative third color mode instead.
lab = km.labels_
tot_cc = {}
n_tot, n_kriss = {}, {}
for i, w in enumerate(ids):
    c = int(lab[i])
    tot_cc[c] = tot_cc.get(c, 0) + (corpus[w].get("cited_by_count") or 0)
    n_tot[c] = n_tot.get(c, 0) + 1
    if (corpus[w].get("year") or 0) >= 2020:
        n_kriss[c] = n_kriss.get(c, 0) + 1

for cl in CL["clusters"]:
    cl["x"] = round(float(xy[cl["c"]][0]), 4)
    cl["y"] = round(float(xy[cl["c"]][1]), 4)
    cl["tot_cc"] = int(tot_cc.get(cl["c"], 0))
    cl["share_n"] = int(n_kriss.get(cl["c"], 0))
    cl["share"] = round(n_kriss.get(cl["c"], 0) / max(1, n_tot.get(cl["c"], 1)), 4)

out = {"clusters": CL["clusters"], "links": pruned}
OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1))
print(f"layout: {K} clusters, pruned flows {len(links)} -> {len(pruned)} -> {OUT}")
