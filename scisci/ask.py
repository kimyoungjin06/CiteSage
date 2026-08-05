#!/usr/bin/env python3
"""Query the SciSci assistant: hybrid retrieval -> graph expansion -> generation.

Usage:
  uv run python scisci/ask.py "why do small teams disrupt science?"
  uv run python scisci/ask.py --retrieval-only "..."
  uv run python scisci/ask.py --model gpt-oss:20b "..."

Pipeline (MiniRAG-flavored):
1. dense (bge-m3) + BM25 top-k, fused with reciprocal rank fusion
2. expand seeds one hop over the citation graph (in-corpus edges only)
3. top papers by fused score -> context block
4. generator: OpenAI-compatible endpoint (default: local Ollama server)
"""

import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path

import bm25s
import networkx as nx
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
IDX = ROOT / "data" / "index"
CORPUS = ROOT / "data" / "corpus" / "openalex_scisci.jsonl"

from scisci_config import LLM_BASE, LLM_API_KEY, EMBED_MODEL, RERANK_MODEL  # noqa: E402
from scisci_config import ANSWER_MODEL as LLM_MODEL  # noqa: E402


def _llm_headers():
    """Auth header so hosted OpenAI-compatible endpoints work, not just Ollama."""
    h = {"Content-Type": "application/json"}
    if LLM_API_KEY and LLM_API_KEY != "not-needed":
        h["Authorization"] = f"Bearer {LLM_API_KEY}"
    return h

TOP_K = 30          # per retriever, pre-fusion
SEEDS = 10          # fused seeds used for graph expansion
CONTEXT_PAPERS = 8  # papers placed in the prompt
# Defaults reflect the evaluated best config: reranker + PDF chunks ON (both won
# on the hard eval — Korean 0.8->1.2, fulltext 0.1->1.1). Set the env var to "0"
# to disable. GRAPH/MMR stay OFF by default (they did not beat this baseline).
RERANK = os.environ.get("SCISCI_RERANK", "1") != "0"   # cross-encoder rerank
CHUNKS = os.environ.get("SCISCI_CHUNKS", "1") != "0"   # add PDF body chunks
GRAPH = os.environ.get("SCISCI_GRAPH") == "1"          # graph-coupled expansion (off)
ONTOLOGY = os.environ.get("SCISCI_ONTOLOGY") == "1"  # keep only content-bearing edges
RELANNO = os.environ.get("SCISCI_RELANNO") == "1"    # annotate context with typed edge relations
MMR = os.environ.get("SCISCI_MMR") == "1"            # diversity-aware selection (borrowed from GraphRAG)
MMR_LAMBDA = float(os.environ.get("SCISCI_MMR_LAMBDA", "0.6"))
CONTEXT_CHUNKS = 4  # body-text chunks appended when CHUNKS is on
GRAPH_ANCHORS = 4   # top reranked papers whose neighbors join the pool
GRAPH_NEIGHBORS = 6 # citation neighbors added per anchor

_edge_intent = None


def get_edge_intent():
    """Load typed citation edges (Semantic Scholar intents). Returns a dict
    keyed 'source#target' -> {intents:set, influential:bool}."""
    global _edge_intent
    if _edge_intent is None:
        _edge_intent = {}
        path = IDX / "edge_intent.jsonl"
        if path.exists():
            for line in path.open():
                r = json.loads(line)
                if "source" not in r:
                    continue
                _edge_intent[f"{r['source']}#{r['target']}"] = {
                    "intents": set(r.get("intents") or []),
                    "influential": r.get("influential", False),
                }
    return _edge_intent


def edge_is_content_bearing(source, target):
    """Drop an edge only when S2 EXPLICITLY marks it background-only.

    S2 leaves ~85% of real citations unlabeled, so absence of a method/result
    intent is not evidence of noise. We prune conservatively: keep unless the
    edge is labeled background (and nothing substantive) and not influential."""
    e = get_edge_intent().get(f"{source}#{target}") or \
        get_edge_intent().get(f"{target}#{source}")
    if e is None:
        return True                       # not covered by S2: keep
    if e["influential"] or (e["intents"] & {"methodology", "result"}):
        return True                       # substantive: keep
    if e["intents"] == {"background"}:
        return False                      # explicitly background-only: drop
    return True                           # unlabeled: keep (don't over-prune)

_chunks = None


def get_chunks():
    """Lazy-load the PDF chunk index: (embeddings, list-of-meta)."""
    global _chunks
    if _chunks is None:
        cdir = IDX / "chunks"
        emb = np.load(cdir / "chunk_emb.npy")
        meta = [json.loads(l) for l in (cdir / "chunk_meta.jsonl").open()]
        _chunks = (emb, meta)
    return _chunks


def retrieve_chunks(query, k=CONTEXT_CHUNKS):
    emb, meta = get_chunks()
    qv = get_encoder().encode([query], normalize_embeddings=True)[0]
    top = np.argsort(emb @ qv)[::-1][:k]
    return [meta[i] for i in top]

_reranker = None


def get_reranker():
    global _reranker
    if _reranker is None:
        from sentence_transformers import CrossEncoder
        _reranker = CrossEncoder(RERANK_MODEL, max_length=512)
    return _reranker


def load_all():
    meta = {}
    with CORPUS.open() as f:
        for line in f:
            r = json.loads(line)
            meta[r["id"]] = r
    ids = json.loads((IDX / "ids.json").read_text())
    emb = np.load(IDX / "embeddings.npy")
    bm25 = bm25s.BM25.load(str(IDX / "bm25"))
    graph = nx.node_link_graph(json.loads((IDX / "graph.json").read_text()), edges="edges")
    return meta, ids, emb, bm25, graph


def rrf(rank_lists, k=60):
    scores = {}
    for ranks in rank_lists:
        for pos, doc in enumerate(ranks):
            scores[doc] = scores.get(doc, 0.0) + 1.0 / (k + pos + 1)
    return sorted(scores, key=scores.get, reverse=True), scores


_encoder = None


def get_encoder():
    global _encoder
    if _encoder is None:
        from sentence_transformers import SentenceTransformer
        _encoder = SentenceTransformer(EMBED_MODEL)
        _encoder.max_seq_length = 512
    return _encoder


def retrieve(query, meta, ids, emb, bm25, graph):
    qv = get_encoder().encode([query], normalize_embeddings=True)[0]
    dense_rank = [ids[i] for i in np.argsort(emb @ qv)[::-1][:TOP_K]]

    qtok = bm25s.tokenize([query], stopwords="en")
    res, _ = bm25.retrieve(qtok, k=TOP_K)
    bm25_rank = [ids[i] for i in res[0]]

    fused, scores = rrf([dense_rank, bm25_rank])
    seeds = fused[:SEEDS]

    # one-hop citation expansion: neighbors inherit a fraction of the seed score
    for s in seeds:
        if s not in graph:
            continue
        for nb in graph.neighbors(s):
            if graph.nodes[nb].get("kind") == "paper" and \
               graph.edges[s, nb].get("kind") == "cites":
                scores[nb] = scores.get(nb, 0.0) + 0.3 * scores[s]

    ranked = [w for w in sorted(scores, key=scores.get, reverse=True) if w in meta]
    if not RERANK:
        return ranked[:CONTEXT_PAPERS]

    pool = ranked[:24]
    if GRAPH:
        pool = graph_expand_pool(query, pool, meta, graph)
    texts = [f"{meta[w].get('title') or ''}. {(meta[w].get('abstract') or '')[:800]}"
             for w in pool]
    ce_scores = get_reranker().predict([(query, t) for t in texts])
    if MMR:
        return mmr_select(pool, ce_scores, ids, emb)
    order = sorted(range(len(pool)), key=lambda i: -ce_scores[i])
    return [pool[i] for i in order[:CONTEXT_PAPERS]]


def mmr_select(pool, rel_scores, ids, emb, lam=MMR_LAMBDA):
    """Maximal Marginal Relevance: pick papers that are relevant to the query
    (reranker score) yet diverse from those already picked (embedding cosine),
    so the context covers distinct facets instead of near-duplicates."""
    id2i = {w: i for i, w in enumerate(ids)}
    idx = [i for i in range(len(pool)) if pool[i] in id2i]
    if not idx:
        order = sorted(range(len(pool)), key=lambda i: -rel_scores[i])
        return [pool[i] for i in order[:CONTEXT_PAPERS]]
    vecs = {i: emb[id2i[pool[i]]] for i in idx}
    # min-max normalise relevance so it's comparable to cosine sim in [0,1]
    rs = np.array([rel_scores[i] for i in idx], dtype=float)
    rng = rs.max() - rs.min()
    reln = {i: (rel_scores[i] - rs.min()) / rng if rng else 1.0 for i in idx}

    selected, remaining = [], list(idx)
    while remaining and len(selected) < CONTEXT_PAPERS:
        best, best_score = None, -1e9
        for i in remaining:
            div = max((float(vecs[i] @ vecs[j]) for j in selected), default=0.0)
            score = lam * reln[i] - (1 - lam) * div
            if score > best_score:
                best, best_score = i, score
        selected.append(best)
        remaining.remove(best)
    return [pool[i] for i in selected]


def graph_expand_pool(query, pool, meta, graph):
    """Add citation + co-citation neighbours of the top anchors to the rerank
    pool, so a paper linked to a strong hit can compete on its OWN relevance
    (unlike score-propagation, which rarely lifts a neighbour into the top-k)."""
    # rank the current pool by the query to pick anchors
    texts = [f"{meta[w].get('title') or ''}. {(meta[w].get('abstract') or '')[:400]}"
             for w in pool]
    ce = get_reranker().predict([(query, t) for t in texts])
    anchors = [pool[i] for i in sorted(range(len(pool)), key=lambda i: -ce[i])[:GRAPH_ANCHORS]]

    extra = {}
    for a in anchors:
        if a not in graph:
            continue
        # direct citation neighbours
        cites = [nb for nb in graph.neighbors(a)
                 if graph.nodes[nb].get("kind") == "paper"
                 and graph.edges[a, nb].get("kind") == "cites" and nb in meta]
        # ONTOLOGY: keep only content-bearing citations (method/result/influential),
        # dropping background name-drops that add retrieval noise
        if ONTOLOGY:
            cites = [nb for nb in cites if edge_is_content_bearing(a, nb)]
        for nb in cites:
            extra[nb] = extra.get(nb, 0) + 1
        # co-citation: papers sharing citation neighbours with two+ anchors
        for nb in cites:
            for nb2 in graph.neighbors(nb):
                if graph.nodes.get(nb2, {}).get("kind") == "paper" and nb2 in meta:
                    extra[nb2] = extra.get(nb2, 0) + 0.5
    # prefer neighbours linked to multiple anchors, cap the additions
    add = sorted((w for w in extra if w not in pool),
                 key=lambda w: -extra[w])[:GRAPH_NEIGHBORS * GRAPH_ANCHORS]
    return pool + add


def format_context(work_ids, meta, query=None):
    blocks = []
    for wid in work_ids:
        r = meta[wid]
        authors = ", ".join((r.get("authors") or [])[:5])
        abstract = (r.get("abstract") or "")[:1200]
        blocks.append(
            f"[{wid}] {r.get('title')}\n"
            f"  {authors} ({r.get('year')}), {r.get('venue')}, "
            f"cited {r.get('cited_by_count')}\n"
            f"  {abstract}"
        )
    if CHUNKS and query is not None:
        try:
            chunk_blocks = []
            for c in retrieve_chunks(query):
                wid = c["work_id"]
                title = meta[wid].get("title") if wid in meta else wid
                sec = c.get("section", "body")
                sec_ko = {"methods":"방법","results":"결과","discussion":"논의","conclusion":"결론","intro":"서론","background":"배경"}.get(sec, "본문")
                chunk_blocks.append(f"[{wid}] ({sec_ko} 발췌 · {title})\n  {c['text']}")
            if chunk_blocks:
                blocks.append("Relevant full-text excerpts:\n\n" +
                              "\n\n".join(chunk_blocks))
        except FileNotFoundError:
            pass   # chunk index not built — degrade to abstract-only context
    if RELANNO:
        rel = relationship_annotations(work_ids)
        if rel:
            blocks.append("Citation relationships among these papers "
                          "(use them to synthesize):\n" + rel)
    return "\n\n".join(blocks)


REL_PHRASE = {
    "methodology": "{a} builds on or uses the method/data of {b}",
    "result": "{a} compares or contrasts its results with {b}",
    "background": "{a} cites {b} as background",
}


def relationship_annotations(work_ids):
    """List typed citation edges that hold BETWEEN the retrieved papers, so the
    model is told HOW they relate (extends / compares / disputes / influential)
    — the relation multi-hop questions actually ask about."""
    ei = get_edge_intent()
    wset = set(work_ids)
    lines = []
    for a in work_ids:
        for b in work_ids:
            if a == b:
                continue
            e = ei.get(f"{a}#{b}")
            if not e:
                continue
            intents = e["intents"]
            if "result" in intents:
                phrase = REL_PHRASE["result"]
            elif "methodology" in intents:
                phrase = REL_PHRASE["methodology"]
            elif e["influential"]:
                phrase = "{a} is substantially influenced by {b}"
            elif intents == {"background"}:
                continue  # background name-drops aren't useful synthesis signal
            else:
                phrase = "{a} cites {b}"
            lines.append("- " + phrase.format(a=f"[{a}]", b=f"[{b}]"))
    return "\n".join(lines[:12])


def generate(query, context, model_name):
    system = (
        "You are a research assistant specialized in the Science of Science. "
        "Answer using ONLY the provided papers. Cite them inline as [W...]. "
        "If the papers do not contain the answer, say so. "
        "Answer in the same language as the question."
    )
    user = f"Papers:\n\n{context}\n\nQuestion: {query}"
    body = json.dumps({
        "model": model_name,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0.2,
        # Korean answers spend ~2x the tokens of English for the same content and
        # hit the 1600 ceiling mid-citation; override per run, default unchanged.
        "max_tokens": int(os.environ.get("SCISCI_MAX_TOKENS", "1600")),
    }).encode()
    req = urllib.request.Request(
        f"{LLM_BASE}/chat/completions", data=body,
        headers=_llm_headers(),
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        out = json.load(resp)
    return out["choices"][0]["message"]["content"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("--retrieval-only", action="store_true")
    ap.add_argument("--model", default=LLM_MODEL)
    args = ap.parse_args()

    meta, ids, emb, bm25, graph = load_all()
    work_ids = retrieve(args.query, meta, ids, emb, bm25, graph)
    context = format_context(work_ids, meta, query=args.query)

    print("=== retrieved ===", file=sys.stderr)
    for wid in work_ids:
        r = meta[wid]
        print(f"  [{wid}] ({r.get('year')}) {r.get('title')}", file=sys.stderr)

    if args.retrieval_only:
        print(context)
        return

    print(generate(args.query, context, args.model))
    print("\n--- sources ---")
    for wid in work_ids:
        r = meta[wid]
        print(f"[{wid}] {r.get('title')} ({r.get('year')}) https://openalex.org/{wid}")


if __name__ == "__main__":
    main()
