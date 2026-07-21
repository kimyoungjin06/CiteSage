#!/usr/bin/env python3
"""Annotate corpus citation edges with Semantic Scholar citation intents.

For each source paper (with a DOI) among the most-cited corpus papers, fetch its
outgoing references from Semantic Scholar with intents + isInfluential, map each
cited paper back to a corpus work id by DOI, and store the typed edge.

Output: data/index/edge_intent.jsonl  {source, target, intents:[...], influential:bool}
Turns the free-but-untyped citation graph into a typed one so retrieval can keep
content-bearing edges (methodology/result/influential) and drop background noise.
"""

import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data" / "corpus" / "openalex_scisci.jsonl"
OUT = ROOT / "data" / "index" / "edge_intent.jsonl"
N_SOURCES = 900          # most-cited corpus papers to annotate as sources
S2 = "https://api.semanticscholar.org/graph/v1"


def norm_doi(doi):
    if not doi:
        return None
    return doi.lower().replace("https://doi.org/", "").strip()


def s2_references(doi):
    url = (f"{S2}/paper/DOI:{doi}/references"
           f"?fields=intents,isInfluential,externalIds&limit=200")
    req = urllib.request.Request(url, headers={"User-Agent": "scisci-assistant/0.1"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.load(r).get("data") or []


def main():
    corpus = [json.loads(l) for l in CORPUS.open()]
    doi2wid = {norm_doi(r.get("doi")): r["id"] for r in corpus if r.get("doi")}

    sources = sorted((r for r in corpus if r.get("doi")),
                     key=lambda r: -(r.get("cited_by_count") or 0))[:N_SOURCES]

    done = set()
    if OUT.exists():
        with OUT.open() as f:
            done = {json.loads(l).get("_source_done") for l in f
                    if l.startswith('{"_source_done"')}

    n_edge = 0
    with OUT.open("a") as f:
        for i, src in enumerate(sources):
            if src["id"] in done:
                continue
            try:
                refs = s2_references(norm_doi(src["doi"]))
            except Exception as e:
                print(f"  {src['id']} error: {e}", file=sys.stderr)
                time.sleep(2)
                continue
            for ref in refs:
                cp = ref.get("citedPaper") or {}
                ext = cp.get("externalIds") or {}
                tgt = doi2wid.get(norm_doi(ext.get("DOI")))
                if not tgt or tgt == src["id"]:
                    continue           # only edges inside our corpus matter
                f.write(json.dumps({
                    "source": src["id"], "target": tgt,
                    "intents": ref.get("intents") or [],
                    "influential": bool(ref.get("isInfluential")),
                }) + "\n")
                n_edge += 1
            f.write(json.dumps({"_source_done": src["id"]}) + "\n")
            f.flush()
            if i % 50 == 0:
                print(f"[{i}/{len(sources)}] edges={n_edge}", file=sys.stderr)
            time.sleep(1.05)          # unauthenticated S2 rate limit
    print(f"typed edges written: {n_edge} -> {OUT}")


if __name__ == "__main__":
    main()
