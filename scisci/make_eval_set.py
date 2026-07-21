#!/usr/bin/env python3
"""Generate a grounded QA evaluation set from seed-author papers.

Samples ~40 papers (top-cited half + stratified-by-year half) from the
seed_authors slice, asks a strong LLM to write one self-contained factual
question per paper whose answer is stated in the abstract.

Output: data/eval/qa_set.jsonl  {question, gold_answer, source_id, title, year}
"""

import json
import random
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data" / "corpus" / "openalex_scisci.jsonl"
OUT = ROOT / "data" / "eval" / "qa_set.jsonl"

from scisci_config import LLM_BASE  # noqa: E402
from scisci_config import GEN_MODEL  # noqa: E402
N_TOP = 20
N_STRAT = 20

PROMPT = """You write evaluation questions for a Science-of-Science research assistant.

Given the paper below, write ONE self-contained factual question that:
- a researcher might genuinely ask about this research topic
- has an answer that is explicitly stated in the abstract
- MUST NOT contain any of these phrases (the reader cannot see the paper):
  "this paper", "this study", "the authors", "the abstract", "the discussion",
  "the described", "the study", "according to"
- names its subject explicitly (e.g. "In models of citation dynamics, ..."
  not "In the proposed model, ...")

Also write the gold answer (1-3 sentences, grounded strictly in the abstract).

Paper title: {title}
Year: {year}
Abstract: {abstract}

Respond with ONLY a JSON object: {{"question": "...", "gold_answer": "..."}}"""


def llm(prompt, model=GEN_MODEL, temperature=0.3, max_tokens=500):
    body = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }).encode()
    req = urllib.request.Request(
        f"{LLM_BASE}/chat/completions", data=body,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=300) as resp:
        return json.load(resp)["choices"][0]["message"]["content"]


BANNED = re.compile(
    r"this (paper|study)|the (authors?|abstract|discussion|study|described)|according to",
    re.I)


def parse_json(text):
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        return None
    try:
        obj = json.loads(text[start:end + 1])
        if obj.get("question") and obj.get("gold_answer") \
           and not BANNED.search(obj["question"]):
            return obj
    except json.JSONDecodeError:
        return None
    return None


def sample_papers():
    rows = []
    with CORPUS.open() as f:
        for line in f:
            r = json.loads(line)
            if r["source_set"] == "seed_authors" and r.get("abstract") \
               and len(r["abstract"]) > 400 and r.get("type") == "article":
                rows.append(r)
    rows.sort(key=lambda r: -(r.get("cited_by_count") or 0))
    top = rows[:N_TOP]
    rest = rows[N_TOP:]
    rng = random.Random(42)
    rest_by_year = sorted(rest, key=lambda r: r.get("year") or 0)
    step = max(1, len(rest_by_year) // N_STRAT)
    strat = [rng.choice(rest_by_year[i:i + step])
             for i in range(0, len(rest_by_year), step)][:N_STRAT]
    return top + strat


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    papers = sample_papers()
    print(f"selected {len(papers)} papers", file=sys.stderr)

    done_ids = set()
    if OUT.exists():
        with OUT.open() as f:
            done_ids = {json.loads(line)["source_id"] for line in f}

    with OUT.open("a") as f:
        for i, r in enumerate(papers):
            if r["id"] in done_ids:
                continue
            prompt = PROMPT.format(
                title=r["title"], year=r["year"], abstract=r["abstract"][:2500])
            obj = None
            for _ in range(3):
                try:
                    obj = parse_json(llm(prompt))
                except Exception as e:
                    print(f"  llm error: {e}", file=sys.stderr)
                if obj:
                    break
            if not obj:
                print(f"  SKIP {r['id']}", file=sys.stderr)
                continue
            row = {
                "question": obj["question"],
                "gold_answer": obj["gold_answer"],
                "source_id": r["id"],
                "title": r["title"],
                "year": r["year"],
            }
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            print(f"[{i + 1}/{len(papers)}] {r['id']}: {obj['question'][:80]}",
                  file=sys.stderr)

    n = sum(1 for _ in OUT.open())
    print(f"eval set: {n} questions -> {OUT}")


if __name__ == "__main__":
    main()
