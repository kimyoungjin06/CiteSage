#!/usr/bin/env python3
"""Demand check: what does a real Science-of-Science researcher actually ask a
personal literature assistant? Generate natural questions from several personas
WITHOUT priming toward any question type, then classify the organic mix.

Gate: if global/evolution/dispute questions are a small share, GraphRAG serves
few queries and the full build isn't justified.

Output: data/eval/demand_questions.jsonl {persona, question, category}
"""

import json
import sys
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "eval" / "demand_questions.jsonl"
from scisci_config import LLM_BASE  # noqa: E402
from scisci_config import GEN_MODEL as MODEL  # noqa: E402

PERSONAS = [
    "a first-year PhD student new to the science-of-science field",
    "a mid-career professor who studies citation dynamics and team science",
    "a postdoc writing a literature review on research funding and careers",
    "a data scientist at a research-policy agency exploring the field",
]

# Neutral generation: do NOT mention any taxonomy of question types.
GEN_PROMPT = """You are {persona}. You have a personal AI assistant loaded with
your field's literature (scientometrics, science of science). Write 8 natural
questions you would genuinely ask it during real research work — a realistic
mix of whatever you'd actually need, from quick lookups to bigger questions.
Just the questions, one per line, no numbering, no preamble."""

# Classification is a SEPARATE step with an explicit, neutral taxonomy.
CLASSIFY_PROMPT = """Classify this question a researcher asked a literature assistant.

Question: {q}

Categories:
- factual: a specific fact/finding answerable from one or a few papers
- detail: method, number, or definition from within a paper
- global: corpus-level sensemaking ("what are the main themes/approaches/schools?")
- evolution: how an idea/method/debate developed over time
- dispute: which works disagree/critique/contradict others
- other

Respond with ONLY JSON: {{"category": "..."}}"""


def llm(prompt, max_tokens=1500, temp=0.7):
    body = json.dumps({"model": MODEL, "messages": [{"role": "user", "content": prompt}],
                       "temperature": temp, "max_tokens": max_tokens}).encode()
    req = urllib.request.Request(f"{LLM_BASE}/chat/completions", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=200) as r:
        return json.load(r)["choices"][0]["message"]["content"]


def classify(q):
    out = llm(CLASSIFY_PROMPT.format(q=q), max_tokens=800, temp=0.0)
    s, e = out.find("{"), out.rfind("}")
    try:
        return json.loads(out[s:e + 1]).get("category", "other")
    except Exception:
        return "other"


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for persona in PERSONAS:
        text = llm(GEN_PROMPT.format(persona=persona))
        qs = [ln.strip(" -*\t") for ln in text.splitlines()
              if ln.strip() and "?" in ln]
        for q in qs:
            rows.append({"persona": persona, "question": q})
        print(f"[{persona[:30]}] {len(qs)} questions", file=sys.stderr)

    for r in rows:
        r["category"] = classify(r["question"])

    with OUT.open("w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    dist = Counter(r["category"] for r in rows)
    n = len(rows)
    graphy = sum(dist[c] for c in ("global", "evolution", "dispute"))
    print(f"\ntotal={n}")
    for c, k in dist.most_common():
        print(f"  {c:10} {k:3} ({k / n:.0%})")
    print(f"\nGraphRAG-favoring (global+evolution+dispute): {graphy}/{n} ({graphy / n:.0%})")


if __name__ == "__main__":
    main()
