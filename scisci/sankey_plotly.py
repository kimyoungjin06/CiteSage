#!/usr/bin/env python3
"""Local, offline Sankey of inter-era citation flow, via Plotly.

Reads the flow + timeline JSON, computes the era->era citation matrix, and
writes a self-contained HTML (plotly.js inlined) you can open in any browser
with no server and no internet. Hover a band to see the count + example
citing->cited paper pairs.

  uv run python scisci/sankey_plotly.py
  # -> data/viz/sankey_plotly.html  (double-click to open)
"""
import json
from collections import Counter, defaultdict
from pathlib import Path

import plotly.graph_objects as go

ROOT = Path(__file__).resolve().parent.parent
flow = json.load((ROOT / "data" / "viz" / "disruption_flow.json").open())
tl = json.load((ROOT / "data" / "viz" / "disruption_timeline.json").open())
OUT = ROOT / "data" / "viz" / "sankey_plotly.html"

nodes = {n["id"]: n for n in flow["nodes"]}
eras = tl["eras"]
NE = len(eras)

# palette (amber-family, one hue per source era so origins are traceable)
ERA_FILL = ["#8C4A1E", "#B26A2C", "#C8792E", "#E0913F"]
LINK_FILL = ["rgba(140,74,30,0.45)", "rgba(178,106,44,0.45)",
             "rgba(200,121,46,0.45)", "rgba(224,145,63,0.45)"]


def era_of(y):
    for i, e in enumerate(eras):
        if e["start"] <= y <= e["end"]:
            return i
    return NE - 1


M = Counter()
examples = defaultdict(list)
for e in flow["edges"]:
    s, t = e["source"], e["target"]           # older -> newer
    if s in nodes and t in nodes:
        si, ti = era_of(nodes[s]["year"]), era_of(nodes[t]["year"])
        if si < ti:
            M[(si, ti)] += 1
            examples[(si, ti)].append((nodes[t]["title"], nodes[s]["title"]))

labels = [f"{e['start']}"
          + (f"–{str(e['end'])[2:]}" if e["end"] != e["start"] else "")
          + f"<br>{e['title']}" for e in eras]
# chronological left->right
node_x = [0.02 + i * (0.96 / (NE - 1)) for i in range(NE)]
node_y = [0.5] * NE

src, tgt, val, lcolor, lcustom = [], [], [], [], []
for (i, j), v in sorted(M.items()):
    src.append(i)
    tgt.append(j)
    val.append(v)
    lcolor.append(LINK_FILL[i % len(LINK_FILL)])
    ex = "<br>".join(f"· {a[:44]} ← 인용← {b[:44]}" for a, b in examples[(i, j)][:5])
    lcustom.append(f"{eras[i]['start']}대 → {eras[j]['start']}대 · 인용 {v}회<br><br>{ex}")

fig = go.Figure(go.Sankey(
    arrangement="fixed",
    node=dict(
        label=labels, x=node_x, y=node_y, pad=40, thickness=22,
        color=[ERA_FILL[i % len(ERA_FILL)] for i in range(NE)],
        line=dict(width=0),
        hovertemplate="<b>%{label}</b><br>유입 %{targetLinks.value} · 유출 %{sourceLinks.value}<extra></extra>",
    ),
    link=dict(
        source=src, target=tgt, value=val, color=lcolor,
        customdata=lcustom,
        hovertemplate="%{customdata}<extra></extra>",
    ),
))
fig.update_layout(
    title=dict(text="지식 흐름 Sankey — 시대 간 인용 (띠 폭 = 인용 횟수)",
               font=dict(size=19)),
    font=dict(family="system-ui, sans-serif", size=13, color="#1B2530"),
    paper_bgcolor="#FBFAF7", plot_bgcolor="#FBFAF7",
    margin=dict(l=20, r=20, t=64, b=30), height=520,
    annotations=[dict(
        x=0, y=-0.08, xref="paper", yref="paper", showarrow=False, align="left",
        text="왼쪽(과거)→오른쪽(현재). 시대는 SPC 중심경로에서 도출. "
             "띠에 마우스를 올리면 실제 인용 논문 쌍이 보입니다.",
        font=dict(size=11, color="#8B96A3"))],
)

OUT.parent.mkdir(parents=True, exist_ok=True)
fig.write_html(str(OUT), include_plotlyjs=True, full_html=True)  # inline → offline
print(f"wrote {OUT}  ({len(val)} flows, offline-ready)")
