#!/usr/bin/env python3
"""Render the KRISS query-conditioned citation flow as self-contained HTML."""

import html
import json
from pathlib import Path

try:
    from scisci.artifact_html import write_artifact
except ModuleNotFoundError:  # direct: python scisci/build_flow_artifact.py
    from artifact_html import write_artifact

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "viz" / "disruption_flow.json"  # historical filename
CONTENT = ROOT / "data" / "viz" / "kriss_focus_content.json"
OUT = ROOT / "artifacts" / "knowledge_flow.html"

flow = json.load(DATA.open())
content = json.load(CONTENT.open())
flow_ids = {node["id"] for node in flow["nodes"]}
if content["scope"]["query"] != flow.get("query"):
    raise SystemExit("focus content query does not match the flow graph")
if set(content["papers"]) != flow_ids:
    raise SystemExit("focus content paper IDs do not exactly match the flow graph")
if content["scope"].get("source_support_review") != "PASS":
    raise SystemExit("focus content is not source-support reviewed")
nodes = [{
    "id": node["id"],
    "t": node["title"],
    "y": node["year"],
    "c": node["cited"],
    "a": node["authors"],
    "v": node.get("venue"),
    "seed": node["seed"],
    "main": node["main"],
    "kriss": node.get("kriss", False),
    "source_set": node.get("source_set"),
    "label": content["papers"][node["id"]]["label"],
} for node in flow["nodes"]]
edges = [{
    "s": edge["source"],
    "d": edge["target"],
    "m": edge.get("main", False),
} for edge in flow["edges"]]
stats = {
    "nodes": len(nodes),
    "edges": len(edges),
    "main": sum(node["main"] for node in nodes),
    "kriss": sum(node["kriss"] for node in nodes),
}
payload = json.dumps({"query": flow.get("query", ""), "nodes": nodes, "edges": edges,
                      "content": content["papers"], "content_scope": content["scope"]},
                     ensure_ascii=False)

HTML = r"""<title>중량법 표준가스 — 논문 단위 인용 흐름</title>
<style>
  :root{--paper:#FBFAF7;--ink:#1B2530;--ink2:#5A6675;--muted:#8B96A3;
    --line:#E4E0D8;--panel:#F3F0EA;--panel-br:#E0DBD1;--spine:#C8792E;
    --kriss:#2F7183;--background:#A7B0B8;--grid:#EDE9E1}
  @media (prefers-color-scheme:dark){:root{--paper:#0F151A;--ink:#E7EDF3;--ink2:#A9B6C2;
    --muted:#6E7C8A;--line:#232D36;--panel:#151D24;--panel-br:#26313B;--spine:#E0913F;
    --kriss:#75AEC0;--background:#5A6B78;--grid:#1A222A}}
  *{box-sizing:border-box}
  body{margin:0;background:var(--paper);color:var(--ink);font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
    line-height:1.5;-webkit-font-smoothing:antialiased}
  .wrap{max-width:1180px;margin:0 auto;padding:40px 24px 64px}
  .eyebrow{font:12px ui-monospace,"SF Mono",Menlo,monospace;letter-spacing:.14em;text-transform:uppercase;color:var(--ink2)}
  h1{font-size:clamp(26px,4vw,40px);line-height:1.08;letter-spacing:-.02em;margin:.35em 0 .3em;font-weight:760}
  .thesis{font-size:17px;color:var(--ink2);max-width:76ch;margin:0}
  .contract{display:flex;gap:7px;flex-wrap:wrap;margin:16px 0 4px}
  .badge{border:1px solid var(--panel-br);background:var(--panel);border-radius:999px;padding:4px 9px;
    font:11px/1.3 ui-monospace,Menlo,monospace;color:var(--ink2)}
  .reviewline{font:11.5px ui-monospace,Menlo,monospace;color:var(--muted);margin:8px 0 0}
  .legend{display:flex;flex-wrap:wrap;gap:15px 22px;margin:20px 0 8px;font-size:13px;color:var(--ink2);align-items:center}
  .item{display:flex;align-items:center;gap:8px}.sw{width:26px;height:0;border-top:3px solid;flex:none}
  .dot{width:12px;height:12px;border-radius:50%;flex:none}.ring{border:3px solid var(--spine);background:transparent}
  .canvas-wrap{margin-top:14px;border:1px solid var(--line);border-radius:14px;overflow-x:auto;overflow-y:hidden}
  svg{display:block}.yr{font:11px ui-monospace,Menlo,monospace;fill:var(--muted)}
  text.node-label{font-size:10.5px;fill:var(--ink);pointer-events:none;paint-order:stroke;
    stroke:var(--paper);stroke-width:4px;stroke-linejoin:round}
  .edge{fill:none;stroke:var(--background);opacity:.35;stroke-width:1.2}.edge.spine{stroke:var(--spine);opacity:.95;stroke-width:2.6}
  .node{cursor:pointer}.node circle{stroke:var(--paper);stroke-width:1.5}.node.main circle{stroke:var(--spine);stroke-width:3}
  .node.seed circle{stroke-dasharray:3 2}
  .panel{margin-top:20px;border:1px solid var(--panel-br);background:var(--panel);border-radius:12px;padding:18px 20px;min-height:96px}
  .panel .role{font:11px ui-monospace,monospace;letter-spacing:.1em;text-transform:uppercase;color:var(--spine)}
  .panel h3{margin:.35em 0 .3em;font-size:18px;line-height:1.25}.panel .meta{font-size:13.5px;color:var(--ink2)}
  .panel .summary{font-size:14.5px;line-height:1.62;margin:12px 0 8px}.panel .scope{font-size:12px;color:var(--muted);margin:0 0 10px}
  .panel a{color:var(--kriss);text-decoration:none;font-size:13px}.panel a:hover{text-decoration:underline}
  .hint{color:var(--muted);font-size:13px}.foot{margin-top:26px;font-size:12.5px;color:var(--muted);max-width:86ch;
    border-top:1px solid var(--line);padding-top:16px}:focus-visible{outline:2px solid var(--spine);outline-offset:2px}
</style>
<div class="wrap">
  <div class="eyebrow">질문으로 추린 문헌 · 논문 간 직접 인용</div>
  <h1>질문으로 추린 문헌들은 서로 어떻게 인용하는가</h1>
  <p class="thesis"><b>“__QUERY__”</b> 질문으로 추린 논문과 그 문헌 집합 내부 직접 인용을 시간축에 놓았습니다.
  왼쪽→오른쪽은 <b>인용된 선행 논문 → 인용한 후속 논문</b>이라는 지식 흐름 방향이며, 실제 인용 행위는 반대입니다.</p>
  <div class="contract"><span class="badge">관련 문헌 __NNODES__편</span><span class="badge">직접 인용 __NEDGES__건</span>
    <span class="badge">KRISS 연구자 시드 __NKRISS__편 · 배경 문헌 __NBG__편</span><span class="badge">인용망 중심 경로(SPC) __NMAIN__편</span></div>
  <p class="reviewline">출처 지지 범위 검토 완료 · 분야 전문가 검토 전</p>
  <div class="legend">
    <span class="item"><span class="sw" style="border-top-color:var(--spine)"></span>인용망 중심 경로(SPC)의 직접 인용</span>
    <span class="item"><span class="sw" style="border-top-color:var(--background);border-top-width:1px"></span>그 밖의 직접 인용</span>
    <span class="item"><span class="dot" style="background:var(--kriss)"></span>KRISS 시드 문헌</span>
    <span class="item"><span class="dot" style="background:var(--background)"></span>배경 문헌</span>
    <span class="item"><span class="dot ring"></span>인용망 중심 경로(SPC) 문헌</span>
    <span class="item hint">원 크기는 다른 논문에 인용된 횟수, 점선 테두리는 질문 기준 문헌을 나타냅니다. 논문을 선택하면 OpenAlex 논문 정보가 열립니다.</span>
  </div>
  <div class="canvas-wrap"><svg id="viz"></svg></div>
  <div class="panel" id="panel"><div class="role">논문에 마우스를 올리거나 Tab 키로 선택하세요</div>
    <h3>질문으로 추린 문헌의 인용 흐름</h3><div class="meta">논문을 가리키면 제목·초록 검토 요약과 적용 범위가 열립니다.</div></div>
  <p class="foot">데이터: KRISS 연구자 시드 문헌 7,970편과 배경 문헌 10,882편의 분석 문헌 집합에서 추출한 __NNODES__편.
  중심 경로는 이 인용망에서 계산한 Search Path Count(SPC) 결과이므로 분야 전체의 유일한 발전 경로나
  영향력·계승·인과를 뜻하지 않습니다. 논문 요약은 로컬 OpenAlex 제목·초록의 지지 범위를
  검토했으며, 측정·화학 분야 전문가 검토는 아직 수행하지 않았습니다.</p>
</div>
<script>
const DATA=__DATA__,svg=document.getElementById('viz'),panel=document.getElementById('panel'),NS='http://www.w3.org/2000/svg';
const years=DATA.nodes.map(n=>n.y),yMin=Math.min(...years),yMax=Math.max(...years),yearSpan=Math.max(1,yMax-yMin);
const W=Math.max(920,yearSpan*44+160),H=560,padL=70,padR=70,padT=36,padB=44;
const xOf=y=>padL+(y-yMin)/yearSpan*(W-padL-padR),cmax=Math.max(1,...DATA.nodes.map(n=>n.c));
const rOf=c=>5+Math.sqrt(c/cmax)*20,id2n=new Map(DATA.nodes.map(n=>[n.id,n])),nbrs=new Map(DATA.nodes.map(n=>[n.id,[]]));
DATA.edges.forEach(e=>{if(id2n.has(e.s)&&id2n.has(e.d)){nbrs.get(e.s).push(e.d);nbrs.get(e.d).push(e.s);}});
const cy=padT+(H-padT-padB)/2;
DATA.nodes.forEach((n,i)=>{n._x=xOf(n.y);n._y=n.main?cy:cy+((i%2)?1:-1)*(60+(i%5)*26);});
for(let it=0;it<80;it++){
  DATA.nodes.forEach(n=>{const ns=nbrs.get(n.id);if(ns.length){let s=0;ns.forEach(m=>s+=id2n.get(m)._y);n._y+=(s/ns.length-n._y)*(n.main?.12:.32);}
    n._y=Math.max(padT+rOf(n.c),Math.min(H-padB-rOf(n.c),n._y));});
  for(let a=0;a<DATA.nodes.length;a++)for(let b=a+1;b<DATA.nodes.length;b++){const A=DATA.nodes[a],B=DATA.nodes[b];
    if(Math.abs(A._x-B._x)<34){const dy=A._y-B._y,need=rOf(A.c)+rOf(B.c)+6;if(Math.abs(dy)<need){const push=(need-Math.abs(dy))/2*(dy<0?-1:1);A._y+=push;B._y-=push;}}}
}
const mainOrder=[...DATA.nodes].filter(n=>n.main).sort((a,b)=>a.y-b.y||a._y-b._y);
mainOrder.forEach((n,i)=>n._labelAbove=i%2===1);
const edgePath=e=>{const a=id2n.get(e.s),b=id2n.get(e.d),mx=(a._x+b._x)/2;return `M${a._x},${a._y} C${mx},${a._y} ${mx},${b._y} ${b._x},${b._y}`;};
svg.setAttribute('viewBox',`0 0 ${W} ${H}`);svg.setAttribute('width',W);svg.setAttribute('height',H);svg.setAttribute('role','img');
svg.setAttribute('aria-label','중량법 표준가스 질문으로 추린 문헌의 시간축 직접 인용 흐름');
for(let y=Math.ceil(yMin/2)*2;y<=yMax;y+=2){const x=xOf(y),ln=document.createElementNS(NS,'line');
  ln.setAttribute('x1',x);ln.setAttribute('x2',x);ln.setAttribute('y1',padT-8);ln.setAttribute('y2',H-padB+6);ln.setAttribute('stroke','var(--grid)');svg.appendChild(ln);
  const tx=document.createElementNS(NS,'text');tx.setAttribute('x',x);tx.setAttribute('y',H-padB+22);tx.setAttribute('text-anchor','middle');tx.setAttribute('class','yr');tx.textContent="'"+String(y).slice(2);svg.appendChild(tx);}
[...DATA.edges].sort((a,b)=>(a.m?1:0)-(b.m?1:0)).forEach(e=>{if(!id2n.has(e.s)||!id2n.has(e.d))return;const p=document.createElementNS(NS,'path');p.setAttribute('d',edgePath(e));p.setAttribute('class','edge'+(e.m?' spine':''));svg.appendChild(p);});
DATA.nodes.forEach(n=>{const g=document.createElementNS(NS,'g');g.setAttribute('class','node'+(n.main?' main':'')+(n.seed?' seed':''));g.setAttribute('tabindex','0');g.setAttribute('transform',`translate(${n._x},${n._y})`);
  const c=document.createElementNS(NS,'circle');c.setAttribute('r',rOf(n.c));c.setAttribute('fill',n.kriss?'var(--kriss)':'var(--background)');g.appendChild(c);
  if(n.main){const t=document.createElementNS(NS,'text');t.setAttribute('class','node-label');t.setAttribute('x',0);
    t.setAttribute('y',n._labelAbove?-rOf(n.c)-9:rOf(n.c)+16);t.setAttribute('text-anchor','middle');
    t.textContent=n.label.length>20?n.label.slice(0,19)+'…':n.label;g.appendChild(t);}
  const show=()=>render(n);g.addEventListener('mouseenter',show);g.addEventListener('focus',show);g.addEventListener('click',()=>window.open('https://openalex.org/'+n.id,'_blank'));
  g.addEventListener('keydown',ev=>{if(ev.key==='Enter')window.open('https://openalex.org/'+n.id,'_blank');});svg.appendChild(g);});
function render(n){const labels=[n.kriss?'KRISS 연구자 시드':'배경 문헌'];if(n.main)labels.push('인용망 중심 경로(SPC)');if(n.seed)labels.push('질문 기준 문헌');const c=DATA.content[n.id];
  panel.innerHTML=`<div class="role">${labels.join(' · ')}</div><h3>${esc(n.t)}</h3>`+
    `<div class="meta">${esc((n.a||[]).join(', '))} · ${n.y} · ${esc(n.v||'')} · 인용된 횟수 ${n.c.toLocaleString()}</div>`+
    `<p class="summary"><b>${esc(c.label)}</b><br>${esc(c.summary)}</p><p class="scope">범위: ${esc(c.scope_note)}</p>`+
    `<a href="https://openalex.org/${n.id}" target="_blank" rel="noopener">OpenAlex 레코드 열기 ↗</a>`;}
function esc(s){return String(s||'').replace(/[&<>\"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));}
</script>
"""

rendered = (HTML.replace("__DATA__", payload)
            .replace("__QUERY__", html.escape(flow.get("query", "")))
            .replace("__NNODES__", str(stats["nodes"]))
            .replace("__NEDGES__", str(stats["edges"]))
            .replace("__NKRISS__", str(stats["kriss"]))
            .replace("__NBG__", str(stats["nodes"] - stats["kriss"]))
            .replace("__NMAIN__", str(stats["main"])))
OUT.parent.mkdir(parents=True, exist_ok=True)
write_artifact(OUT, rendered)
print(f"wrote {OUT}: {stats['nodes']} nodes, {stats['edges']} edges, "
      f"{stats['kriss']} KRISS")
