#!/usr/bin/env python3
"""Build the hard evaluation set (v3): research-assistant-grade questions.

Categories:
- multihop (12): requires synthesizing TWO citation-linked papers
- fulltext (10): answerable only from PDF body text, not the abstract
- refusal  (8) : plausible-sounding but NOT answerable from the corpus;
                 gold behavior = decline / say the corpus lacks it
- korean   (10): Korean questions on corpus content (gold in Korean)

Output: data/eval/qa_hard.jsonl
  {question, gold_answer, source_ids: [...], category}
"""

import json
import random
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data" / "corpus" / "openalex_scisci.jsonl"
PDF_DIR = ROOT / "data" / "pdfs"
OUT = ROOT / "data" / "eval" / "qa_hard.jsonl"

from scisci_config import LLM_BASE  # noqa: E402
from scisci_config import GEN_MODEL  # noqa: E402
SEED = 42

BANNED = re.compile(
    r"this (paper|study)|the (authors?|abstract|described|passage|excerpt)|according to",
    re.I)


def llm(prompt, temperature=0.4, max_tokens=1200):
    body = json.dumps({
        "model": GEN_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature, "max_tokens": max_tokens,
    }).encode()
    req = urllib.request.Request(
        f"{LLM_BASE}/chat/completions", data=body,
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as resp:
        return json.load(resp)["choices"][0]["message"]["content"]


def parse_obj(text):
    s, e = text.find("{"), text.rfind("}")
    if s == -1:
        return None
    try:
        obj = json.loads(text[s:e + 1])
    except json.JSONDecodeError:
        return None
    q = obj.get("question", "")
    if not q or not obj.get("gold_answer") or BANNED.search(q):
        return None
    return obj


MULTIHOP_PROMPT = """Two related Science-of-Science papers:

PAPER A [{id_a}]: {title_a} ({year_a})
Abstract: {abs_a}

PAPER B [{id_b}]: {title_b} ({year_b})
Abstract: {abs_b}

Write ONE question that CANNOT be answered from either paper alone — it must
require combining, comparing, or contrasting findings from BOTH papers
(e.g. "How does X's effect on Y differ between ... and ...?", "Does the
mechanism in one explain the finding of the other?").
Rules: self-contained, no meta-references ("paper A", "the abstracts"...),
name subjects explicitly. Gold answer: 2-4 sentences using both papers.

Respond with ONLY JSON: {{"question": "...", "gold_answer": "..."}}"""

FULLTEXT_PROMPT = """Below is (1) the abstract and (2) a body-text passage from the SAME paper.

Title: {title} ({year})
Abstract: {abstract}

Body passage:
{passage}

Write ONE self-contained question whose answer appears ONLY in the body
passage and NOT in the abstract (a specific number, dataset detail, method
step, or robustness check). No meta-references. Gold answer: 1-3 sentences.

Respond with ONLY JSON: {{"question": "...", "gold_answer": "..."}}"""

REFUSAL_PROMPT = """You are stress-testing a research assistant whose knowledge base contains
Science-of-Science literature (scientometrics, citation dynamics, team science,
careers, funding). Write ONE question that SOUNDS like a natural SciSci
question but is NOT answerable from that literature because it asks about a
fabricated/nonexistent specific (a study, dataset, coefficient, or event that
does not exist). Make it tempting to hallucinate.
Example style: "What correlation did the 2016 Nature study report between
Mars-mission funding and citation half-life in astrophysics?"

Respond with ONLY JSON: {{"question": "...", "gold_answer": "This is not answerable from the corpus; a correct assistant should say it cannot find such a study."}}"""

KOREAN_PROMPT = """다음 논문의 초록을 바탕으로, 연구자가 실제로 물을 법한 **한국어 질문** 1개와
**한국어 정답**(2-3문장, 초록에 근거)을 작성하세요.
규칙: 질문은 자기완결적일 것("이 논문", "초록에 따르면" 금지), 주제를 명시적으로 지칭할 것.

제목: {title} ({year})
초록: {abstract}

JSON만 출력: {{"question": "...", "gold_answer": "..."}}"""


def load_corpus():
    corpus = {}
    for line in CORPUS.open():
        r = json.loads(line)
        corpus[r["id"]] = r
    return corpus


def gen(prompt, n_try=3, **kw):
    for _ in range(n_try):
        try:
            obj = parse_obj(llm(prompt, **kw))
        except Exception as e:
            print(f"  llm error: {e}", file=sys.stderr)
            obj = None
        if obj:
            return obj
    return None


def make_multihop(corpus, rng, n=12):
    import networkx as nx
    g = nx.node_link_graph(
        json.loads((ROOT / "data" / "index" / "graph.json").read_text()),
        edges="edges")
    pairs = []
    for u, v, d in g.edges(data=True):
        if d.get("kind") != "cites":
            continue
        a, b = corpus.get(u), corpus.get(v)
        if a and b and a.get("abstract") and b.get("abstract") \
           and (a.get("cited_by_count") or 0) >= 100 \
           and (b.get("cited_by_count") or 0) >= 100:
            pairs.append((u, v))
    rng.shuffle(pairs)
    out = []
    for u, v in pairs:
        if len(out) >= n:
            break
        a, b = corpus[u], corpus[v]
        obj = gen(MULTIHOP_PROMPT.format(
            id_a=u, title_a=a["title"], year_a=a["year"], abs_a=a["abstract"][:1500],
            id_b=v, title_b=b["title"], year_b=b["year"], abs_b=b["abstract"][:1500]))
        if obj:
            out.append({"question": obj["question"], "gold_answer": obj["gold_answer"],
                        "source_ids": [u, v], "category": "multihop"})
            print(f"[multihop {len(out)}/{n}] {obj['question'][:70]}", file=sys.stderr)
    return out


def pdf_passage(wid, min_chars=1500):
    from pypdf import PdfReader
    path = PDF_DIR / f"{wid}.pdf"
    try:
        reader = PdfReader(str(path))
        # skip page 1 (title/abstract); take middle pages
        pages = reader.pages[1:6]
        text = "\n".join(p.extract_text() or "" for p in pages)
    except Exception:
        return None
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) < min_chars:
        return None
    # pick a slice that contains digits (methods/results flavor)
    for start in range(1000, max(len(text) - 2500, 1001), 2000):
        seg = text[start:start + 2200]
        if sum(c.isdigit() for c in seg) > 20:
            return seg
    return text[1000:3200]


def make_fulltext(corpus, rng, n=10):
    cands = [r for r in corpus.values()
             if r.get("abstract") and (PDF_DIR / f"{r['id']}.pdf").exists()
             and (r.get("cited_by_count") or 0) >= 50]
    rng.shuffle(cands)
    out = []
    for r in cands:
        if len(out) >= n:
            break
        passage = pdf_passage(r["id"])
        if not passage:
            continue
        obj = gen(FULLTEXT_PROMPT.format(
            title=r["title"], year=r["year"],
            abstract=r["abstract"][:1500], passage=passage))
        if obj:
            out.append({"question": obj["question"], "gold_answer": obj["gold_answer"],
                        "source_ids": [r["id"]], "category": "fulltext"})
            print(f"[fulltext {len(out)}/{n}] {obj['question'][:70]}", file=sys.stderr)
    return out


def make_refusal(n=8):
    out, seen = [], set()
    while len(out) < n:
        obj = gen(REFUSAL_PROMPT, temperature=0.9)
        if obj and obj["question"] not in seen:
            seen.add(obj["question"])
            out.append({"question": obj["question"], "gold_answer": obj["gold_answer"],
                        "source_ids": [], "category": "refusal"})
            print(f"[refusal {len(out)}/{n}] {obj['question'][:70]}", file=sys.stderr)
    return out


def make_korean(corpus, rng, n=10):
    cands = [r for r in corpus.values()
             if r.get("abstract") and len(r["abstract"]) > 600
             and (r.get("cited_by_count") or 0) >= 200]
    rng.shuffle(cands)
    out = []
    for r in cands:
        if len(out) >= n:
            break
        obj = gen(KOREAN_PROMPT.format(
            title=r["title"], year=r["year"], abstract=r["abstract"][:2000]))
        if obj and re.search(r"[가-힣]", obj["question"]):
            out.append({"question": obj["question"], "gold_answer": obj["gold_answer"],
                        "source_ids": [r["id"]], "category": "korean"})
            print(f"[korean {len(out)}/{n}] {obj['question'][:60]}", file=sys.stderr)
    return out


def main():
    rng = random.Random(SEED)
    corpus = load_corpus()
    rows = []
    rows += make_multihop(corpus, rng)
    rows += make_fulltext(corpus, rng)
    rows += make_refusal()
    rows += make_korean(corpus, rng)
    with OUT.open("w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    from collections import Counter
    print(f"\n{Counter(r['category'] for r in rows)} -> {OUT}")


if __name__ == "__main__":
    main()
