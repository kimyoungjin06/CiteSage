#!/usr/bin/env python3
"""Grounded research timeline: eras derived from citation STRUCTURE, not LLM guess.

Unlike an LLM-narrated era list, here the eras come from the SPC main-path
(the backbone of knowledge flow): main-path papers are stage anchors, era
boundaries fall at large year-gaps between them, and every era narrative is
generated from that era's actual papers + the citation links by which it builds
on the previous era — so each claim is anchored to [Wxxx] and verifiable.

Input: data/viz/<flow>.json (from build_flow_graph.py, has main_path).
Output: data/viz/<name>_timeline.json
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
    """Era boundaries from gaps between consecutive main-path anchor years."""
    mp = sorted((n for n in nodes if n["id"] in main_ids), key=lambda n: n["year"])
    bounds = []            # (start_year, end_year)
    start = mp[0]["year"]
    for a, b in zip(mp, mp[1:]):
        if b["year"] - a["year"] > GAP:
            bounds.append((start, a["year"]))
            start = b["year"]
    bounds.append((start, mp[-1]["year"]))
    # last era extends to the newest node
    ymax = max(n["year"] for n in nodes)
    if bounds[-1][1] < ymax:
        bounds[-1] = (bounds[-1][0], ymax)
    # widen first era start to include earlier context nodes
    ymin = min(n["year"] for n in nodes)
    bounds[0] = (ymin, bounds[0][1])
    return bounds


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("flow_json")
    ap.add_argument("-o", "--out", default="timeline.json")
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
        return len(bounds) - 1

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

    # grounded narrative per era
    for e in eras:
        papers_txt = "\n".join(
            f"[{n['id']}] {n['title']} ({n['year']}, cited {n['cited']})" for n in e["members"][:8])
        prev = f"This era builds on {len(e['build_on'])} citations to earlier papers." if e["build_on"] else "This is the founding era."
        prompt = (
            f"You are writing one era of a Science-of-Science research timeline. "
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

    out = {"query": d.get("query"), "eras": [{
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
