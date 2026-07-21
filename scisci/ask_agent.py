#!/usr/bin/env python3
"""Agentic multi-hop retrieval loop (ReAct-style, text-action protocol).

The model interleaves reasoning with actions until it can answer:
  SEARCH: <query>        -> hybrid retrieve (chunks+reranker) top papers
  EXPAND: <Wid>          -> citation-graph neighbours of a paper (in-corpus)
  ANSWER: <final answer> -> stop; cited answer

Designed for multi-hop questions where a single retrieval can't surface both
required papers: the model can search one sub-topic, then follow a citation or
search the second sub-topic, then synthesize.

Public entry: agent_answer(question, model, stores) -> (answer_text, seen_ids)
"""

import json
import re
import urllib.request

import ask

MAX_STEPS = 5
SEARCH_K = 5

SYSTEM = """You are a Science-of-Science research assistant that answers by
searching a paper corpus. Work step by step. On each turn output EXACTLY ONE
action on its own line:

  SEARCH: <a focused query>       — retrieve papers on a sub-topic
  EXPAND: <Wxxxxx>                — list papers connected by citation to that paper
  ANSWER: <final answer>          — give the final answer, citing papers as [Wxxxxx]

Guidance:
- Many questions require combining TWO different findings. Search each
  sub-topic separately, or EXPAND a key paper to find related work.
- Do not ANSWER until you have evidence for every part of the question.
- If after searching the corpus lacks the answer, ANSWER that you cannot find it.
- Keep the final answer to 2-5 sentences.
"""

ACTION_RE = re.compile(r"\b(SEARCH|EXPAND|ANSWER)\s*:\s*(.+)", re.S)


def llm(messages, model, max_tokens=3500):
    if model.startswith("hf:"):
        from evaluate import hf_generate
        return hf_generate(messages, model[3:], 0.2, 512)
    body = json.dumps({
        "model": model, "messages": messages,
        "temperature": 0.2, "max_tokens": max_tokens,
    }).encode()
    req = urllib.request.Request(
        f"{ask.LLM_BASE}/chat/completions", data=body,
        headers={"Content-Type": "application/json"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=240) as resp:
                msg = json.load(resp)["choices"][0]["message"]
            # reasoning models (gpt-oss) may leave content empty if the action
            # is short; fall back to the tail of the reasoning trace
            return msg.get("content") or (msg.get("reasoning") or "")[-400:]
        except urllib.error.HTTPError:
            if attempt == 2:
                return ""
    return ""


def parse_action(text):
    # take the FIRST action line; non-reasoning models emit the committed
    # action first, sometimes followed by speculative extra lines
    m = ACTION_RE.search(text or "")
    if not m:
        return None, None
    # arg is only the first line of the match (avoid swallowing later actions)
    arg = m.group(2).splitlines()[0].strip()
    return m.group(1).upper(), arg


def do_search(query, stores):
    meta, ids, emb, bm25, graph = stores
    work_ids = ask.retrieve(query, meta, ids, emb, bm25, graph)[:SEARCH_K]
    lines = []
    for w in work_ids:
        r = meta[w]
        lines.append(f"[{w}] {r.get('title')} ({r.get('year')}) — "
                     f"{(r.get('abstract') or '')[:280]}")
    # also surface the single best body chunk for this query, if available
    try:
        for c in ask.retrieve_chunks(query, k=2):
            lines.append(f"[{c['work_id']}] (본문) {c['text'][:280]}")
            work_ids.append(c["work_id"])
    except Exception:
        pass
    return work_ids, "\n".join(lines) if lines else "(no results)"


def do_expand(wid, stores):
    meta, ids, emb, bm25, graph = stores
    wid = wid.strip().strip("[]")
    if wid not in graph:
        return [], f"(no citation neighbours for {wid})"
    neigh = [nb for nb in graph.neighbors(wid)
             if graph.nodes[nb].get("kind") == "paper" and nb in meta][:SEARCH_K]
    lines = [f"[{nb}] {meta[nb].get('title')} ({meta[nb].get('year')})"
             for nb in neigh]
    return neigh, "\n".join(lines) if lines else f"(no neighbours for {wid})"


def agent_answer(question, model, stores):
    messages = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": f"Question: {question}"}]
    seen = []
    for step in range(MAX_STEPS):
        reply = llm(messages, model)
        action, arg = parse_action(reply)
        messages.append({"role": "assistant", "content": reply or "(no output)"})
        if action == "ANSWER":
            return arg, seen
        if action is None:
            # empty/malformed turn: nudge with an explicit format reminder
            messages.append({"role": "user", "content":
                             "Reply with exactly one line starting with "
                             "SEARCH:, EXPAND:, or ANSWER:."})
            continue
        if action == "SEARCH":
            got, obs = do_search(arg, stores)
        else:  # EXPAND
            got, obs = do_expand(arg, stores)
        seen.extend(w for w in got if w not in seen)
        messages.append({"role": "user",
                         "content": f"Observation:\n{obs}\n\n"
                                    f"Continue (SEARCH/EXPAND/ANSWER)."})
    # ran out of steps: force an answer from what we've seen
    ctx = ask.format_context([w for w in seen if w in stores[0]][:8], stores[0])
    final = llm([
        {"role": "system", "content": "Answer the question using the evidence. "
         "Cite papers as [W...]. 2-5 sentences. Answer in the question's language."},
        {"role": "user", "content": f"Evidence:\n{ctx}\n\nQuestion: {question}"}],
        model)
    return final, seen


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("--model", default=ask.LLM_MODEL)
    args = ap.parse_args()
    stores = ask.load_all()
    answer, seen = agent_answer(args.query, args.model, stores)
    print(answer)
    print("\n--- papers consulted ---")
    for w in seen:
        if w in stores[0]:
            print(f"[{w}] {stores[0][w].get('title')}")


if __name__ == "__main__":
    main()
