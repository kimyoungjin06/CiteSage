#!/usr/bin/env python3
"""Does topic-synthesis (79% of real demand) need a bigger retrieval budget?

Answer the organic topic_synthesis demand questions with chunks+reranker at
k=8 (current) vs k=16, and judge PAIRWISE (position-swapped to cancel order
bias) on comprehensiveness + accuracy. No gold answers needed — this is a
comparative test of a cheap parameter, not a GraphRAG build.

Output: data/eval/synthesis_ab.jsonl
"""

import json
import sys
import urllib.request
from pathlib import Path

import ask
from evaluate import llm

ROOT = Path(__file__).resolve().parent.parent
SHARP = ROOT / "data" / "eval" / "demand_questions_sharp.json"
OUT = ROOT / "data" / "eval" / "synthesis_ab.jsonl"
GEN_MODEL = "gpt-oss:20b"
JUDGE = "gpt-oss:120b"

SYS = ("You are a research assistant for the Science of Science. Synthesize an "
       "answer from the provided papers, concise but covering the main distinct "
       "points/works. Cite as [W...].")

JUDGE_PROMPT = """Two assistant answers to the same research question. Judge which
better synthesizes the literature: more comprehensive coverage of distinct
relevant points, accurate, well-grounded.

Question: {q}

Answer A:
{a}

Answer B:
{b}

Respond ONLY JSON: {{"winner": "A" or "B" or "tie", "why": "..."}}"""


def answer_k(question, stores, k):
    meta, ids, emb, bm25, graph = stores
    old = ask.CONTEXT_PAPERS
    ask.CONTEXT_PAPERS = k
    try:
        wids = ask.retrieve(question, meta, ids, emb, bm25, graph)
    finally:
        ask.CONTEXT_PAPERS = old
    ctx = ask.format_context(wids, meta, query=question)
    return llm([{"role": "system", "content": SYS},
                {"role": "user", "content": f"Papers:\n\n{ctx}\n\nQuestion: {question}"}],
               GEN_MODEL, max_tokens=1000)


def judge_pair(q, ans_a, ans_b):
    out = llm([{"role": "user", "content": JUDGE_PROMPT.format(q=q, a=ans_a, b=ans_b)}],
              JUDGE, temperature=0.0, max_tokens=1200)
    s, e = out.find("{"), out.rfind("}")
    try:
        return json.loads(out[s:e + 1]).get("winner", "tie")
    except Exception:
        return "tie"


def main():
    rows = json.load(SHARP.open())
    qs = [r["question"] for r in rows if r.get("kind") == "topic_synthesis"]
    print(f"topic_synthesis questions: {len(qs)}", file=sys.stderr)
    stores = ask.load_all()

    tally = {"k8": 0, "k16": 0, "tie": 0}
    with OUT.open("w") as f:
        for i, q in enumerate(qs):
            a8 = answer_k(q, stores, 8)
            a16 = answer_k(q, stores, 16)
            # position-swapped double judge to cancel order bias
            w1 = judge_pair(q, a8, a16)     # A=k8, B=k16
            w2 = judge_pair(q, a16, a8)     # A=k16, B=k8
            v1 = {"A": "k8", "B": "k16", "tie": "tie"}[w1]
            v2 = {"A": "k16", "B": "k8", "tie": "tie"}[w2]
            if v1 == v2:
                verdict = v1
            else:
                verdict = "tie"             # judges disagree on order → tie
            tally[verdict] += 1
            f.write(json.dumps({"question": q, "verdict": verdict,
                                "a_k8": a8, "a_k16": a16}, ensure_ascii=False) + "\n")
            print(f"[{i+1}/{len(qs)}] {verdict}", file=sys.stderr)

    n = sum(tally.values())
    print(f"\nPAIRWISE (n={n}): k=16 wins {tally['k16']} | k=8 wins {tally['k8']} | tie {tally['tie']}")


if __name__ == "__main__":
    main()
