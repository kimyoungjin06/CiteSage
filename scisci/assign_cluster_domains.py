#!/usr/bin/env python3
"""Assign each micro-cluster one domain from a fixed 4-value enum (additive).

Why a fixed enum of THREE domains + 기타: the theme map is a bubble chart, so its
categorical palette is held to the all-pairs CVD gate, where only three slots
clear the floors (see dataviz palette rules). 기타 renders in neutral gray, which
costs no hue slot.

Reads  data/viz/clusters.json  (labels/desc already generated)
Writes the same file back with a "domain" key per cluster — labels untouched.

    uv run python scisci/assign_cluster_domains.py [--force]
"""
import argparse
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scisci_config import GEN_MODEL as MODEL, LLM_BASE, LLM_API_KEY  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CL_PATH = ROOT / "data" / "viz" / "clusters.json"

DOMAINS = ["지표·평가", "협업·경력", "오픈사이언스·출판", "기타"]


# gpt-oss-class reasoning models spend the budget on internal reasoning and return
# an EMPTY content if it runs out (see docs/LESSONS.md) — hence the generous cap.
def llm(prompt, max_tokens=1500):
    body = json.dumps({
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
        "max_tokens": max_tokens,
    }).encode()
    req = urllib.request.Request(
        f"{LLM_BASE}/chat/completions", data=body,
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {LLM_API_KEY}"},
    )
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.load(r)["choices"][0]["message"]["content"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true",
                    help="re-assign clusters that already carry a domain")
    args = ap.parse_args()

    CL = json.loads(CL_PATH.read_text())
    todo = [c for c in CL["clusters"] if args.force or not c.get("domain")]
    print(f"clusters: {len(CL['clusters'])}, to assign: {len(todo)}", file=sys.stderr)

    for cl in todo:
        papers = "\n".join(f"- {p['t']}" for p in cl["top"][:6])
        prompt = (
            "다음은 한 연구 클러스터의 대표 논문들이다 "
            f"(클러스터명: {cl.get('label', '')}, 핵심어: {', '.join(cl.get('terms', [])[:6])}):\n"
            f"{papers}\n\n"
            "이 클러스터를 아래 4개 중 하나로 분류하라. 판단 규칙을 엄격히 따르라.\n"
            "- 지표·평가: 계량서지학 지표, 인용 분석·영향력, 저널 임팩트팩터, 순위·연구성과 평가, "
            "피어리뷰 제도, 과학 지도(science mapping)\n"
            "- 협업·경력: 팀·공동저자 네트워크, 학제간 협업, 연구자 이동성·경력, "
            "성별·형평성 격차, 산학 지식이전\n"
            "- 오픈사이언스·출판: 오픈액세스, 프리프린트, 재현성·출판편향, 데이터 공유, "
            "약탈적 출판·색인 등 출판 생태계\n"
            "- 기타: 위 셋 어디에도 해당하지 않는 경우만\n\n"
            '오직 JSON만: {"domain":"<위 네 값 중 하나>"}'
        )
        # A failed call must NOT be written as a classification — an empty response
        # silently stored as 기타 is indistinguishable from a real "none of these".
        got = None
        for attempt in range(3):
            try:
                out = llm(prompt)
                s, e = out.find("{"), out.rfind("}")
                if s < 0 or e < 0:
                    raise ValueError(f"no JSON in response (len={len(out)})")
                d = json.loads(out[s:e + 1]).get("domain", "").strip()
                # the model sometimes echoes the whole definition line
                # ("지표·평가: 계량서지학 지표, …") — keep the enum value only
                d = d.split(":")[0].strip()
                if d not in DOMAINS:
                    raise ValueError(f"unknown domain {d!r}")
                got = d
                break
            except Exception as ex:
                print(f"  retry {attempt + 1} c{cl['c']}: {ex}", file=sys.stderr)
        if got:
            cl["domain"] = got
        else:
            cl.pop("domain", None)
        print(f"[c{cl['c']}] {cl.get('label')} -> {cl.get('domain', 'FAILED')}", file=sys.stderr)

    CL_PATH.write_text(json.dumps(CL, ensure_ascii=False, indent=1))
    counts = {}
    for c in CL["clusters"]:
        counts[c.get("domain", "MISSING")] = counts.get(c.get("domain", "MISSING"), 0) + 1
    print(f"wrote {CL_PATH}: {counts}")
    if counts.get("MISSING"):
        sys.exit(f"ERROR: {counts['MISSING']} clusters unassigned — re-run; "
                 f"the map would color them as 기타 without meaning it.")


if __name__ == "__main__":
    main()
