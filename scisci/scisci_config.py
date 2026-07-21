#!/usr/bin/env python3
"""Central configuration for the SciSci assistant — the single place to point the
system at a different environment. Every value is env-overridable, so the code is
portable: swap the LLM endpoint (any OpenAI-compatible server — Ollama, vLLM,
OpenAI, ...), the models, or the data location without editing scripts.

    export SCISCI_LLM_BASE=http://localhost:11434/v1
    export SCISCI_GEN_MODEL=llama3.1:70b
    export SCISCI_MAILTO=you@example.org

A `.env` file at the repo root is loaded automatically (real env vars win),
so machine-specific values (endpoint IP, your email) stay out of the repo.
"""
import os
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv():
    """Minimal .env loader: KEY=VALUE lines, '#' comments. Real env wins."""
    p = _ROOT / ".env"
    if not p.exists():
        return
    for line in p.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, _, v = line.partition("=")
        k, v = k.strip(), v.split("#")[0].strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


_load_dotenv()

# ---- LLM endpoint (OpenAI-compatible) ----
LLM_BASE = os.environ.get("SCISCI_LLM_BASE", "http://localhost:11434/v1")
LLM_API_KEY = os.environ.get("SCISCI_LLM_API_KEY", "not-needed")   # OpenAI-compat servers ignore this

# ---- models (override per environment) ----
GEN_MODEL = os.environ.get("SCISCI_GEN_MODEL", "gpt-oss:120b")           # synthesis/labels/narratives
ANSWER_MODEL = os.environ.get("SCISCI_ANSWER_MODEL", "qwen3-coder-next:latest")  # ask.py answer
JUDGE_MODEL = os.environ.get("SCISCI_JUDGE_MODEL", "gpt-oss:120b")       # eval judge
SMALL_MODEL = os.environ.get("SCISCI_SMALL_MODEL", "hf:Qwen/Qwen3-4B-Instruct-2507")  # local small
EMBED_MODEL = os.environ.get("SCISCI_EMBED_MODEL", "BAAI/bge-m3")
RERANK_MODEL = os.environ.get("SCISCI_RERANK_MODEL", "BAAI/bge-reranker-v2-m3")

# ---- data / API ----
MAILTO = os.environ.get("SCISCI_MAILTO", "you@example.org")    # OpenAlex/S2 polite pool — set yours in .env
ROOT = Path(os.environ.get("SCISCI_ROOT", str(Path(__file__).resolve().parent.parent)))
DATA = ROOT / "data"


def summary():
    return {
        "LLM_BASE": LLM_BASE, "GEN_MODEL": GEN_MODEL, "ANSWER_MODEL": ANSWER_MODEL,
        "JUDGE_MODEL": JUDGE_MODEL, "SMALL_MODEL": SMALL_MODEL,
        "EMBED_MODEL": EMBED_MODEL, "RERANK_MODEL": RERANK_MODEL, "ROOT": str(ROOT),
    }


if __name__ == "__main__":
    import json
    print(json.dumps(summary(), indent=2, ensure_ascii=False))
