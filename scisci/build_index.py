#!/usr/bin/env python3
"""Build the retrieval indexes for the SciSci corpus.

Outputs under data/index/:
- embeddings.npy + ids.json  : bge-m3 dense vectors over title+abstract
- bm25/                      : bm25s lexical index
- graph.json                 : heterogeneous graph (paper-paper citations,
                               paper-author, paper-topic edges), node-link format

MiniRAG-style design: entities (authors, topics) and relations (citations)
come from OpenAlex metadata directly — no LLM extraction pass needed.
"""

import json
import sys
from pathlib import Path

import bm25s
import networkx as nx
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data" / "corpus" / "openalex_scisci.jsonl"
IDX = ROOT / "data" / "index"


def load_corpus():
    rows = []
    with CORPUS.open() as f:
        for line in f:
            rows.append(json.loads(line))
    return rows


def doc_text(r):
    parts = [r.get("title") or ""]
    if r.get("abstract"):
        parts.append(r["abstract"])
    return ". ".join(parts)


def build_dense(rows):
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer("BAAI/bge-m3")
    # title+abstract stays well under 512 tokens; capping avoids OOM on outliers
    model.max_seq_length = 512
    texts = [doc_text(r) for r in rows]
    emb = model.encode(
        texts, batch_size=16, show_progress_bar=True,
        normalize_embeddings=True,
    )
    np.save(IDX / "embeddings.npy", emb.astype(np.float32))
    (IDX / "ids.json").write_text(json.dumps([r["id"] for r in rows]))
    print(f"dense: {emb.shape}", file=sys.stderr)


def build_bm25(rows):
    texts = [doc_text(r) for r in rows]
    tokens = bm25s.tokenize(texts, stopwords="en")
    retriever = bm25s.BM25()
    retriever.index(tokens)
    retriever.save(str(IDX / "bm25"))
    print("bm25: done", file=sys.stderr)


def build_graph(rows):
    in_corpus = {r["id"] for r in rows}
    g = nx.Graph()
    for r in rows:
        g.add_node(r["id"], kind="paper", year=r.get("year"),
                   cited=r.get("cited_by_count"))
        for ref in r.get("referenced_works") or []:
            if ref in in_corpus:
                g.add_edge(r["id"], ref, kind="cites")
        for aid, aname in zip(r.get("author_ids") or [], r.get("authors") or []):
            anode = f"author:{aid}"
            if not g.has_node(anode):
                g.add_node(anode, kind="author", name=aname)
            g.add_edge(r["id"], anode, kind="authored")
        for t in r.get("topics") or []:
            tnode = f"topic:{t}"
            if not g.has_node(tnode):
                g.add_node(tnode, kind="topic")
            g.add_edge(r["id"], tnode, kind="about")
    data = nx.node_link_data(g, edges="edges")
    (IDX / "graph.json").write_text(json.dumps(data))
    n_cite = sum(1 for _, _, d in g.edges(data=True) if d["kind"] == "cites")
    print(f"graph: {g.number_of_nodes()} nodes, {g.number_of_edges()} edges "
          f"({n_cite} citation edges)", file=sys.stderr)


def main():
    IDX.mkdir(parents=True, exist_ok=True)
    rows = load_corpus()
    print(f"corpus: {len(rows)}", file=sys.stderr)
    if not (IDX / "bm25").exists():
        build_bm25(rows)
    if not (IDX / "graph.json").exists():
        build_graph(rows)
    build_dense(rows)
    print("all indexes built")


if __name__ == "__main__":
    main()
