#!/usr/bin/env python3
"""Extract a temporal citation-lineage subgraph = the flow/evolution of an idea.

Given a seed query, retrieve seed papers, then expand along directed citation
edges (ancestors = what seeds cite; descendants = what cites the seeds),
bounded to a readable size. Emit JSON for the HTML artifacts.

Direction convention for the viz: edges point in the direction of knowledge
FLOW (older cited paper -> newer citing paper).

Usage: uv run python build_flow_graph.py "team size disruption science" -o flow.json
"""

import argparse
import heapq
import json
import sys
from html.parser import HTMLParser
from pathlib import Path

import ask

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data" / "corpus" / "openalex_scisci.jsonl"
EDGE_INTENT = ROOT / "data" / "index" / "edge_intent.jsonl"
MAX_NODES = 32
MIN_CITED = 30       # keep the backbone readable


class _PlainText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def plain_text(value):
    """Remove source markup such as ``<i>`` and ``<sub>`` from titles."""
    parser = _PlainText()
    parser.feed(value or "")
    return "".join(parser.parts)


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
    # Citation records published in the same calendar year still have a real
    # direction, so year sorting alone is not a valid topological order. Kahn's
    # algorithm preserves edge direction and uses year/id only as stable ties.
    indegree = {w: len(in_e[w]) for w in nodes}
    ready = [(year[w], w) for w in nodes if indegree[w] == 0]
    heapq.heapify(ready)
    topo = []
    while ready:
        _, w = heapq.heappop(ready)
        topo.append(w)
        for v in out_e[w]:
            indegree[v] -= 1
            if indegree[v] == 0:
                heapq.heappush(ready, (year[v], v))
    if len(topo) != len(nodes):
        raise ValueError("citation subgraph contains a directed cycle")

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
        "title": plain_text(corpus[w].get("title")),
        "year": corpus[w].get("year"),
        "cited": corpus[w].get("cited_by_count") or 0,
        "authors": (corpus[w].get("authors") or [])[:3],
        "venue": corpus[w].get("venue"),
        "topic": topic(w),
        "seed": w in seeds,
        "source_set": corpus[w].get("source_set"),
        "kriss": corpus[w].get("source_set") == "seed_authors",
    } for w in sorted(nodes, key=lambda wid: (corpus[wid].get("year") or 9999, wid))
    if corpus[w].get("year")]

    if not node_list:
        raise SystemExit("retrieval produced no dated papers for the flow graph")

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
    print(f"nodes={len(node_list)} edges={len(edges)} "
          f"years={min(n['year'] for n in node_list)}-{max(n['year'] for n in node_list)} "
          f"-> {outp}", file=sys.stderr)


if __name__ == "__main__":
    main()
