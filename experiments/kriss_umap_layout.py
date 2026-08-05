#!/usr/bin/env python3
"""A/B probe: UMAP paper-level layout vs current MDS centroid layout (kriss-chem).

Current cluster_map layout = MDS on 40 centroid cosine distances -> evenly
spread blobs. Hypothesis: UMAP on all paper embeddings, with cluster xy =
median of member coordinates, gives a more organic, continent-like geometry.

Run:  uv run --with umap-learn python experiments/kriss_umap_layout.py
Out:  data/viz/umap_cluster_xy.json  ({cluster_id: [x, y]} normalized to [0,1])

Verdict goes to experiments/README.md + JOURNEY.md per repo convention.
"""
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.cluster import KMeans

ROOT = Path(__file__).resolve().parent.parent
IDX = ROOT / "data" / "index"
CL = json.load((ROOT / "data" / "viz" / "clusters.json").open())
OUT = ROOT / "data" / "viz" / "umap_cluster_xy.json"
K = CL["k"]

emb = np.load(IDX / "embeddings.npy")
print(f"embeddings: {emb.shape}", file=sys.stderr)

# same seeded k-means as build_clusters/build_cluster_layout -> identical membership
km = KMeans(n_clusters=K, random_state=42, n_init=4).fit(emb)
lab = km.labels_

import umap  # noqa: E402 (heavy import after cheap steps)

xy = umap.UMAP(n_components=2, n_neighbors=30, min_dist=0.1,
               metric="cosine", random_state=42).fit_transform(emb)
xy -= xy.min(0)
xy /= (xy.max(0) + 1e-9)

pos = {}
for c in range(K):
    m = xy[lab == c]
    pos[str(c)] = [round(float(np.median(m[:, 0])), 4),
                   round(float(np.median(m[:, 1])), 4)]

OUT.write_text(json.dumps(pos, ensure_ascii=False, indent=1))
print(f"wrote {OUT} ({K} clusters)")
