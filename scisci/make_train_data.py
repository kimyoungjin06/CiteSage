#!/usr/bin/env python3
"""Generate RAFT-style SFT data from the corpus.

Per selected paper, gpt-oss:120b writes 3 QA pairs grounded in the abstract.
Each pair becomes one of two training formats:
- RAFT (70%): user turn contains oracle abstract + 2 distractor abstracts
  (shuffled) + question; assistant answers with inline [Wxxx] citation.
- closed-book (30%): question only; assistant answers from "knowledge",
  mentioning the source paper (title, year) as provenance.

Eval-set source papers are excluded to avoid leakage.
Output: data/train/sft.jsonl ({"messages": [...]} rows), resumable per paper.
"""

import json
import random
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data" / "corpus" / "openalex_scisci.jsonl"
QA_SET = ROOT / "data" / "eval" / "qa_set.jsonl"
RAW = ROOT / "data" / "train" / "raw_qa.jsonl"       # paper_id -> generated QAs
OUT = ROOT / "data" / "train" / "sft.jsonl"

from scisci_config import LLM_BASE  # noqa: E402
from scisci_config import GEN_MODEL  # noqa: E402
N_PAPERS = 600
SEED = 42

SYSTEM = ("You are a research assistant specialized in the Science of Science. "
          "You answer questions about the research literature accurately and concisely.")

GEN_PROMPT = """Write 3 diverse question-answer pairs grounded in this abstract.

Rules for questions:
- self-contained (never say "this paper/study/the authors/the abstract")
- name the subject explicitly (e.g. "In models of citation dynamics, ...")
- vary the type: one factual, one about mechanism/method, one about implications
Rules for answers: 2-3 sentences, strictly grounded in the abstract.

Title: {title}
Year: {year}
Abstract: {abstract}

Respond with ONLY a JSON array: [{{"question": "...", "answer": "..."}}, ...]"""

BANNED = re.compile(
    r"this (paper|study)|the (authors?|abstract|described)|according to", re.I)


def llm(prompt, max_tokens=1800):
    body = json.dumps({
        "model": GEN_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.5, "max_tokens": max_tokens,
    }).encode()
    req = urllib.request.Request(
        f"{LLM_BASE}/chat/completions", data=body,
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as resp:
        return json.load(resp)["choices"][0]["message"]["content"]


def parse_pairs(text):
    start, end = text.find("["), text.rfind("]")
    if start == -1 or end == -1:
        return []
    try:
        arr = json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return []
    out = []
    for p in arr:
        q, a = p.get("question", ""), p.get("answer", "")
        if q and a and not BANNED.search(q):
            out.append({"question": q, "answer": a})
    return out


def select_papers(corpus, eval_ids):
    cands = [r for r in corpus.values()
             if r.get("abstract") and len(r["abstract"]) > 400
             and r["id"] not in eval_ids]
    seed = [r for r in cands if r["source_set"] == "seed_authors"]
    topical = [r for r in cands if r["source_set"] != "seed_authors"]
    topical.sort(key=lambda r: -(r.get("cited_by_count") or 0))
    picked = seed + topical[:N_PAPERS - len(seed)]
    return picked[:N_PAPERS]


def doc_block(r, max_chars=1400):
    return (f"[{r['id']}] {r.get('title')}\n"
            f"  ({r.get('year')}, {r.get('venue')})\n"
            f"  {(r.get('abstract') or '')[:max_chars]}")


def main():
    RAW.parent.mkdir(parents=True, exist_ok=True)
    corpus = {}
    for line in CORPUS.open():
        r = json.loads(line)
        corpus[r["id"]] = r
    eval_ids = {json.loads(l)["source_id"] for l in QA_SET.open()}

    papers = select_papers(corpus, eval_ids)
    print(f"selected {len(papers)} papers "
          f"({sum(1 for p in papers if p['source_set'] == 'seed_authors')} seed)",
          file=sys.stderr)

    done = set()
    if RAW.exists():
        done = {json.loads(l)["paper_id"] for l in RAW.open()}

    # phase 1: QA generation (resumable per paper)
    with RAW.open("a") as f:
        for i, r in enumerate(papers):
            if r["id"] in done:
                continue
            pairs = []
            for _ in range(2):
                try:
                    pairs = parse_pairs(llm(GEN_PROMPT.format(
                        title=r["title"], year=r["year"],
                        abstract=r["abstract"][:2500])))
                except Exception as e:
                    print(f"  llm error: {e}", file=sys.stderr)
                if pairs:
                    break
            f.write(json.dumps({"paper_id": r["id"], "pairs": pairs}) + "\n")
            f.flush()
            if i % 20 == 0:
                print(f"[gen {i}/{len(papers)}]", file=sys.stderr)

    # phase 2: assemble SFT rows
    # Hard-negative distractors: BM25 near-misses for the question (RAFT-style),
    # so the model learns to reject documents that LOOK relevant but aren't.
    import bm25s
    bm25 = bm25s.BM25.load(str(ROOT / "data" / "index" / "bm25"))
    idx_ids = json.loads((ROOT / "data" / "index" / "ids.json").read_text())

    def hard_distractors(question, oracle_id, k=2):
        res, _ = bm25.retrieve(bm25s.tokenize([question], stopwords="en"), k=15)
        cands = [idx_ids[i] for i in res[0]
                 if idx_ids[i] != oracle_id and corpus.get(idx_ids[i], {}).get("abstract")]
        return [corpus[c] for c in cands[3:3 + k]]  # rank 4+: near-misses, not near-duplicates

    rng = random.Random(SEED)
    all_ids = [r["id"] for r in corpus.values() if r.get("abstract")]
    rows = []
    DECLINE_RAG = ("The provided papers do not contain the information needed "
                   "to answer this question. I cannot find it in the corpus.")
    DECLINE_CB = ("I am not aware of such a study in the Science of Science "
                  "literature. I'd rather say so than guess — please double-check "
                  "the reference.")
    for line in RAW.open():
        rec = json.loads(line)
        r = corpus.get(rec["paper_id"])
        if not r:
            continue
        for p in rec["pairs"]:
            roll = rng.random()
            if roll < 0.62:  # RAFT with oracle
                distractors = hard_distractors(p["question"], r["id"])
                if len(distractors) < 2:
                    distractors = [corpus[i] for i in rng.sample(all_ids, 3)
                                   if i != r["id"]][:2]
                docs = distractors + [r]
                rng.shuffle(docs)
                ctx = "\n\n".join(doc_block(d) for d in docs)
                user = (f"Papers:\n\n{ctx}\n\nQuestion: {p['question']}\n"
                        f"Answer using ONLY the provided papers and cite them "
                        f"inline as [W...]. If the papers do not contain the "
                        f"answer, say you cannot find it.")
                answer = f"{p['answer']} [{r['id']}]"
            elif roll < 0.74:  # RAFT without oracle -> honest decline
                distractors = hard_distractors(p["question"], r["id"], k=3)
                if len(distractors) < 3:
                    distractors = [corpus[i] for i in rng.sample(all_ids, 4)
                                   if i != r["id"]][:3]
                ctx = "\n\n".join(doc_block(d) for d in distractors)
                user = (f"Papers:\n\n{ctx}\n\nQuestion: {p['question']}\n"
                        f"Answer using ONLY the provided papers and cite them "
                        f"inline as [W...]. If the papers do not contain the "
                        f"answer, say you cannot find it.")
                answer = DECLINE_RAG
            elif roll < 0.9:  # closed-book
                user = p["question"]
                answer = (f"{p['answer']} (See: {r.get('title')}, "
                          f"{r.get('year')}.)")
            else:  # closed-book refusal: corrupt the question into a fake specific
                user = (f"{p['question'].rstrip('?')} , as reported in the "
                        f"{rng.choice(['2003', '2009', '2017'])} landmark study in "
                        f"{rng.choice(['Cell', 'The Lancet', 'Econometrica'])}?")
                answer = DECLINE_CB
            rows.append({"messages": [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": user},
                {"role": "assistant", "content": answer},
            ]})

    rng.shuffle(rows)
    with OUT.open("w") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"sft rows: {len(rows)} -> {OUT}")


if __name__ == "__main__":
    main()
