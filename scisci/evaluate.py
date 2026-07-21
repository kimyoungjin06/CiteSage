#!/usr/bin/env python3
"""Evaluate models on the QA set, with and without RAG.

Usage:
  uv run python scisci/evaluate.py --models qwen3:4b gpt-oss:20b --modes rag norag

For each (model, mode, question): generate an answer, then have a judge model
(gpt-oss:120b) score it 0/1/2 against the gold answer. Results are appended to
data/eval/results.jsonl (resumable: existing (model, mode, source_id) rows are
skipped). Prints a summary table at the end.
"""

import argparse
import json
import sys
import urllib.request
from pathlib import Path

import ask  # scisci/ask.py

ROOT = Path(__file__).resolve().parent.parent
QA = ROOT / "data" / "eval" / "qa_set.jsonl"
RESULTS = ROOT / "data" / "eval" / "results.jsonl"

from scisci_config import JUDGE_MODEL  # noqa: E402

JUDGE_PROMPT = """Score the candidate answer against the gold answer.

Question: {question}
Gold answer: {gold}
Candidate answer: {candidate}

Scoring:
2 = candidate states the key fact(s) of the gold answer correctly
1 = partially correct or vague, but not wrong
0 = wrong, contradicts the gold answer, or does not answer

Respond with ONLY a JSON object: {{"score": 0 or 1 or 2, "reason": "..."}}"""

NORAG_SYSTEM = (
    "You are a research assistant specialized in the Science of Science. "
    "Answer the question concisely from your own knowledge (2-4 sentences)."
)


_hf_cache = {}


def hf_generate(messages, model_name, temperature, max_tokens):
    """Local generation on the GPU for models the shared Ollama box can't load.

    model_name may be "BASE" or "BASE@LORA_ADAPTER_PATH".
    """
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    if model_name not in _hf_cache:
        base, _, adapter = model_name.partition("@")
        tok = AutoTokenizer.from_pretrained(base)
        mdl = AutoModelForCausalLM.from_pretrained(
            base, dtype=torch.bfloat16, device_map="cuda")
        if adapter:
            from peft import PeftModel
            mdl = PeftModel.from_pretrained(mdl, adapter)
            mdl = mdl.merge_and_unload()
        _hf_cache[model_name] = (tok, mdl)
    tok, mdl = _hf_cache[model_name]
    text = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tok([text], return_tensors="pt").to(mdl.device)
    with __import__("torch").no_grad():
        out = mdl.generate(
            **inputs, max_new_tokens=max_tokens,
            do_sample=temperature > 0, temperature=max(temperature, 0.01),
            pad_token_id=tok.eos_token_id)
    return tok.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True)


def llm(messages, model, temperature=0.2, max_tokens=800):
    if model.startswith("hf:"):
        return hf_generate(messages, model[3:], temperature, max_tokens)
    body = json.dumps({
        "model": model, "messages": messages,
        "temperature": temperature, "max_tokens": max_tokens,
    }).encode()
    req = urllib.request.Request(
        f"{ask.LLM_BASE}/chat/completions", data=body,
        headers=ask._llm_headers(),
    )
    with urllib.request.urlopen(req, timeout=300) as resp:
        return json.load(resp)["choices"][0]["message"]["content"]


def parse_json(text):
    start, end = text.find("{"), text.rfind("}")
    try:
        return json.loads(text[start:end + 1])
    except (json.JSONDecodeError, ValueError):
        return None


def answer_rag(question, model, stores):
    meta, ids, emb, bm25, graph = stores
    work_ids = ask.retrieve(question, meta, ids, emb, bm25, graph)
    context = ask.format_context(work_ids, meta, query=question)
    system = (
        "You are a research assistant specialized in the Science of Science. "
        "Answer using ONLY the provided papers, concisely (2-4 sentences). "
        "Cite papers inline as [W...]."
    )
    user = f"Papers:\n\n{context}\n\nQuestion: {question}"
    out = llm([{"role": "system", "content": system},
               {"role": "user", "content": user}], model)
    return out, work_ids


def judge(question, gold, candidate):
    for _ in range(3):
        # gpt-oss is a reasoning model: its hidden reasoning consumes max_tokens
        # before content, so the budget must be generous.
        out = llm([{"role": "user", "content": JUDGE_PROMPT.format(
            question=question, gold=gold, candidate=candidate)}],
            JUDGE_MODEL, temperature=0.0, max_tokens=1500)
        obj = parse_json(out)
        if obj and obj.get("score") in (0, 1, 2):
            return obj["score"], obj.get("reason", "")
    return None, "judge_failed"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=["qwen3:4b", "gpt-oss:20b"])
    ap.add_argument("--modes", nargs="+", default=["rag", "norag"])
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    qa = [json.loads(line) for line in QA.open()]
    if args.limit:
        qa = qa[:args.limit]

    done = set()
    if RESULTS.exists():
        kept = []
        for line in RESULTS.open():
            r = json.loads(line)
            if r["score"] is None:
                continue  # judge failed earlier; rerun this item
            done.add((r["model"], r["mode"], r["source_id"]))
            kept.append(line)
        RESULTS.write_text("".join(kept))

    stores = None
    if "rag" in args.modes:
        stores = ask.load_all()

    with RESULTS.open("a") as f:
        for model in args.models:
            for mode in args.modes:
                for i, q in enumerate(qa):
                    key = (model, mode, q["source_id"])
                    if key in done:
                        continue
                    retrieved = []
                    try:
                        if mode == "rag":
                            answer, retrieved = answer_rag(q["question"], model, stores)
                        else:
                            answer = llm([
                                {"role": "system", "content": NORAG_SYSTEM},
                                {"role": "user", "content": q["question"]},
                            ], model)
                    except Exception as e:
                        print(f"  gen error {model}/{mode}: {e}", file=sys.stderr)
                        continue
                    score, reason = judge(q["question"], q["gold_answer"], answer)
                    row = {
                        "model": model, "mode": mode,
                        "source_id": q["source_id"],
                        "question": q["question"],
                        "answer": answer, "score": score, "judge_reason": reason,
                        "retrieved": retrieved,
                        "hit": q["source_id"] in retrieved,
                    }
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
                    f.flush()
                    print(f"[{model}/{mode}] {i + 1}/{len(qa)} score={score} "
                          f"hit={row['hit']}", file=sys.stderr)

    # summary
    from collections import defaultdict
    agg = defaultdict(list)
    hits = defaultdict(list)
    for line in RESULTS.open():
        r = json.loads(line)
        if r["score"] is not None:
            agg[(r["model"], r["mode"])].append(r["score"])
            if r["mode"] == "rag":
                hits[(r["model"], r["mode"])].append(r["hit"])
    print(f"\n{'model':24} {'mode':7} {'n':>4} {'avg':>5} {'acc2':>6} {'hit@8':>6}")
    for (model, mode), scores in sorted(agg.items()):
        n = len(scores)
        avg = sum(scores) / n
        acc2 = sum(1 for s in scores if s == 2) / n
        h = hits.get((model, mode))
        hit = f"{sum(h) / len(h):.2f}" if h else "-"
        print(f"{model:24} {mode:7} {n:>4} {avg:>5.2f} {acc2:>6.2f} {hit:>6}")


if __name__ == "__main__":
    main()
