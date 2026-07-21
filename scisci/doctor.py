#!/usr/bin/env python3
"""Preflight check: is this environment ready to run the SciSci assistant?

Verifies the configured LLM endpoint is reachable and the models exist, whether
a GPU is available, and which data artifacts (corpus, indexes) are present. Run
this first when setting the system up somewhere new.

    uv run python scisci/doctor.py
"""
import json
import sys
import urllib.request

import scisci_config as cfg

OK, WARN, BAD = "\033[32m✓\033[0m", "\033[33m!\033[0m", "\033[31m✗\033[0m"


def check_llm():
    print("\nLLM endpoint")
    print(f"  base: {cfg.LLM_BASE}")
    try:
        req = urllib.request.Request(
            f"{cfg.LLM_BASE}/models",
            headers={"Authorization": f"Bearer {cfg.LLM_API_KEY}"})
        with urllib.request.urlopen(req, timeout=8) as r:
            data = json.load(r)
        avail = {m.get("id") for m in data.get("data", [])}
        print(f"  {OK} reachable, {len(avail)} models")
        for role, name in [("GEN", cfg.GEN_MODEL), ("ANSWER", cfg.ANSWER_MODEL),
                           ("JUDGE", cfg.JUDGE_MODEL)]:
            mark = OK if name in avail else WARN
            print(f"    {mark} {role}: {name}" + ("" if name in avail else "  (not served here)"))
    except Exception as e:
        print(f"  {BAD} unreachable: {e}")
        print(f"      set SCISCI_LLM_BASE to a running OpenAI-compatible endpoint")


def check_gpu():
    print("\nGPU (for embeddings / local small model)")
    try:
        import torch
        if torch.cuda.is_available():
            print(f"  {OK} {torch.cuda.get_device_name(0)} "
                  f"({torch.cuda.get_device_properties(0).total_memory // 2**30} GB)")
        else:
            print(f"  {WARN} no CUDA — embeddings/reranker run on CPU (slow but works)")
    except ImportError:
        print(f"  {WARN} torch not installed")


def check_data():
    print("\nData artifacts")
    items = [
        ("corpus", cfg.DATA / "corpus" / "openalex_scisci.jsonl"),
        ("dense index", cfg.DATA / "index" / "embeddings.npy"),
        ("bm25 index", cfg.DATA / "index" / "bm25"),
        ("citation graph", cfg.DATA / "index" / "graph.json"),
        ("chunk index", cfg.DATA / "index" / "chunks" / "chunk_emb.npy"),
        ("PDFs", cfg.DATA / "pdfs"),
    ]
    for name, p in items:
        if p.exists():
            n = len(list(p.glob("*"))) if p.is_dir() else ""
            print(f"  {OK} {name}{f' ({n} files)' if n != '' else ''}")
        else:
            print(f"  {WARN} {name} missing — run: uv run python scisci/build_index.py")


def main():
    print("=" * 52)
    print("SciSci assistant — environment doctor")
    print("=" * 52)
    print("\nConfig (override via SCISCI_* env vars):")
    for k, v in cfg.summary().items():
        print(f"  {k} = {v}")
    check_llm()
    check_gpu()
    check_data()
    print("\nTip: `uv run python scisci/ask.py \"your question\"`\n")


if __name__ == "__main__":
    main()
