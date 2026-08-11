#!/usr/bin/env python3
"""Research timeline whose era boundaries come from citation structure.

Unlike an LLM-narrated era list, here the eras come from the SPC main-path
(the backbone of knowledge flow): main-path papers are stage anchors, era
boundaries fall at large year-gaps between them, and every era narrative is
generated from that era's actual papers + the citation links by which it builds
on the previous era — so each claim is anchored to [Wxxx] and verifiable.

Input: data/viz/<flow>.json (from build_flow_graph.py, has main_path).
By default the narrative is structural-only: paper counts, SPC anchors, and
cross-era citation counts. ``--llm-narratives`` is an explicit opt-in because
generated scientific interpretation needs a separate source-support review.
"""
import argparse
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from scisci_config import LLM_BASE  # noqa: E402
from scisci_config import GEN_MODEL as MODEL  # noqa: E402
GAP = 3   # year gap between main-path anchors that starts a new era


def llm(prompt, max_tokens=1600):
    body = json.dumps({"model": MODEL, "messages": [{"role": "user", "content": prompt}],
                       "temperature": 0.3, "max_tokens": max_tokens}).encode()
    req = urllib.request.Request(f"{LLM_BASE}/chat/completions", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=200) as r:
        return json.load(r)["choices"][0]["message"]["content"]


def segment_eras(nodes, main_ids):
    """Build contiguous era bounds from gaps between main-path anchor groups.

    The old implementation emitted only anchor-year ranges. Years falling in
    the gaps matched no era and ``era_of`` silently sent all of them to the last
    era, inflating the final Sankey node. Midpoint cuts cover every year once.
    """
    mp = sorted((n for n in nodes if n["id"] in main_ids), key=lambda n: n["year"])
    if not mp:
        years = [n["year"] for n in nodes]
        return [(min(years), max(years))]
    groups = [[mp[0]]]
    for a, b in zip(mp, mp[1:]):
        if b["year"] - a["year"] > GAP:
            groups.append([])
        groups[-1].append(b)
    ymin = min(n["year"] for n in nodes)
    ymax = max(n["year"] for n in nodes)
    cuts = [(left[-1]["year"] + right[0]["year"]) // 2
            for left, right in zip(groups, groups[1:])]
    bounds, start = [], ymin
    for cut in cuts:
        bounds.append((start, cut))
        start = cut + 1
    bounds.append((start, ymax))
    assert bounds[0][0] == ymin and bounds[-1][1] == ymax
    assert all(a[1] + 1 == b[0] for a, b in zip(bounds, bounds[1:]))
    return bounds


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("flow_json")
    ap.add_argument("-o", "--out", default="timeline.json")
    ap.add_argument("--llm-narratives", action="store_true",
                    help="generate interpretive era prose; requires later source-support review")
    args = ap.parse_args()

    d = json.load((ROOT / "data" / "viz" / args.flow_json).open())
    nodes = {n["id"]: n for n in d["nodes"]}
    main_ids = set(d["main_path"])
    edges = d["edges"]

    bounds = segment_eras(d["nodes"], main_ids)
    print(f"eras: {bounds}", file=sys.stderr)

    # assign nodes to eras by year
    def era_of(y):
        for i, (lo, hi) in enumerate(bounds):
            if lo <= y <= hi:
                return i
        raise ValueError(f"year {y} falls outside contiguous bounds {bounds}")

    eras = []
    for i, (lo, hi) in enumerate(bounds):
        members = [n for n in d["nodes"] if era_of(n["year"]) == i]
        members.sort(key=lambda n: -n["cited"])
        anchors = [n for n in members if n["id"] in main_ids]
        # cross-era "builds on": edges from this era's papers back to earlier era
        build_on = []
        for e in edges:
            src, tgt = e["source"], e["target"]   # flow older->newer
            if tgt in nodes and src in nodes and era_of(nodes[tgt]["year"]) == i \
               and era_of(nodes[src]["year"]) < i:
                build_on.append((src, tgt))
        eras.append({"idx": i, "start": lo, "end": hi, "members": members,
                     "anchors": anchors, "build_on": build_on})

    # Structural narrative is the safe default. It reports only graph facts and
    # cites the exact anchor papers; no scientific-development claim is inferred.
    for e in eras:
        anchor_ids = [n["id"] for n in e["anchors"]]
        cited_anchors = " ".join(f"[{wid}]" for wid in anchor_ids)
        top = (e["anchors"] or e["members"][:1])
        top_title = top[0]["title"] if top else f"{e['start']}–{e['end']}"
        short_title = top_title if len(top_title) <= 54 else top_title[:53] + "…"
        e["title"] = f"SPC 중심경로 · {short_title}" if anchor_ids else f"질의 관련 문헌 · {short_title}"
        e["narrative"] = (
            f"질의 조건부 서브그래프에서 이 구간에는 {len(e['members'])}편이 포함된다. "
            + (f"SPC 중심경로는 이 구간에서 {cited_anchors}을 지난다. " if anchor_ids else
               "이 구간에는 SPC 중심경로 논문이 없다. ")
            + f"이 구간의 논문이 더 이른 구간 논문을 직접 인용한 연결은 {len(e['build_on'])}건이다."
        )
        if not args.llm_narratives:
            print(f"[era {e['idx']}] {e['title']}", file=sys.stderr)
            continue
        papers_txt = "\n".join(
            f"[{n['id']}] {n['title']} ({n['year']}, cited {n['cited']})" for n in e["members"][:8])
        prev = f"This era builds on {len(e['build_on'])} citations to earlier papers." if e["build_on"] else "This is the founding era."
        prompt = (
            f"You are writing one era of a query-conditioned research timeline. "
            f"Query: {d.get('query')}\n"
            f"Period {e['start']}–{e['end']}. Papers in this era (most-cited first):\n{papers_txt}\n\n"
            f"{prev}\n\n"
            f"Write: (1) a 4-6 word era TITLE naming this stage of the field; "
            f"(2) a 2-3 sentence narrative of what this era contributed and how it "
            f"advanced from the prior era. Ground every claim in the papers and cite "
            f"them inline as [Wxxxx]. Do not invent papers.\n"
            f'Respond ONLY JSON: {{"title":"...","narrative":"..."}}')
        try:
            out = llm(prompt)
            s, en = out.find("{"), out.rfind("}")
            obj = json.loads(out[s:en + 1])
            e["title"] = obj.get("title", f"{e['start']}–{e['end']}")
            e["narrative"] = obj.get("narrative", "")
        except Exception as ex:
            print(f"  narrative err era{e['idx']}: {ex}", file=sys.stderr)
            e["title"], e["narrative"] = f"{e['start']}–{e['end']}", ""
        print(f"[era {e['idx']}] {e.get('title')}", file=sys.stderr)

    out = {"query": d.get("query"),
           "narrative_mode": "LLM_REVIEW_REQUIRED" if args.llm_narratives else "STRUCTURAL_ONLY",
           "era_bounds": [list(bound) for bound in bounds], "eras": [{
        "start": e["start"], "end": e["end"], "title": e["title"],
        "narrative": e["narrative"],
        "anchors": [n["id"] for n in e["anchors"]],
        "n_build_on": len(e["build_on"]),
        "papers": [{"id": n["id"], "t": n["title"], "y": n["year"], "c": n["cited"],
                    "a": n["authors"], "main": n["id"] in main_ids} for n in e["members"]],
    } for e in eras]}
    outp = ROOT / "data" / "viz" / args.out
    outp.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(f"timeline: {len(eras)} eras -> {outp}")


if __name__ == "__main__":
    main()
