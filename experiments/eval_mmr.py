#!/usr/bin/env python3
"""A/B: chunks+reranker vs chunks+reranker+MMR on topic_synthesis demand Qs.
Position-swapped pairwise judge. Tests whether GraphRAG's diversity mechanism,
borrowed as MMR, improves multi-paper synthesis. Output: data/eval/mmr_ab.jsonl
"""
import json, sys
from pathlib import Path
import ask
from evaluate import llm

ROOT = Path(__file__).resolve().parent.parent
SHARP = ROOT / "data" / "eval" / "demand_questions_sharp.json"
OUT = ROOT / "data" / "eval" / "mmr_ab.jsonl"
GEN, JUDGE = "gpt-oss:20b", "gpt-oss:120b"
SYS = ("You are a research assistant for the Science of Science. Synthesize an "
       "answer from the provided papers, covering the main distinct points/works. Cite as [W...].")
JP = """Two answers to the same research question. Which better synthesizes the
literature: broader coverage of DISTINCT relevant points, accurate, grounded?
Question: {q}
Answer A:
{a}
Answer B:
{b}
Respond ONLY JSON: {{"winner":"A"|"B"|"tie"}}"""


def gen(q, stores):
    wids = ask.retrieve(q, *stores)
    ctx = ask.format_context(wids, stores[0], query=q)
    return llm([{"role": "system", "content": SYS},
                {"role": "user", "content": f"Papers:\n\n{ctx}\n\nQuestion: {q}"}],
               GEN, max_tokens=1000)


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
    tally = {"base": 0, "mmr": 0, "tie": 0}
    with OUT.open("w") as f:
        for i, q in enumerate(qs):
            ask.MMR = False
            base = gen(q, stores)
            ask.MMR = True
            mmr = gen(q, stores)
            w1 = judge(q, base, mmr)   # A=base B=mmr
            w2 = judge(q, mmr, base)   # A=mmr B=base
            v1 = {"A": "base", "B": "mmr", "tie": "tie"}[w1]
            v2 = {"A": "mmr", "B": "base", "tie": "tie"}[w2]
            verdict = v1 if v1 == v2 else "tie"
            tally[verdict] += 1
            f.write(json.dumps({"question": q, "verdict": verdict,
                                "base": base, "mmr": mmr}, ensure_ascii=False) + "\n")
            print(f"[{i+1}/{len(qs)}] {verdict}", file=sys.stderr)
    n = sum(tally.values())
    print(f"\nMMR A/B (n={n}, lambda={ask.MMR_LAMBDA}): "
          f"mmr {tally['mmr']} | base {tally['base']} | tie {tally['tie']}")


if __name__ == "__main__":
    main()
