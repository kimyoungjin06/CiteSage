#!/usr/bin/env python3
"""Micro-cluster the corpus and build inter-cluster citation flow.

k-means on bge-m3 embeddings -> K micro-clusters (coherent themes). Per cluster:
size, median year, centroid-representative + top-cited papers, a grounded LLM
label+description (from its real top papers), and the inter-cluster citation
flow matrix (older-median -> newer-median). This is the paper->micro-cluster
zoom-out: same flow treatment, one level up.

Output: data/viz/clusters.json
"""
import json
import re
import sys
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from sklearn.cluster import KMeans

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data" / "corpus" / "openalex_scisci.jsonl"
IDX = ROOT / "data" / "index"
OUT = ROOT / "data" / "viz" / "clusters.json"
from scisci_config import LLM_BASE  # noqa: E402
from scisci_config import GEN_MODEL as MODEL  # noqa: E402
K = 40

STOP = set("the a an of and to in for on with from by is are be this that we our "
           "using use based study research paper analysis data results approach "
           "scientific science can new".split())


def llm(prompt, max_tokens=1200):
    body = json.dumps({"model": MODEL, "messages": [{"role": "user", "content": prompt}],
                       "temperature": 0.2, "max_tokens": max_tokens}).encode()
    req = urllib.request.Request(f"{LLM_BASE}/chat/completions", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.load(r)["choices"][0]["message"]["content"]


def main():
    ids = json.load((IDX / "ids.json").open())
    emb = np.load(IDX / "embeddings.npy")
    corpus = {json.loads(l)["id"]: json.loads(l) for l in CORPUS.open()}

    km = KMeans(n_clusters=K, random_state=42, n_init=4).fit(emb)
    lab = km.labels_
    pos = {w: i for i, w in enumerate(ids)}

    members = defaultdict(list)
    for i, w in enumerate(ids):
        members[int(lab[i])].append(w)

    # inter-cluster citation flow
    c_of = {w: int(lab[pos[w]]) for w in ids}
    flow = Counter()
    for w, r in corpus.items():
        if w not in c_of:
            continue
        for ref in r.get("referenced_works") or []:
            if ref in c_of and c_of[ref] != c_of[w]:
                flow[(c_of[ref], c_of[w])] += 1   # older(ref) -> newer(citing)

    clusters = []
    for c in range(K):
        ms = members[c]
        years = [corpus[w].get("year") for w in ms if corpus[w].get("year")]
        med_y = int(np.median(years)) if years else 0
        # representative = near centroid AND high-cited
        idx = [pos[w] for w in ms]
        cen = km.cluster_centers_[c]
        prox = emb[idx] @ cen
        near = [ms[j] for j in np.argsort(prox)[::-1][:15]]
        top = sorted(near, key=lambda w: -(corpus[w].get("cited_by_count") or 0))[:8]
        # top terms from titles
        toks = Counter()
        for w in ms:
            for t in re.findall(r"[a-zA-Z][a-zA-Z-]{3,}", (corpus[w].get("title") or "").lower()):
                if t not in STOP:
                    toks[t] += 1
        terms = [t for t, _ in toks.most_common(6)]
        clusters.append({"c": c, "size": len(ms), "median_year": med_y,
                         "terms": terms,
                         "top": [{"id": w, "t": corpus[w]["title"],
                                  "y": corpus[w].get("year"),
                                  "cc": corpus[w].get("cited_by_count") or 0} for w in top]})

    # grounded LLM label + description
    for cl in clusters:
        papers = "\n".join(f"- {p['t']} ({p['y']})" for p in cl["top"])
        prompt = (f"These are the most representative papers of one research micro-cluster "
                  f"in a measurement-science / chemistry corpus (KRISS + metrology journals) "
                  f"(terms: {', '.join(cl['terms'])}):\n"
                  f"{papers}\n\nGive a concise KOREAN cluster LABEL (한국어, 2-5 단어; 널리 쓰이는 "
                  f"영문 약어(예: LC-MS, CCQM)는 그대로 허용) and a 1-2 sentence KOREAN description "
                  f"of what this research theme is about, grounded in these papers. Do not invent.\n"
                  f'Respond ONLY JSON: {{"label":"...","desc":"..."}}')
        try:
            out = llm(prompt)
            s, e = out.find("{"), out.rfind("}")
            obj = json.loads(out[s:e + 1])
            cl["label"] = obj.get("label", "")
            cl["desc"] = obj.get("desc", "")
        except Exception as ex:
            cl["label"], cl["desc"] = ", ".join(cl["terms"][:3]), ""
            print(f"  label err c{cl['c']}: {ex}", file=sys.stderr)
        print(f"[c{cl['c']}] {cl.get('label')} (n={cl['size']}, ~{cl['median_year']})", file=sys.stderr)

    links = [{"s": a, "t": b, "v": v} for (a, b), v in flow.items() if v >= 8]
    out = {"k": K, "clusters": clusters, "links": links}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(f"clusters: {K}, inter-cluster flows(>=8): {len(links)} -> {OUT}")


if __name__ == "__main__":
    main()
