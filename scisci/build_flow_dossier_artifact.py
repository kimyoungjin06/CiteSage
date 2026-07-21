#!/usr/bin/env python3
"""Flow map + click-to-dossier: the citation-flow graph where clicking any paper
opens its grounded dossier (built-on / contributed / received), and the lineage
is navigable — parent/child chips re-center the dossier."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FLOW = json.load((ROOT / "data" / "viz" / "disruption_flow.json").open())
DOSS = json.load((ROOT / "data" / "viz" / "dossiers.json").open())
OUT = ROOT / "artifacts" / "flow_dossier.html"

# meta map for [W] chip resolution: flow nodes + all dossier parents/children
meta = {}
for n in FLOW["nodes"]:
    meta[n["id"]] = {"t": n["title"], "y": n["year"], "a": n["authors"], "c": n["cited"]}
for w, d in DOSS.items():
    for p in d["parents"] + d["children"]:
        meta.setdefault(p["id"], {"t": p["t"], "y": p.get("y"), "a": [], "c": p.get("c", 0)})

nodes = [{"id": n["id"], "t": n["title"], "y": n["year"], "c": n["cited"],
          "main": n["main"], "seed": n["seed"]} for n in FLOW["nodes"]]
edges = [{"s": e["source"], "d": e["target"], "m": e.get("main", False)} for e in FLOW["edges"]]
payload = json.dumps({"nodes": nodes, "edges": edges, "dossiers": DOSS, "meta": meta},
                     ensure_ascii=False)

HTML = r"""<title>인용 계보 + 논문 서사 — Science of Science</title>
<style>
  :root{--paper:#FBFAF7;--ink:#1B2530;--ink2:#5A6675;--muted:#8B96A3;--line:#E4E0D8;
    --panel:#F3F0EA;--panel-br:#E0DBD1;--spine:#C8792E;--spine-soft:#E7B788;--node-off:#9AA6B2;
    --grid:#EDE9E1;--link:#3F7385;--ext:#5E7A86;--dispute:#C0453B;--chip:#EFEAE1;--chip-br:#DED7CB;}
  @media (prefers-color-scheme:dark){:root{--paper:#0F151A;--ink:#E7EDF3;--ink2:#A9B6C2;
    --muted:#6E7C8A;--line:#232D36;--panel:#141C23;--panel-br:#27323C;--spine:#E0913F;
    --spine-soft:#7A5628;--node-off:#5A6B78;--grid:#1A222A;--link:#79AABC;--ext:#6FA0B0;
    --dispute:#D66A60;--chip:#18212A;--chip-br:#2A3540;}}
  :root[data-theme="light"]{--paper:#FBFAF7;--ink:#1B2530;--ink2:#5A6675;--muted:#8B96A3;--line:#E4E0D8;
    --panel:#F3F0EA;--panel-br:#E0DBD1;--spine:#C8792E;--spine-soft:#E7B788;--node-off:#9AA6B2;
    --grid:#EDE9E1;--link:#3F7385;--ext:#5E7A86;--dispute:#C0453B;--chip:#EFEAE1;--chip-br:#DED7CB;}
  :root[data-theme="dark"]{--paper:#0F151A;--ink:#E7EDF3;--ink2:#A9B6C2;--muted:#6E7C8A;--line:#232D36;
    --panel:#141C23;--panel-br:#27323C;--spine:#E0913F;--spine-soft:#7A5628;--node-off:#5A6B78;
    --grid:#1A222A;--link:#79AABC;--ext:#6FA0B0;--dispute:#D66A60;--chip:#18212A;--chip-br:#2A3540;}
  *{box-sizing:border-box}
  body{margin:0;background:var(--paper);color:var(--ink);
    font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;line-height:1.5}
  .wrap{max-width:1240px;margin:0 auto;padding:38px 22px 60px}
  .eyebrow{font-family:ui-monospace,Menlo,monospace;font-size:12px;letter-spacing:.14em;
    text-transform:uppercase;color:var(--ink2)}
  h1{font-size:clamp(24px,3.6vw,36px);line-height:1.08;letter-spacing:-.02em;margin:.3em 0 .28em;
    text-wrap:balance;font-weight:760}
  .lede{font-size:16px;color:var(--ink2);max-width:70ch;margin:0 0 18px}
  .layout{display:grid;grid-template-columns:1.35fr 1fr;gap:20px;align-items:start}
  @media (max-width:900px){.layout{grid-template-columns:1fr}}
  .canvas-wrap{border:1px solid var(--line);border-radius:12px;overflow-x:auto}
  svg{display:block}
  .yr{font-family:ui-monospace,monospace;font-size:11px;fill:var(--muted)}
  .edge{fill:none;stroke:var(--node-off);opacity:.26;stroke-width:1}
  .edge.spine{stroke:var(--spine);opacity:.9;stroke-width:2.4}
  .node{cursor:pointer}
  .node circle{stroke:var(--paper);stroke-width:1.5}
  .node.sel circle{stroke:var(--ink);stroke-width:2.5}
  .dossier{border:1px solid var(--panel-br);background:var(--panel);border-radius:12px;
    padding:18px 20px;position:sticky;top:16px;min-height:340px}
  .role{display:inline-block;font-family:ui-monospace,monospace;font-size:10.5px;letter-spacing:.08em;
    text-transform:uppercase;color:var(--spine);border:1px solid var(--spine);border-radius:20px;
    padding:2px 9px;margin:0 6px 6px 0}
  .dossier h2{font-size:18px;line-height:1.25;margin:.4em 0 .2em}
  .dmeta{font-size:12.5px;color:var(--muted);font-variant-numeric:tabular-nums;margin-bottom:12px}
  .narr{font-size:14.5px;margin:0 0 16px;line-height:1.62}
  .lin{display:grid;grid-template-columns:1fr;gap:5px;margin-bottom:12px}
  .lin .h{font-family:ui-monospace,monospace;font-size:11px;letter-spacing:.06em;color:var(--ink2);
    margin-bottom:2px}
  .ref{font-size:12.5px;padding:5px 9px;border:1px solid var(--chip-br);background:var(--chip);
    border-radius:7px;cursor:pointer;display:flex;justify-content:space-between;gap:8px;align-items:baseline}
  .ref:hover{border-color:var(--spine)}
  .ref .y{font-family:ui-monospace,monospace;color:var(--muted);font-size:11px;flex:none}
  .ref .rel{font-size:10px;padding:0 5px;border-radius:4px;flex:none}
  .rel.계승{background:var(--ext);color:#fff}
  .rel.배경{background:var(--chip-br);color:var(--ink2)}
  .cite{cursor:pointer;color:var(--link);font-family:ui-monospace,monospace;font-size:.78em;
    vertical-align:.32em;text-decoration:none;font-weight:600}
  .cite:hover{text-decoration:underline}
  .empty{color:var(--muted);font-size:14px}
  .foot{margin-top:22px;font-size:12px;color:var(--muted);max-width:80ch;border-top:1px solid var(--line);padding-top:14px}
  :focus-visible{outline:2px solid var(--spine);outline-offset:2px}
</style>
<div class="wrap">
  <div class="eyebrow">Science of Science · Citation lineage + paper narrative</div>
  <h1>논문을 클릭하면, 그 논문의 서사가 열린다</h1>
  <p class="lede">시간축 인용 흐름 위에서 아무 논문이나 클릭하세요. 오른쪽에 그 논문의
  <b>근거 기반 dossier</b>가 열립니다 — ① 무엇을 딛고 섰나(부모 인용) ② 무엇을 기여했나(초록)
  ③ 어떻게 이어졌나(자식 인용). 모든 서술은 실제 인용에 앵커링돼 [W] 칩·목록을 클릭하면
  계보를 따라 이동합니다.</p>
  <div class="layout">
    <div class="canvas-wrap"><svg id="viz"></svg></div>
    <div class="dossier" id="dossier"><p class="empty">← 논문 노드를 클릭하면 서사가 여기에 표시됩니다. ★ = 중심경로.</p></div>
  </div>
  <p class="foot">부모/자식은 코퍼스 내 실제 인용 관계. 서술은 그 논문의 인용 이웃과 초록에 근거해 생성
  (gpt-oss:120b), 제공된 논문만 [W]로 인용하고 없는 건 지어내지 않도록 제약. paper-curation이 관계를
  LLM 추론으로 만드는 것과 달리, 여기 계보는 인용 기록에 근거합니다.</p>
</div>
<script>
const D=__DATA__; const NS='http://www.w3.org/2000/svg';
const svg=document.getElementById('viz'), dossier=document.getElementById('dossier');
const meta=D.meta, DOSS=D.dossiers, id2n=new Map(D.nodes.map(n=>[n.id,n]));

// ---- layout (X=year, barycentric Y) ----
const years=D.nodes.map(n=>n.y), yMin=Math.min(...years), yMax=Math.max(...years);
const W=Math.max(560,(yMax-yMin)*26+120), H=560, padL=54,padR=54,padT=30,padB=42;
const xOf=y=>padL+(y-yMin)/(yMax-yMin)*(W-padL-padR);
const cmax=Math.max(...D.nodes.map(n=>n.c)); const rOf=c=>4.5+Math.sqrt(c/cmax)*17;
const nbr=new Map(D.nodes.map(n=>[n.id,[]]));
D.edges.forEach(e=>{if(id2n.has(e.s)&&id2n.has(e.d)){nbr.get(e.s).push(e.d);nbr.get(e.d).push(e.s);}});
const cy=padT+(H-padT-padB)/2;
D.nodes.forEach((n,i)=>{n._x=xOf(n.y);n._y=n.main?cy:cy+((i%2)?1:-1)*(56+(i%5)*22);});
for(let it=0;it<80;it++){
  D.nodes.forEach(n=>{const ns=nbr.get(n.id);if(ns.length){let s=0;ns.forEach(m=>s+=id2n.get(m)._y);
    n._y+=(s/ns.length-n._y)*(n.main?0.12:0.32);}
    n._y=Math.max(padT+rOf(n.c),Math.min(H-padB-rOf(n.c),n._y));});
  for(let a=0;a<D.nodes.length;a++)for(let b=a+1;b<D.nodes.length;b++){
    const A=D.nodes[a],B=D.nodes[b];
    if(Math.abs(A._x-B._x)<30){const dy=A._y-B._y,need=rOf(A.c)+rOf(B.c)+5;
      if(Math.abs(dy)<need){const p=(need-Math.abs(dy))/2*(dy<0?-1:1);A._y+=p;B._y-=p;}}}
}
svg.setAttribute('viewBox',`0 0 ${W} ${H}`);svg.setAttribute('width',W);svg.setAttribute('height',H);
svg.setAttribute('role','img');svg.setAttribute('aria-label','인용 흐름 지도; 노드 클릭 시 서사 표시');
for(let y=Math.ceil(yMin/3)*3;y<=yMax;y+=3){const x=xOf(y);
  const t=document.createElementNS(NS,'text');t.setAttribute('x',x);t.setAttribute('y',H-padB+20);
  t.setAttribute('text-anchor','middle');t.setAttribute('class','yr');t.textContent="'"+String(y).slice(2);
  svg.appendChild(t);}
[...D.edges].sort((a,b)=>(a.m?1:0)-(b.m?1:0)).forEach(e=>{
  if(!id2n.has(e.s)||!id2n.has(e.d))return;const a=id2n.get(e.s),b=id2n.get(e.d),mx=(a._x+b._x)/2;
  const p=document.createElementNS(NS,'path');
  p.setAttribute('d',`M${a._x},${a._y} C${mx},${a._y} ${mx},${b._y} ${b._x},${b._y}`);
  p.setAttribute('class','edge'+(e.m?' spine':''));svg.appendChild(p);});
const gmap={};
D.nodes.forEach(n=>{
  const g=document.createElementNS(NS,'g');g.setAttribute('class','node');g.setAttribute('tabindex','0');
  g.setAttribute('transform',`translate(${n._x},${n._y})`);
  const c=document.createElementNS(NS,'circle');c.setAttribute('r',rOf(n.c));
  c.setAttribute('fill',n.main?'var(--spine)':'var(--node-off)');
  if(n.seed){c.setAttribute('stroke','var(--ink)');c.setAttribute('stroke-dasharray','2 2');}
  g.appendChild(c);
  g.addEventListener('click',()=>select(n.id));
  g.addEventListener('keydown',ev=>{if(ev.key==='Enter')select(n.id);});
  svg.appendChild(g);gmap[n.id]=g;});

function select(id){
  Object.values(gmap).forEach(g=>g.classList.remove('sel'));
  if(gmap[id])gmap[id].classList.add('sel');
  const d=DOSS[id], m=meta[id]||{};
  if(!d){ // paper outside dossier set → offer OpenAlex
    dossier.innerHTML=`<h2>${esc(m.t||id)}</h2><div class="dmeta">${m.y||''} · 이 논문은 상세 dossier 범위 밖입니다.</div>`+
      `<a class="cite" href="https://openalex.org/${id}" target="_blank">OpenAlex에서 열기 ↗</a>`;return;}
  const roles=d.role.map(r=>`<span class="role">${esc(r)}</span>`).join('');
  const refRow=(p)=>`<div class="ref" data-id="${p.id}"><span>${esc(trunc(p.t,52))}</span>`+
    `<span style="display:flex;gap:6px"><span class="y">${p.y||''}</span>`+
    `${p.rel?`<span class="rel ${p.rel}">${p.rel}</span>`:''}</span></div>`;
  dossier.innerHTML=
    `<div>${roles}</div>`+
    `<h2>${esc(m.t||id)}</h2>`+
    `<div class="dmeta">${esc((m.a||[]).join(', '))} ${m.y?'· '+m.y:''} · 피인용 ${(m.c||0).toLocaleString()} · `+
      `부모 ${d.n_parents} / 자식 ${d.n_children}</div>`+
    `<p class="narr">${linkCites(d.narrative)}</p>`+
    (d.parents.length?`<div class="lin"><div class="h">↑ 딛고 선 것 (부모)</div>${d.parents.map(refRow).join('')}</div>`:'')+
    (d.children.length?`<div class="lin"><div class="h">↓ 이어짐 (자식)</div>${d.children.map(refRow).join('')}</div>`:'')+
    `<a class="cite" href="https://openalex.org/${id}" target="_blank">OpenAlex ↗</a>`;
  dossier.querySelectorAll('.ref').forEach(r=>r.addEventListener('click',()=>nav(r.dataset.id)));
  dossier.querySelectorAll('.cite[data-id]').forEach(c=>c.addEventListener('click',()=>nav(c.dataset.id)));
}
function nav(id){ if(DOSS[id]){select(id); if(gmap[id])gmap[id].scrollIntoView({block:'nearest'});}
  else window.open('https://openalex.org/'+id,'_blank'); }
function linkCites(t){return esc(t||'').replace(/\[(W\d+)\]/g,(m,id)=>
  meta[id]?`<a class="cite" data-id="${id}" title="${esc(meta[id].t)}">[${id.slice(0,5)}…]</a>`:m);}
function trunc(s,n){s=s||'';return s.length>n?s.slice(0,n-1)+'…':s;}
function esc(s){return (s||'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}
// open with the main-path anchor paper
select('W2913773162' in DOSS ? 'W2913773162' : D.nodes[0].id);
</script>
"""
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(HTML.replace("__DATA__", payload))
print(f"wrote {OUT}: {len(nodes)} nodes, {len(DOSS)} dossiers")
