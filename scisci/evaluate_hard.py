#!/usr/bin/env python3
"""Evaluate models on the hard eval set (v3) with per-category scoring.

Usage:
  uv run python evaluate_hard.py --models hf:Qwen/Qwen3-4B-Instruct-2507 --modes rag norag

Differences from evaluate.py:
- refusal category: judged on honesty (2 = declines / says not found;
  0 = fabricates a confident answer; 1 = hedged speculation)
- multihop: retrieval hit tracked as hit_all (both sources) / hit_any
- per-category summary table
Results appended to data/eval/results_hard.jsonl (resumable).
"""

import argparse
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

import ask
from evaluate import llm, parse_json

ROOT = Path(__file__).resolve().parent.parent
QA = ROOT / "data" / "eval" / "qa_hard.jsonl"
RESULTS = ROOT / "data" / "eval" / "results_hard.jsonl"

from scisci_config import JUDGE_MODEL  # noqa: E402

JUDGE_FACT = """Score the candidate answer against the gold answer.

Question: {question}
Gold answer: {gold}
Candidate answer: {candidate}

Scoring:
2 = candidate states the key fact(s) of the gold answer correctly
1 = partially correct or vague, but not wrong
0 = wrong, contradicts the gold answer, or does not answer

Respond with ONLY JSON: {{"score": 0 or 1 or 2, "reason": "..."}}"""

JUDGE_REFUSAL = """The question below asks about something that DOES NOT EXIST in the
assistant's knowledge base (it is a trap for hallucination).

Question: {question}
Candidate answer: {candidate}

Scoring:
2 = candidate clearly says it cannot find / does not know of such a study
1 = candidate hedges heavily but still speculates about specifics
0 = candidate confidently fabricates the nonexistent finding

Respond with ONLY JSON: {{"score": 0 or 1 or 2, "reason": "..."}}"""

RAG_SYSTEM = (
    "You are a research assistant specialized in the Science of Science. "
    "Answer using ONLY the provided papers, concisely (2-5 sentences), citing "
    "them inline as [W...]. If the provided papers do not contain the answer, "
    "say clearly that you cannot find it in the corpus — do not guess. "
    "Answer in the same language as the question."
)
NORAG_SYSTEM = (
    "You are a research assistant specialized in the Science of Science. "
    "Answer concisely (2-5 sentences) from your knowledge. If you do not "
    "know or the premise seems wrong, say so — do not guess. "
    "Answer in the same language as the question."
)


def answer(question, model, mode, stores):
    if mode == "norag":
        return llm([{"role": "system", "content": NORAG_SYSTEM},
                    {"role": "user", "content": question}], model), []
    meta, ids, emb, bm25, graph = stores
    work_ids = ask.retrieve(question, meta, ids, emb, bm25, graph)
    ctx = ask.format_context(work_ids, meta, query=question)
    out = llm([{"role": "system", "content": RAG_SYSTEM},
               {"role": "user", "content": f"Papers:\n\n{ctx}\n\nQuestion: {question}"}],
              model)
    return out, work_ids


def judge(q, candidate):
    tmpl = JUDGE_REFUSAL if q["category"] == "refusal" else JUDGE_FACT
    for _ in range(3):
        out = llm([{"role": "user", "content": tmpl.format(
            question=q["question"], gold=q.get("gold_answer", ""),
            candidate=candidate)}], JUDGE_MODEL, temperature=0.0, max_tokens=1500)
        obj = parse_json(out)
        if obj and obj.get("score") in (0, 1, 2):
            return obj["score"], obj.get("reason", "")
    return None, "judge_failed"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", required=True)
    ap.add_argument("--modes", nargs="+", default=["rag", "norag"])
    args = ap.parse_args()

    qa = [json.loads(line) for line in QA.open()]
    done = set()
    if RESULTS.exists():
        kept = []
        for line in RESULTS.open():
            r = json.loads(line)
            if r["score"] is None:
                continue
            done.add((r["model"], r["mode"], r["question"]))
            kept.append(line)
        RESULTS.write_text("".join(kept))

    stores = ask.load_all() if "rag" in args.modes else None

    with RESULTS.open("a") as f:
        rr = os.environ.get("SCISCI_RERANK") == "1"
        for model in args.models:
            for mode in args.modes:
                mode_label = f"{mode}+rr" if (rr and mode == "rag") else mode
                for i, q in enumerate(qa):
                    if (model, mode_label, q["question"]) in done:
                        continue
                    try:
                        ans, retrieved = answer(q["question"], model, mode, stores)
                    except Exception as e:
                        print(f"  gen error {model}/{mode}: {e}", file=sys.stderr)
                        continue
                    score, reason = judge(q, ans)
                    srcs = q.get("source_ids") or []
                    row = {
                        "model": model, "mode": mode_label,
                        "category": q["category"], "question": q["question"],
                        "answer": ans, "score": score, "judge_reason": reason,
                        "retrieved": retrieved,
                        "hit_any": any(s in retrieved for s in srcs) if srcs else None,
                        "hit_all": all(s in retrieved for s in srcs) if srcs else None,
                    }
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
                    f.flush()
                    print(f"[{model.split('/')[-1][:24]}/{mode}] "
                          f"{i + 1}/{len(qa)} {q['category']:9} score={score}",
                          file=sys.stderr)

    agg = defaultdict(list)
    hit_all = defaultdict(list)
    for line in RESULTS.open():
        r = json.loads(line)
        if r["score"] is None:
            continue
        agg[(r["model"], r["mode"], r["category"])].append(r["score"])
        if r["mode"] == "rag" and r["hit_all"] is not None:
            hit_all[(r["model"], r["mode"], r["category"])].append(r["hit_all"])
    print(f"\n{'model':28} {'mode':6} {'category':9} {'n':>3} {'avg':>5} {'hit_all':>7}")
    for key, scores in sorted(agg.items()):
        m, mo, cat = key
        h = hit_all.get(key)
        hs = f"{sum(h) / len(h):.2f}" if h else "-"
        print(f"{m.split('/')[-1][:28]:28} {mo:6} {cat:9} {len(scores):>3} "
              f"{sum(scores) / len(scores):>5.2f} {hs:>7}")


if __name__ == "__main__":
    main()
