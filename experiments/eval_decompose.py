#!/usr/bin/env python3
"""A/B: single-shot retrieval vs QUERY DECOMPOSITION on topic_synthesis Qs.

Decomposition: LLM splits the question into 2-4 distinct sub-aspects, we retrieve
per sub-aspect (chunks+reranker), union+dedupe the papers, then synthesize. This
attacks the real synthesis bottleneck — covering DISTINCT facets — at the query
level (where MMR's document-level diversity failed).

Position-swapped pairwise judge. Output: data/eval/decompose_ab.jsonl
"""
import json, sys
from pathlib import Path
import ask
from evaluate import llm

ROOT = Path(__file__).resolve().parent.parent
SHARP = ROOT / "data" / "eval" / "demand_questions_sharp.json"
OUT = ROOT / "data" / "eval" / "decompose_ab.jsonl"
GEN, JUDGE = "gpt-oss:20b", "gpt-oss:120b"

SYS = ("You are a research assistant for the Science of Science. Synthesize an "
       "answer from the provided papers, covering the main distinct points/works. Cite as [W...].")

DECOMP = """A researcher asks: "{q}"
List 2-4 DISTINCT sub-aspects to search for separately to answer comprehensively
(e.g. different criticisms, methods, or dimensions). One short search phrase per
line, no numbering, no preamble."""

JP = """Two answers to the same research question. Which better synthesizes the
literature: broader coverage of DISTINCT relevant points, accurate, grounded?
Question: {q}
Answer A:
{a}
Answer B:
{b}
Respond ONLY JSON: {{"winner":"A"|"B"|"tie"}}"""


def synth(q, wids, stores):
    ctx = ask.format_context(wids, stores[0], query=q)
    return llm([{"role": "system", "content": SYS},
                {"role": "user", "content": f"Papers:\n\n{ctx}\n\nQuestion: {q}"}],
               GEN, max_tokens=1000)


def baseline(q, stores):
    return synth(q, ask.retrieve(q, *stores), stores)


def decomposed(q, stores):
    text = llm([{"role": "user", "content": DECOMP.format(q=q)}], GEN,
               max_tokens=300, temperature=0.3)
    subs = [ln.strip(" -*\t") for ln in text.splitlines() if ln.strip()][:4]
    if not subs:
        subs = [q]
    seen, merged = set(), []
    per = max(3, 8 // len(subs))
    old = ask.CONTEXT_PAPERS
    ask.CONTEXT_PAPERS = per
    try:
        for sub in subs:
            for w in ask.retrieve(sub, *stores):
                if w not in seen:
                    seen.add(w)
                    merged.append(w)
    finally:
        ask.CONTEXT_PAPERS = old
    return synth(q, merged[:12], stores), subs


def judge(q, a, b):
    out = llm([{"role": "user", "content": JP.format(q=q, a=a, b=b)}], JUDGE,
              temperature=0.0, max_tokens=1200)
    s, e = out.find("{"), out.rfind("}")
    try:
        return json.loads(out[s:e + 1]).get("winner", "tie")
    except Exception:
        return "tie"


def main():
    qs = [r["question"] for r in json.load(SHARP.open())
          if r.get("kind") == "topic_synthesis"]
    stores = ask.load_all()
    tally = {"base": 0, "decomp": 0, "tie": 0}
    with OUT.open("w") as f:
        for i, q in enumerate(qs):
            b = baseline(q, stores)
            d, subs = decomposed(q, stores)
            w1 = judge(q, b, d)          # A=base B=decomp
            w2 = judge(q, d, b)          # A=decomp B=base
            v1 = {"A": "base", "B": "decomp", "tie": "tie"}[w1]
            v2 = {"A": "decomp", "B": "base", "tie": "tie"}[w2]
            verdict = v1 if v1 == v2 else "tie"
            tally[verdict] += 1
            f.write(json.dumps({"question": q, "verdict": verdict, "subs": subs,
                                "base": b, "decomp": d}, ensure_ascii=False) + "\n")
            print(f"[{i+1}/{len(qs)}] {verdict}  subs={len(subs)}", file=sys.stderr)
    n = sum(tally.values())
    print(f"\nDECOMPOSE A/B (n={n}): decomp {tally['decomp']} | base {tally['base']} | tie {tally['tie']}")


if __name__ == "__main__":
    main()
