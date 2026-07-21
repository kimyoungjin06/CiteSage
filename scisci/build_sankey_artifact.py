#!/usr/bin/env python3
"""Sankey of inter-era citation flow: how each era's knowledge rests on earlier
eras. Band width = citation count between eras. Reveals non-sequential debt —
e.g. the modern disruption debate draws more from the 2000s metrics foundations
than from the adjacent era."""
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
flow = json.load((ROOT / "data" / "viz" / "disruption_flow.json").open())
tl = json.load((ROOT / "data" / "viz" / "disruption_timeline.json").open())
OUT = ROOT / "artifacts" / "knowledge_sankey.html"

nodes = {n["id"]: n for n in flow["nodes"]}
eras = tl["eras"]


def era_of(y):
    for i, e in enumerate(eras):
        if e["start"] <= y <= e["end"]:
            return i
    return len(eras) - 1


M = Counter()
link_papers = defaultdict(list)   # (i,j) -> [(citing_title, cited_title)...]
for e in flow["edges"]:
    s, t = e["source"], e["target"]      # flow older(s) -> newer(t)
    if s in nodes and t in nodes:
        si, ti = era_of(nodes[s]["year"]), era_of(nodes[t]["year"])
        if si < ti:
            M[(si, ti)] += 1
            link_papers[(si, ti)].append([nodes[t]["title"], nodes[s]["title"]])

era_nodes = [{
    "i": i, "start": e["start"], "end": e["end"], "title": e["title"],
    "out": sum(M[(i, j)] for j in range(len(eras))),
    "in": sum(M[(k, i)] for k in range(len(eras))),
} for i, e in enumerate(eras)]
links = [{"s": i, "t": j, "v": v,
          "ex": link_papers[(i, j)][:5]}
         for (i, j), v in sorted(M.items())]

payload = json.dumps({"eras": era_nodes, "links": links}, ensure_ascii=False)

HTML = r"""<title>지식 흐름 Sankey — 시대 간 인용</title>
<style>
  :root{--paper:#FBFAF7;--ink:#1B2530;--ink2:#5A6675;--muted:#8B96A3;--line:#E4E0D8;
    --panel:#F3F0EA;--panel-br:#E0DBD1;--spine:#C8792E;--spine-soft:#E7B788;--link:#3F7385;}
  @media (prefers-color-scheme:dark){:root{--paper:#0F151A;--ink:#E7EDF3;--ink2:#A9B6C2;
    --muted:#6E7C8A;--line:#232D36;--panel:#141C23;--panel-br:#27323C;--spine:#E0913F;
    --spine-soft:#7A5628;--link:#79AABC;}}
  :root[data-theme="light"]{--paper:#FBFAF7;--ink:#1B2530;--ink2:#5A6675;--muted:#8B96A3;
    --line:#E4E0D8;--panel:#F3F0EA;--panel-br:#E0DBD1;--spine:#C8792E;--spine-soft:#E7B788;--link:#3F7385;}
  :root[data-theme="dark"]{--paper:#0F151A;--ink:#E7EDF3;--ink2:#A9B6C2;--muted:#6E7C8A;
    --line:#232D36;--panel:#141C23;--panel-br:#27323C;--spine:#E0913F;--spine-soft:#7A5628;--link:#79AABC;}
  *{box-sizing:border-box}
  body{margin:0;background:var(--paper);color:var(--ink);
    font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;line-height:1.5}
  .wrap{max-width:1000px;margin:0 auto;padding:42px 24px 64px}
  .eyebrow{font-family:ui-monospace,Menlo,monospace;font-size:12px;letter-spacing:.14em;
    text-transform:uppercase;color:var(--ink2)}
  h1{font-size:clamp(25px,4vw,38px);line-height:1.08;letter-spacing:-.02em;margin:.34em 0 .3em;
    text-wrap:balance;font-weight:760}
  .lede{font-size:16.5px;color:var(--ink2);max-width:66ch;margin:0}
  .insight{font-size:14px;color:var(--ink);background:var(--panel);border:1px solid var(--panel-br);
    border-left:3px solid var(--spine);border-radius:8px;padding:12px 15px;margin:22px 0 6px;max-width:70ch}
  .canvas-wrap{margin-top:14px;border:1px solid var(--line);border-radius:14px;overflow-x:auto}
  svg{display:block}
  .etitle{font-size:13px;fill:var(--ink);font-weight:650}
  .eperiod{font-family:ui-monospace,monospace;font-size:11px;fill:var(--spine)}
  .ecount{font-family:ui-monospace,monospace;font-size:11px;fill:var(--muted)}
  .ribbon{fill:var(--spine);opacity:.32;stroke:none;transition:opacity .12s}
  .ribbon:hover{opacity:.72}
  .enode{fill:var(--spine)}
  .tip{position:fixed;z-index:20;max-width:340px;background:var(--panel);border:1px solid var(--panel-br);
    border-radius:10px;padding:11px 13px;font-size:12.5px;line-height:1.45;
    box-shadow:0 8px 30px rgba(0,0,0,.16);pointer-events:none;opacity:0;transition:opacity .12s}
  .tip b{color:var(--ink)}
  .foot{margin-top:26px;font-size:12.5px;color:var(--muted);max-width:74ch;
    border-top:1px solid var(--line);padding-top:16px}
</style>
<div class="wrap">
  <div class="eyebrow">Science of Science · Inter-era citation flow</div>
  <h1>어느 시대가 어느 토대 위에 섰는가</h1>
  <p class="lede">시대 간 인용 흐름을 Sankey로. 띠의 <b>폭 = 인용 횟수</b>. 왼쪽(과거)에서
  오른쪽(현재)으로 지식이 흐르며, 각 시대가 어떤 이전 시대를 얼마나 딛고 섰는지 보여줍니다.</p>
  <div class="insight" id="insight">…</div>
  <div class="canvas-wrap"><svg id="viz"></svg></div>
  <p class="foot">데이터: SciSci 코퍼스 32편 서브그래프의 시대 간 인용. 시대는 SPC 중심경로에서
  도출(<a href="#" onclick="return false">research_timeline</a> 참조). 흐름이 순차적이지 않다는 점 —
  최신 시대가 인접 시대보다 먼 과거 토대를 더 많이 인용한다는 점 — 이 단순 연표에는 안 보이는 구조입니다.</p>
</div>
<div class="tip" id="tip"></div>
<script>
const D=__DATA__; const NS='http://www.w3.org/2000/svg';
const svg=document.getElementById('viz'), tip=document.getElementById('tip');
const W=940,H=460,padX=90,padY=48,barW=20;
const nE=D.eras.length;
const colX=i=> padX + i*( (W-2*padX-barW)/(nE-1) );
const maxThru=Math.max(...D.eras.map(e=>Math.max(e.in,e.out)),1);
const unit=(H-2*padY)/maxThru;
const cy=H/2;
// node geometry
D.eras.forEach(e=>{ e.h=Math.max(e.in,e.out)*unit; e.x=colX(e.i);
  e.y0=cy-e.h/2; e.outCur=e.y0; e.inCur=e.y0; });

svg.setAttribute('viewBox',`0 0 ${W} ${H}`); svg.setAttribute('width',W); svg.setAttribute('height',H);
svg.setAttribute('role','img'); svg.setAttribute('aria-label','시대 간 인용 흐름 Sankey 다이어그램');

// ribbons (draw widest first so thin ones stay clickable on top)
const links=[...D.links].sort((a,b)=>b.v-a.v);
links.forEach(L=>{
  const s=D.eras[L.s], t=D.eras[L.t];
  const w=L.v*unit;
  const y0s=s.outCur; s.outCur+=w;
  const y0t=t.inCur; t.inCur+=w;
  const x0=s.x+barW, x1=t.x;
  const xm=(x0+x1)/2;
  const p=document.createElementNS(NS,'path');
  p.setAttribute('d',
    `M${x0},${y0s} C${xm},${y0s} ${xm},${y0t} ${x1},${y0t} `+
    `L${x1},${y0t+w} C${xm},${y0t+w} ${xm},${y0s+w} ${x0},${y0s+w} Z`);
  p.setAttribute('class','ribbon');
  p.addEventListener('mouseenter',ev=>{
    const exs=(L.ex||[]).map(x=>`· ${esc(trunc(x[0],38))} <span style="color:var(--muted)">→ 인용→</span> ${esc(trunc(x[1],38))}`).join('<br>');
    tip.innerHTML=`<b>${s.start}대 → ${t.start}대</b> · 인용 ${L.v}회<br><span style="color:var(--ink2)">${s.title} → ${t.title}</span><br><br>${exs}`;
    tip.style.opacity='1'; move(ev);
  });
  p.addEventListener('mousemove',move);
  p.addEventListener('mouseleave',()=>tip.style.opacity='0');
  svg.appendChild(p);
});
function move(ev){ tip.style.left=Math.min(ev.clientX+14,window.innerWidth-350)+'px';
  tip.style.top=(ev.clientY+14)+'px'; }

// era nodes + labels
D.eras.forEach(e=>{
  const r=document.createElementNS(NS,'rect');
  r.setAttribute('x',e.x);r.setAttribute('y',e.y0);r.setAttribute('width',barW);
  r.setAttribute('height',Math.max(e.h,3));r.setAttribute('rx',3);r.setAttribute('class','enode');
  svg.appendChild(r);
  const per=document.createElementNS(NS,'text');
  per.setAttribute('x',e.x+barW/2);per.setAttribute('y',e.y0-24);per.setAttribute('text-anchor','middle');
  per.setAttribute('class','eperiod');per.textContent=e.start+(e.end!==e.start?'–'+String(e.end).slice(2):'');
  svg.appendChild(per);
  const ti=document.createElementNS(NS,'text');
  ti.setAttribute('x',e.x+barW/2);ti.setAttribute('y',e.y0-9);ti.setAttribute('text-anchor','middle');
  ti.setAttribute('class','etitle');
  ti.textContent=trunc(e.title,22);
  svg.appendChild(ti);
  const ct=document.createElementNS(NS,'text');
  ct.setAttribute('x',e.x+barW/2);ct.setAttribute('y',e.y0+e.h+16);ct.setAttribute('text-anchor','middle');
  ct.setAttribute('class','ecount');
  ct.textContent=(e.in?`↓${e.in} `:'')+(e.out?`↑${e.out}`:'');
  svg.appendChild(ct);
});

// headline insight (computed)
const byTarget={};
D.links.forEach(L=>{(byTarget[L.t]=byTarget[L.t]||[]).push(L);});
const last=D.eras.length-1;
const intoLast=(byTarget[last]||[]).sort((a,b)=>b.v-a.v);
if(intoLast.length){
  const top=intoLast[0];
  document.getElementById('insight').innerHTML=
    `핵심: <b>${D.eras[last].start}대</b>의 지식은 인접한 ${D.eras[last-1].start}대가 아니라 `+
    `가장 먼 <b>${D.eras[top.s].start}대(${esc(D.eras[top.s].title)})</b>를 가장 많이(${top.v}회) 인용합니다 — `+
    `최신 논쟁이 분야의 <b>가장 오래된 토대</b>로 회귀하고 있다는 신호.`;
}
function trunc(s,n){s=s||'';return s.length>n?s.slice(0,n-1)+'…':s;}
function esc(s){return (s||'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}
</script>
"""
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(HTML.replace("__DATA__", payload))
print(f"wrote {OUT}: {len(era_nodes)} eras, {len(links)} flows")
