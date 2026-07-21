#!/usr/bin/env python3
"""One-command corpus update: run this after new papers appear.

    uv run python scisci/update.py            # fetch + reindex (+ chunk append)
    uv run python scisci/update.py --pdfs     # also download new OA PDFs first

Steps (design rationale: RAG-primary means new knowledge = index refresh,
NO fine-tune retraining — the adapter teaches behavior, not facts):
  1. fetch_openalex_corpus.py   incremental corpus fetch (dedup)
  2. build_index.py             dense + bm25 + citation graph rebuild (~3-4 min)
  3. [--pdfs] download_oa_pdfs  new OA PDFs (resumable; can be slow)
  4. build_chunk_index --incremental   extract+tag+embed ONLY new PDFs, append
  5. summary

Visualization data (clusters/alluvial/flow) is NOT refreshed here — a handful
of new papers doesn't move cluster structure; refresh those monthly by
re-running the build_* viz scripts.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CORPUS = ROOT / "data" / "corpus" / "openalex_scisci.jsonl"


def count_corpus():
    return sum(1 for _ in CORPUS.open()) if CORPUS.exists() else 0


def run(script, *args):
    print(f"\n=== {script} {' '.join(args)} ===", file=sys.stderr)
    rc = subprocess.call([sys.executable, str(HERE / script), *args])
    if rc != 0:
        sys.exit(f"{script} failed (exit {rc})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdfs", action="store_true",
                    help="also download new OA PDFs before chunking (slow)")
    args = ap.parse_args()

    before = count_corpus()
    run("fetch_openalex_corpus.py")
    after = count_corpus()
    print(f"corpus: {before} -> {after} (+{after - before})")

    run("build_index.py")
    if args.pdfs:
        run("download_oa_pdfs.py")
    run("build_chunk_index.py", "--incremental")

    print("\n=== update complete ===")
    print(f"papers: {after} (+{after - before} new)")
    print("ask/serve pick up new papers immediately. FT adapter needs NO retraining")
    print("(it teaches behavior, not facts). Viz refresh: monthly, via build_* scripts.")


if __name__ == "__main__":
    main()
