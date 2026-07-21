#!/usr/bin/env python3
"""Citation-intent typing for the corpus citation graph.

For a directed citation edge (source cites target), locate the sentence in the
source's full text that mentions the target (author-year match) and classify
the *intent* of that citation into a small taxonomy. Results cached to
data/index/cite_intent.jsonl (key "source#target").

This turns the free-but-untyped citation graph into a typed knowledge graph:
graph expansion can then keep only content-bearing edges (extends / compares /
disputes / supports) and drop background name-drops that add retrieval noise.
"""

import json
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data" / "corpus" / "openalex_scisci.jsonl"
CHUNK_META = ROOT / "data" / "index" / "chunks" / "chunk_meta.jsonl"
CACHE = ROOT / "data" / "index" / "cite_intent.jsonl"

from scisci_config import LLM_BASE  # noqa: E402
from scisci_config import GEN_MODEL as MODEL  # noqa: E402

# content-bearing intents are useful for synthesis; background is noise
CONTENT_BEARING = {"extends", "uses_method", "compares", "disputes", "supports"}
TAXONOMY = "extends | uses_method | compares | disputes | supports | background | unknown"

PROMPT = """A source paper cites a target paper. Below is the sentence(s) from the
source that cite the target. Classify the INTENT of this citation.

Target paper: {target_title}
Citing sentence(s): {context}

Choose ONE label:
- extends: builds on / continues the target's work
- uses_method: uses the target's data, method, or tool
- compares: compares or contrasts findings with the target
- disputes: challenges, criticizes, or contradicts the target
- supports: cites the target as evidence confirming a claim
- background: mere background mention / name-drop, no substantive relation
- unknown: cannot tell

Respond with ONLY JSON: {{"intent": "<label>"}}"""

_source_text = None
_cache = None


def load_source_text():
    """Reconstruct per-work full text by concatenating its chunks."""
    global _source_text
    if _source_text is None:
        by_work = {}
        with CHUNK_META.open() as f:
            for line in f:
                r = json.loads(line)
                by_work.setdefault(r["work_id"], []).append(r["text"])
        _source_text = {w: " ".join(t) for w, t in by_work.items()}
    return _source_text


def load_cache():
    global _cache
    if _cache is None:
        _cache = {}
        if CACHE.exists():
            with CACHE.open() as f:
                for line in f:
                    r = json.loads(line)
                    _cache[r["key"]] = r["intent"]
    return _cache


def _surname(name):
    return re.sub(r"[^a-zA-Z]", "", (name or "").split()[-1]) if name else ""


def find_context(source_id, target_meta, window=350):
    text = load_source_text().get(source_id)
    if not text or not target_meta.get("authors"):
        return None
    surname = _surname(target_meta["authors"][0])
    year = str(target_meta.get("year") or "")
    if len(surname) < 3:
        return None
    for m in re.finditer(re.escape(surname), text):
        seg = text[max(0, m.start() - window):m.start() + window]
        if year and year in seg:                 # author + year co-occur → citation
            return seg
    # fallback: surname + "et al"
    m = re.search(re.escape(surname) + r"\s+et\s+al", text)
    if m:
        return text[max(0, m.start() - window):m.start() + window]
    return None


def llm(prompt, max_tokens=1200):
    body = json.dumps({"model": MODEL, "messages": [{"role": "user", "content": prompt}],
                       "temperature": 0.0, "max_tokens": max_tokens}).encode()
    req = urllib.request.Request(f"{LLM_BASE}/chat/completions", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.load(resp)["choices"][0]["message"]["content"]


def classify_edge(source_id, target_id, corpus):
    """Return an intent label for source->target, using cache. 'no_context' if
    the citing sentence can't be located (common with numeric-style refs)."""
    cache = load_cache()
    key = f"{source_id}#{target_id}"
    if key in cache:
        return cache[key]
    tgt = corpus.get(target_id)
    intent = "no_context"
    if tgt:
        ctx = find_context(source_id, tgt)
        if ctx:
            try:
                out = llm(PROMPT.format(target_title=tgt.get("title", ""), context=ctx))
                s, e = out.find("{"), out.rfind("}")
                intent = json.loads(out[s:e + 1]).get("intent", "unknown")
            except Exception:
                intent = "unknown"
    cache[key] = intent
    with CACHE.open("a") as f:
        f.write(json.dumps({"key": key, "intent": intent}) + "\n")
    return intent


if __name__ == "__main__":
    import sys
    corpus = {json.loads(l)["id"]: json.loads(l) for l in CORPUS.open()}
    src, tgt = sys.argv[1], sys.argv[2]
    print(classify_edge(src, tgt, corpus))
