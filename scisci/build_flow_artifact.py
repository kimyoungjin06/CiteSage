#!/usr/bin/env python3
"""Render the temporal citation-flow data into a self-contained HTML artifact."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "viz" / "disruption_flow.json"
OUT = ROOT / "artifacts" / "knowledge_flow.html"

d = json.load(DATA.open())
# slim payload for the page
nodes = [{"id": n["id"], "t": n["title"], "y": n["year"], "c": n["cited"],
          "a": n["authors"], "v": n.get("venue"), "seed": n["seed"], "main": n["main"]}
         for n in d["nodes"]]
edges = [{"s": e["source"], "d": e["target"], "r": e["rel"], "m": e.get("main", False)}
         for e in d["edges"]]
payload = json.dumps({"nodes": nodes, "edges": edges}, ensure_ascii=False)

HTML = r"""<title>지식의 흐름 — Science of Science 인용 계보</title>
<style>
  :root{
    --paper:#FBFAF7; --ink:#1B2530; --ink2:#5A6675; --muted:#8B96A3;
    --line:#E4E0D8; --panel:#F3F0EA; --panel-br:#E0DBD1;
    --spine:#C8792E; --spine-soft:#E7B788; --tributary:#5E7A86; --node-off:#9AA6B2;
    --grid:#EDE9E1;
  }
  @media (prefers-color-scheme:dark){:root{
    --paper:#0F151A; --ink:#E7EDF3; --ink2:#A9B6C2; --muted:#6E7C8A;
    --line:#232D36; --panel:#151D24; --panel-br:#26313B;
    --spine:#E0913F; --spine-soft:#7A5628; --tributary:#6FA0B0; --node-off:#5A6B78;
    --grid:#1A222A;
  }}
  :root[data-theme="light"]{
    --paper:#FBFAF7; --ink:#1B2530; --ink2:#5A6675; --muted:#8B96A3;
    --line:#E4E0D8; --panel:#F3F0EA; --panel-br:#E0DBD1;
    --spine:#C8792E; --spine-soft:#E7B788; --tributary:#5E7A86; --node-off:#9AA6B2; --grid:#EDE9E1;
  }
  :root[data-theme="dark"]{
    --paper:#0F151A; --ink:#E7EDF3; --ink2:#A9B6C2; --muted:#6E7C8A;
    --line:#232D36; --panel:#151D24; --panel-br:#26313B;
    --spine:#E0913F; --spine-soft:#7A5628; --tributary:#6FA0B0; --node-off:#5A6B78; --grid:#1A222A;
  }
  *{box-sizing:border-box}
  body{margin:0;background:var(--paper);color:var(--ink);
    font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
    line-height:1.5;-webkit-font-smoothing:antialiased}
  .wrap{max-width:1180px;margin:0 auto;padding:40px 24px 64px}
  .eyebrow{font-family:ui-monospace,"SF Mono",Menlo,monospace;font-size:12px;
    letter-spacing:.14em;text-transform:uppercase;color:var(--ink2)}
  h1{font-size:clamp(26px,4vw,40px);line-height:1.08;letter-spacing:-.02em;
    margin:.35em 0 .3em;text-wrap:balance;font-weight:760}
  .thesis{font-size:17px;color:var(--ink2);max-width:64ch;margin:0}
  .legend{display:flex;flex-wrap:wrap;gap:18px 24px;margin:26px 0 8px;
    font-size:13px;color:var(--ink2);align-items:center}
  .legend .item{display:flex;align-items:center;gap:8px}
  .sw{width:26px;height:0;border-top-width:3px;border-top-style:solid;flex:none}
  .dot{width:12px;height:12px;border-radius:50%;flex:none}
  .canvas-wrap{margin-top:14px;border:1px solid var(--line);border-radius:14px;
    background:linear-gradient(var(--paper),var(--paper));overflow-x:auto;overflow-y:hidden}
  svg{display:block}
  .yr{font-family:ui-monospace,"SF Mono",Menlo,monospace;font-size:11px;fill:var(--muted)}
  .glab{font-size:11.5px;fill:var(--ink2)}
  text.node-label{font-size:11px;fill:var(--ink);pointer-events:none}
  .edge{fill:none;stroke:var(--node-off);opacity:.28;stroke-width:1}
  .edge.spine{stroke:var(--spine);opacity:.95;stroke-width:2.4}
  .edge.ext{stroke:var(--tributary);opacity:.6;stroke-width:1.5}
  .node{cursor:pointer}
  .node circle{stroke:var(--paper);stroke-width:1.5}
  .panel{margin-top:20px;border:1px solid var(--panel-br);background:var(--panel);
    border-radius:12px;padding:18px 20px;min-height:96px}
  .panel .role{font-family:ui-monospace,monospace;font-size:11px;letter-spacing:.1em;
    text-transform:uppercase;color:var(--spine)}
  .panel h3{margin:.35em 0 .3em;font-size:18px;line-height:1.25}
  .panel .meta{font-size:13.5px;color:var(--ink2);font-variant-numeric:tabular-nums}
  .panel a{color:var(--tributary);text-decoration:none;font-size:13px}
  .panel a:hover{text-decoration:underline}
  .hint{color:var(--muted);font-size:13px}
  .foot{margin-top:26px;font-size:12.5px;color:var(--muted);max-width:70ch;
    border-top:1px solid var(--line);padding-top:16px}
  :focus-visible{outline:2px solid var(--spine);outline-offset:2px}
</style>

<div class="wrap">
  <div class="eyebrow">Science of Science · 인용 계보</div>
  <h1>지식은 어떻게 흐르고 진화하는가</h1>
  <p class="thesis">팀 규모와 <b>disruption</b> 연구 계보를 시간축 인용 흐름으로 본 지도.
  굵은 호박색 <b>중심 줄기(main path)</b>는 SPC 분석으로 뽑은 이 분야 발전의 척추 —
  개별 인용이 아니라 지식이 실제로 전달된 경로입니다.</p>

  <div class="legend">
    <span class="item"><span class="sw" style="border-top-color:var(--spine);border-top-width:3px"></span>중심 줄기 (main path)</span>
    <span class="item"><span class="sw" style="border-top-color:var(--tributary);border-top-width:2px"></span>계승·방법 인용 (extends)</span>
    <span class="item"><span class="sw" style="border-top-color:var(--node-off);opacity:.5"></span>일반 인용</span>
    <span class="item"><span class="dot" style="background:var(--spine)"></span>줄기 논문</span>
    <span class="item"><span class="dot" style="background:var(--node-off)"></span>주변 논문</span>
    <span class="item hint">원 크기 = 피인용수 · 가로축 = 발표연도 · 클릭 = OpenAlex</span>
  </div>

  <div class="canvas-wrap"><svg id="viz"></svg></div>

  <div class="panel" id="panel">
    <div class="role">노드에 마우스를 올리거나 클릭하세요</div>
    <h3>지식 흐름 지도</h3>
    <div class="meta">왼쪽(과거) → 오른쪽(현재)로 인용이 흐릅니다. 중심 줄기를 따라가면 이 분야가
    계량지표 → 인용동학 → 팀·disruption 과학으로 전개된 궤적이 보입니다.</div>
  </div>

  <p class="foot">데이터: OpenAlex 8,449편 SciSci 코퍼스에서 질의로 추출한 32편 서브그래프,
  코퍼스 내부 인용만 표시. 중심 줄기는 Search Path Count(SPC) 메인패스 분석.
  인용 유형(extends)은 Semantic Scholar citation intent 기반(부분 커버리지).</p>
</div>

<script>
const DATA = __DATA__;
const svg = document.getElementById('viz');
const panel = document.getElementById('panel');
const NS = 'http://www.w3.org/2000/svg';

const years = DATA.nodes.map(n=>n.y);
const yMin = Math.min(...years), yMax = Math.max(...years);
const W = Math.max(920, (yMax-yMin)*44 + 160), H = 560;
const padL=70, padR=70, padT=36, padB=44;
const xOf = y => padL + (y-yMin)/(yMax-yMin) * (W-padL-padR);
const cmax = Math.max(...DATA.nodes.map(n=>n.c));
const rOf = c => 5 + Math.sqrt(c/cmax)*20;

// ---- layout: X=year, Y=barycentric crossing reduction + overlap resolution ----
const id2n = new Map(DATA.nodes.map(n=>[n.id,n]));
const nbrs = new Map(DATA.nodes.map(n=>[n.id,[]]));
DATA.edges.forEach(e=>{ if(id2n.has(e.s)&&id2n.has(e.d)){ nbrs.get(e.s).push(e.d); nbrs.get(e.d).push(e.s);} });
// init Y: main path centered, others spread by index parity
const cy = padT + (H-padT-padB)/2;
DATA.nodes.forEach((n,i)=>{ n._x = xOf(n.y); n._y = n.main ? cy : cy + ((i%2)?1:-1)*(60+ (i%5)*26); });
for(let it=0; it<80; it++){
  DATA.nodes.forEach(n=>{
    const ns = nbrs.get(n.id);
    if(ns.length){ let s=0; ns.forEach(m=>s+=id2n.get(m)._y); let t=s/ns.length;
      n._y += (t-n._y)* (n.main?0.12:0.32); }
    n._y = Math.max(padT+rOf(n.c), Math.min(H-padB-rOf(n.c), n._y));
  });
  // resolve overlaps for nodes close in X
  for(let a=0;a<DATA.nodes.length;a++)for(let b=a+1;b<DATA.nodes.length;b++){
    const A=DATA.nodes[a],B=DATA.nodes[b];
    if(Math.abs(A._x-B._x)<34){ const dy=A._y-B._y, need=rOf(A.c)+rOf(B.c)+6;
      if(Math.abs(dy)<need){ const push=(need-Math.abs(dy))/2*(dy<0?-1:1);
        A._y+=push; B._y-=push; }}
  }
}

function edgePath(e){
  const a=id2n.get(e.s), b=id2n.get(e.d);
  const mx=(a._x+b._x)/2;
  return `M${a._x},${a._y} C${mx},${a._y} ${mx},${b._y} ${b._x},${b._y}`;
}

// ---- render ----
svg.setAttribute('viewBox',`0 0 ${W} ${H}`);
svg.setAttribute('width',W); svg.setAttribute('height',H);
svg.setAttribute('role','img');
svg.setAttribute('aria-label','팀 규모와 disruption 연구의 시간축 인용 흐름 지도');

// grid: year ticks
for(let y=Math.ceil(yMin/2)*2; y<=yMax; y+=2){
  const x=xOf(y);
  const ln=document.createElementNS(NS,'line');
  ln.setAttribute('x1',x);ln.setAttribute('x2',x);ln.setAttribute('y1',padT-8);ln.setAttribute('y2',H-padB+6);
  ln.setAttribute('stroke','var(--grid)');ln.setAttribute('stroke-width','1');
  svg.appendChild(ln);
  const tx=document.createElementNS(NS,'text');
  tx.setAttribute('x',x);tx.setAttribute('y',H-padB+22);tx.setAttribute('text-anchor','middle');
  tx.setAttribute('class','yr');tx.textContent="'"+String(y).slice(2);
  svg.appendChild(tx);
}
// arrowhead
const defs=document.createElementNS(NS,'defs');
defs.innerHTML=`<marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="var(--spine)"/></marker>`;
svg.appendChild(defs);

// edges (draw non-spine first, spine on top)
const eSorted=[...DATA.edges].sort((a,b)=>(a.m?1:0)-(b.m?1:0));
eSorted.forEach(e=>{
  if(!id2n.has(e.s)||!id2n.has(e.d))return;
  const p=document.createElementNS(NS,'path');
  p.setAttribute('d',edgePath(e));
  p.setAttribute('class','edge'+(e.m?' spine':(e.r==='extends'?' ext':'')));
  if(e.m) p.setAttribute('marker-end','url(#ah)');
  svg.appendChild(p);
});

// nodes
DATA.nodes.forEach(n=>{
  const g=document.createElementNS(NS,'g');
  g.setAttribute('class','node'); g.setAttribute('tabindex','0');
  g.setAttribute('transform',`translate(${n._x},${n._y})`);
  const c=document.createElementNS(NS,'circle');
  c.setAttribute('r',rOf(n.c));
  c.setAttribute('fill', n.main?'var(--spine)':'var(--node-off)');
  if(n.seed){ c.setAttribute('stroke','var(--ink)'); c.setAttribute('stroke-width','2'); c.setAttribute('stroke-dasharray','2 2'); }
  g.appendChild(c);
  // label only for main-path / high-cite to avoid clutter
  if(n.main || n.c>1400){
    const t=document.createElementNS(NS,'text');
    t.setAttribute('class','node-label');
    t.setAttribute('x',0); t.setAttribute('y',rOf(n.c)+13);
    t.setAttribute('text-anchor','middle');
    let short=n.t.length>26?n.t.slice(0,25)+'…':n.t;
    t.textContent=short;
    g.appendChild(t);
  }
  const show=()=>render(n);
  g.addEventListener('mouseenter',show);
  g.addEventListener('focus',show);
  g.addEventListener('click',()=>window.open('https://openalex.org/'+n.id,'_blank'));
  g.addEventListener('keydown',ev=>{if(ev.key==='Enter')window.open('https://openalex.org/'+n.id,'_blank');});
  svg.appendChild(g);
});

function render(n){
  const role = n.main ? '중심 줄기 · MAIN PATH' : (n.seed?'질의 시드 논문':'주변 논문');
  panel.innerHTML =
    `<div class="role">${role}</div>`+
    `<h3>${esc(n.t)}</h3>`+
    `<div class="meta">${esc((n.a||[]).join(', '))} · ${n.y} · ${esc(n.v||'')} · 피인용 ${n.c.toLocaleString()}</div>`+
    `<a href="https://openalex.org/${n.id}" target="_blank" rel="noopener">OpenAlex에서 열기 ↗</a>`;
}
function esc(s){return (s||'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}
</script>
"""

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(HTML.replace("__DATA__", payload))
print(f"wrote {OUT} ({len(nodes)} nodes)")
