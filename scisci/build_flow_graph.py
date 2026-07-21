#!/usr/bin/env python3
"""Extract a temporal citation-lineage subgraph = the flow/evolution of an idea.

Given a seed query, retrieve seed papers, then expand along DIRECTED citation
edges (ancestors = what seeds build on; descendants = what builds on seeds),
bounded to a readable size. Attach S2 citation intents so the viz can show
where knowledge was EXTENDED vs DISPUTED. Emit JSON for the HTML artifact.

Direction convention for the viz: edges point in the direction of knowledge
FLOW (older cited paper -> newer citing paper).

Usage: uv run python build_flow_graph.py "team size disruption science" -o flow.json
"""

import argparse
import json
import sys
from pathlib import Path

import ask

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data" / "corpus" / "openalex_scisci.jsonl"
EDGE_INTENT = ROOT / "data" / "index" / "edge_intent.jsonl"
MAX_NODES = 32
MIN_CITED = 30       # keep the backbone readable


def load_intents():
    ei = {}
    if EDGE_INTENT.exists():
        for line in EDGE_INTENT.open():
            if not line.startswith('{"source"'):
                continue
            r = json.loads(line)
            ei[(r["source"], r["target"])] = {
                "intents": r.get("intents") or [], "influential": r.get("influential", False)}
    return ei


def edge_label(src_citing, tgt_cited, ei):
    """src_citing cites tgt_cited. Return relation type for the flow edge
    (drawn tgt_cited -> src_citing, i.e. knowledge flowing forward)."""
    e = ei.get((src_citing, tgt_cited))
    if not e:
        return "cites"
    if "result" in e["intents"] or "methodology" in e["intents"]:
        return "extends"
    if e["influential"]:
        return "influential"
    return "cites"


def main_path(node_list, edges):
    """Classic SPC (Search Path Count) main-path analysis over the citation DAG:
    the backbone chain that carries the most source->sink knowledge flow."""
    nodes = [n["id"] for n in node_list]
    year = {n["id"]: n["year"] for n in node_list}
    out_e = {w: [] for w in nodes}
    in_e = {w: [] for w in nodes}
    E = [(e["source"], e["target"]) for e in edges if e["source"] in year and e["target"] in year]
    for u, v in E:
        out_e[u].append(v)
        in_e[v].append(u)
    topo = sorted(nodes, key=lambda w: year[w])         # DAG order = time order

    fwd = {w: (1 if not in_e[w] else 0) for w in nodes}  # paths from sources
    for w in topo:
        if in_e[w]:
            fwd[w] = sum(fwd[u] for u in in_e[w])
    bwd = {w: (1 if not out_e[w] else 0) for w in nodes}  # paths to sinks
    for w in reversed(topo):
        if out_e[w]:
            bwd[w] = sum(bwd[v] for v in out_e[w])
    spc = {(u, v): fwd[u] * bwd[v] for u, v in E}

    # DP: max total-SPC path over the DAG
    best = {w: 0 for w in nodes}
    nxt = {w: None for w in nodes}
    for w in reversed(topo):
        for v in out_e[w]:
            cand = spc[(w, v)] + best[v]
            if cand > best[w]:
                best[w], nxt[w] = cand, v
    if not spc:
        return set(), set()
    start = max(nodes, key=lambda w: best[w])
    mnodes, medges, cur = set(), set(), start
    while cur is not None:
        mnodes.add(cur)
        if nxt[cur] is not None:
            medges.add((cur, nxt[cur]))
        cur = nxt[cur]
    return mnodes, medges


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("-o", "--out", default="flow.json")
    ap.add_argument("--seeds", type=int, default=8)
    args = ap.parse_args()

    corpus = {json.loads(l)["id"]: json.loads(l) for l in CORPUS.open()}
    ei = load_intents()

    # directed citation adjacency: citing -> {cited...} (both in corpus)
    cites = {}
    for w, r in corpus.items():
        for ref in r.get("referenced_works") or []:
            if ref in corpus:
                cites.setdefault(w, set()).add(ref)
    cited_by = {}
    for w, refs in cites.items():
        for r in refs:
            cited_by.setdefault(r, set()).add(w)

    stores = ask.load_all()
    seeds = ask.retrieve(args.query, *stores)[:args.seeds]

    # grow set: seeds + their in-corpus ancestors and descendants
    nodes = set(seeds)
    for s in seeds:
        nodes |= {a for a in cites.get(s, ()) if (corpus[a].get("cited_by_count") or 0) >= MIN_CITED}
        nodes |= {d for d in cited_by.get(s, ()) if (corpus[d].get("cited_by_count") or 0) >= MIN_CITED}
    # cap by citation count, but always keep seeds
    if len(nodes) > MAX_NODES:
        extra = sorted(nodes - set(seeds),
                       key=lambda w: -(corpus[w].get("cited_by_count") or 0))
        nodes = set(seeds) | set(extra[:MAX_NODES - len(seeds)])

    # topic label per node (first topic) for coloring
    def topic(w):
        t = corpus[w].get("topics") or []
        return t[0] if t else "—"

    node_list = [{
        "id": w,
        "title": corpus[w].get("title"),
        "year": corpus[w].get("year"),
        "cited": corpus[w].get("cited_by_count") or 0,
        "authors": (corpus[w].get("authors") or [])[:3],
        "venue": corpus[w].get("venue"),
        "topic": topic(w),
        "seed": w in seeds,
    } for w in nodes if corpus[w].get("year")]

    # edges: flow older(cited) -> newer(citing), only within node set
    edges = []
    nset = {n["id"] for n in node_list}
    for citing in nset:
        for cited in cites.get(citing, ()):
            if cited in nset:
                yc, yr = corpus[cited].get("year"), corpus[citing].get("year")
                if yc is None or yr is None:
                    continue
                edges.append({"source": cited, "target": citing,  # flow direction
                              "rel": edge_label(citing, cited, ei)})

    main_nodes, main_edges = main_path(node_list, edges)
    for n in node_list:
        n["main"] = n["id"] in main_nodes
    for e in edges:
        e["main"] = (e["source"], e["target"]) in main_edges

    out = {"query": args.query, "nodes": node_list, "edges": edges,
           "main_path": [w for w in main_nodes]}
    outp = ROOT / "data" / "viz" / args.out
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    disputes = sum(1 for e in edges if e["rel"] == "extends")
    print(f"nodes={len(node_list)} edges={len(edges)} "
          f"years={min(n['year'] for n in node_list)}-{max(n['year'] for n in node_list)} "
          f"-> {outp}", file=sys.stderr)


if __name__ == "__main__":
    main()
