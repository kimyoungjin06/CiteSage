#!/usr/bin/env python3
"""Per-paper structural dossiers for the active query-conditioned flow graph.

For every paper in the flow subgraph, compute the STRUCTURAL skeleton from real
citations — parents (what it cites in-corpus), children (what cites it), role —
The default output contains only observed citation structure and the corpus
abstract. LLM prose is explicit opt-in via ``--llm-narratives`` and must receive
a separate source-support review before public use.

Output: data/viz/dossiers.json  {wid: {parents, children, n_children, role, narrative}}
"""
import json
import argparse
import sys
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data" / "corpus" / "openalex_scisci.jsonl"
FLOW = json.load((ROOT / "data" / "viz" / "disruption_flow.json").open())
EDGE_INTENT = ROOT / "data" / "index" / "edge_intent.jsonl"
OUT = ROOT / "data" / "viz" / "dossiers.json"
from scisci_config import LLM_BASE  # noqa: E402
from scisci_config import GEN_MODEL as MODEL  # noqa: E402


class _PlainText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def plain_text(value):
    parser = _PlainText()
    parser.feed(value or "")
    return "".join(parser.parts)


def llm(prompt, max_tokens=1600):
    body = json.dumps({"model": MODEL, "messages": [{"role": "user", "content": prompt}],
                       "temperature": 0.3, "max_tokens": max_tokens}).encode()
    req = urllib.request.Request(f"{LLM_BASE}/chat/completions", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=200) as r:
        return json.load(r)["choices"][0]["message"]["content"]


def load_intents():
    ei = {}
    if EDGE_INTENT.exists():
        for line in EDGE_INTENT.open():
            if line.startswith('{"source"'):
                r = json.loads(line)
                ei[(r["source"], r["target"])] = r
    return ei


def reception(child_id, parent_id, ei):
    e = ei.get((child_id, parent_id)) or ei.get((parent_id, child_id))
    if not e:
        return ""
    if e.get("influential") or (set(e.get("intents") or []) & {"methodology", "result"}):
        return "계승"
    if set(e.get("intents") or []) == {"background"}:
        return "배경"
    return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm-narratives", action="store_true",
                    help="generate interpretive prose; requires later source-support review")
    args = ap.parse_args()
    corpus = {json.loads(l)["id"]: json.loads(l) for l in CORPUS.open()}
    ei = load_intents()
    main_path = set(FLOW["main_path"])
    focal = [n["id"] for n in FLOW["nodes"]]

    # global child counts (whole corpus, not just subgraph) for "foundational" role
    child_map = {}
    for w, r in corpus.items():
        for ref in r.get("referenced_works") or []:
            child_map.setdefault(ref, []).append(w)

    dossiers = {}
    for k, W in enumerate(focal):
        r = corpus[W]
        parents = [p for p in (r.get("referenced_works") or []) if p in corpus]
        parents.sort(key=lambda x: -(corpus[x].get("cited_by_count") or 0))
        children = child_map.get(W, [])
        children_c = sorted(children, key=lambda x: -(corpus[x].get("cited_by_count") or 0)
                            if x in corpus else 0)
        # role
        role = []
        if W in main_path:
            role.append("중심경로")
        if len(children) >= 40:
            role.append("토대(다수 후속)")
        if not parents:
            role.append("코퍼스 뿌리")

        def brief(x):
            return {"id": x, "t": plain_text(corpus[x]["title"]), "y": corpus[x].get("year"),
                    "c": corpus[x].get("cited_by_count") or 0} if x in corpus else None

        top_parents = [b for b in (brief(p) for p in parents[:5]) if b]
        top_children = []
        for c in children_c[:5]:
            b = brief(c)
            if b:
                b["rel"] = reception(c, W, ei)
                top_children.append(b)

        # Structural-only is the public default. It reports counts and exact
        # relationships; the corpus abstract is stored separately for reading.
        pj = "\n".join(f"[{p['id']}] {p['t']} ({p['y']})" for p in top_parents) or "(없음 — 코퍼스 내 인용한 논문 없음)"
        cj = "\n".join(f"[{c['id']}] {c['t']} ({c['y']})" for c in top_children) or "(없음)"
        narrative = (
            f"이 논문은 현재 코퍼스 안에서 선행 논문 {len(parents)}편을 직접 인용하고, "
            f"후속 논문 {len(children)}편에서 직접 인용된다. "
            f"화면에는 피인용수 기준 상위 부모·자식 각 5편까지 표시한다."
        )
        prompt = (
            f"You are writing a grounded dossier entry for ONE paper in a query-conditioned "
            f"citation lineage for query: {FLOW.get('query')}. Use ONLY the papers listed; cite them as [Wxxxx]; "
            f"do NOT invent papers or findings.\n\n"
            f"FOCAL PAPER [{W}]: {plain_text(r['title'])} ({r.get('year')})\n"
            f"Abstract: {(r.get('abstract') or '')[:1400]}\n\n"
            f"IT BUILDS ON (papers it cites, in corpus):\n{pj}\n\n"
            f"IT IS CITED BY (papers citing it, in corpus):\n{cj}\n\n"
            f"Write a 3-4 sentence narrative in KOREAN with three grounded beats: "
            f"(1) 무엇을 딛고 섰나 — cite parents [W]; (2) 무엇을 기여했나 — from the abstract; "
            f"(3) 어떻게 이어졌나 — cite children [W]; if a child clearly critiques/revises it, "
            f"say so, otherwise describe as 계승/확장. If parents or children are '(없음)', "
            f"say so plainly rather than inventing.\n"
            f'Respond ONLY JSON: {{"narrative":"..."}}')
        if args.llm_narratives:
            try:
                out = llm(prompt)
                s, e = out.find("{"), out.rfind("}")
                narrative = json.loads(out[s:e + 1]).get("narrative", "")
            except Exception as ex:
                print(f"  narr err {W}: {ex}", file=sys.stderr)

        dossiers[W] = {"parents": top_parents, "children": top_children,
                       "n_children": len(children), "n_parents": len(parents),
                       "role": role, "narrative": narrative,
                       "narrative_mode": "LLM_REVIEW_REQUIRED" if args.llm_narratives else "STRUCTURAL_ONLY",
                       "abstract": r.get("abstract") or "",
                       "source_set": r.get("source_set"),
                       "kriss": r.get("source_set") == "seed_authors"}
        if k % 8 == 0:
            print(f"[{k}/{len(focal)}] {W} parents={len(parents)} children={len(children)}",
                  file=sys.stderr)

    OUT.write_text(json.dumps(dossiers, ensure_ascii=False, indent=1))
    print(f"dossiers: {len(dossiers)} -> {OUT}")


if __name__ == "__main__":
    main()
