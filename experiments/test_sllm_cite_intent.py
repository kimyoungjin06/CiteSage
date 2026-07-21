#!/usr/bin/env python3
"""Can a small LLM label citation intent from the actual citing sentence?

Extraction: Semantic Scholar `contexts` gives the real citing sentences (no PDF
parsing — our own-PDF approach was 18% coverage). Classification: run Qwen3-4B
(local) vs gpt-oss:120b (reference) on the same contexts, into our 6-type
ontology, and measure agreement. S2's own coarse intent is shown for reference.

Output: data/eval/sllm_cite_intent.jsonl
"""
import json, sys, urllib.request
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluate import hf_generate  # local 4B path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data" / "corpus" / "openalex_scisci.jsonl"
OUT = ROOT / "data" / "eval" / "sllm_cite_intent.jsonl"
from scisci_config import LLM_BASE  # noqa: E402
BIG = "gpt-oss:120b"
SMALL = "hf:Qwen/Qwen3-4B-Instruct-2507"

LABELS = ["extends", "uses_method", "compares", "disputes", "supports", "background"]
PROMPT = """A source paper cites another paper. Here is the exact sentence from the
source that makes the citation (the citation is marked in the text):

"{ctx}"

Classify the INTENT of this citation as exactly one of:
- extends: builds on / continues the cited work
- uses_method: uses the cited paper's data, method, or tool
- compares: compares or contrasts findings with the cited paper
- disputes: challenges, criticizes, or contradicts the cited paper
- supports: cites it as evidence confirming a claim
- background: background mention / general reference, no substantive relation

Respond with ONLY JSON: {{"intent":"<label>"}}"""


def ollama(prompt, model, max_tokens=1200):
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}],
                       "temperature": 0.0, "max_tokens": max_tokens}).encode()
    req = urllib.request.Request(f"{LLM_BASE}/chat/completions", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.load(r)["choices"][0]["message"]["content"]


def parse(txt):
    s, e = txt.find("{"), txt.rfind("}")
    try:
        v = json.loads(txt[s:e + 1]).get("intent", "").strip().lower()
        return v if v in LABELS else "?"
    except Exception:
        return "?"


def s2_contexts(doi, corpus_dois):
    url = (f"https://api.semanticscholar.org/graph/v1/paper/DOI:{doi}/references"
           f"?fields=contexts,intents,externalIds&limit=100")
    req = urllib.request.Request(url, headers={"User-Agent": "scisci-assistant/0.1"})
    with urllib.request.urlopen(req, timeout=40) as r:
        data = json.load(r).get("data") or []
    out = []
    for ref in data:
        ctxs = ref.get("contexts") or []
        if not ctxs:
            continue
        out.append({"ctx": ctxs[0][:600], "s2": ref.get("intents") or []})
    return out


def main():
    import time
    corpus = [json.loads(l) for l in CORPUS.open()]
    dois = {(r.get("doi") or "").lower().replace("https://doi.org/", "") for r in corpus}
    # a few high-citation core papers as citation sources
    srcs = sorted((r for r in corpus if r.get("doi")),
                  key=lambda r: -(r.get("cited_by_count") or 0))[:12]
    samples = []
    for r in srcs:
        doi = r["doi"].lower().replace("https://doi.org/", "")
        try:
            for c in s2_contexts(doi, dois):
                samples.append(c)
        except Exception as e:
            print(f"  s2 err {doi}: {e}", file=sys.stderr)
        time.sleep(1.05)
        if len(samples) >= 60:
            break
    samples = samples[:60]
    print(f"citation contexts collected: {len(samples)}", file=sys.stderr)

    rows, agree, big_dist = [], 0, Counter()
    for i, s in enumerate(samples):
        p = PROMPT.format(ctx=s["ctx"])
        big = parse(ollama(p, BIG))
        small = parse(hf_generate([{"role": "user", "content": p}], SMALL[3:], 0.0, 300))
        big_dist[big] += 1
        if big != "?" and big == small:
            agree += 1
        rows.append({**s, "big": big, "small": small})
        if i % 10 == 0:
            print(f"[{i}/{len(samples)}] big={big} small={small}", file=sys.stderr)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    valid = [r for r in rows if r["big"] != "?"]
    ag = sum(1 for r in valid if r["big"] == r["small"]) / max(len(valid), 1)
    print(f"\nN={len(rows)} (valid big={len(valid)})")
    print(f"4B vs 120B agreement: {ag:.0%}")
    print(f"120B label dist: {dict(big_dist)}")


if __name__ == "__main__":
    main()
