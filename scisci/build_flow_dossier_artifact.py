#!/usr/bin/env python3
"""Render a reviewed abstract and citation-structure dossier for each KRISS focus paper."""
import json
import html
from pathlib import Path

try:
    from scisci.artifact_html import write_artifact
except ModuleNotFoundError:  # direct: python scisci/build_flow_dossier_artifact.py
    from artifact_html import write_artifact

ROOT = Path(__file__).resolve().parent.parent
FLOW = json.load((ROOT / "data" / "viz" / "disruption_flow.json").open())
DOSS = json.load((ROOT / "data" / "viz" / "dossiers.json").open())
CONTENT = json.load((ROOT / "data" / "viz" / "kriss_focus_content.json").open())
OUT = ROOT / "artifacts" / "flow_dossier.html"

flow_ids = {node["id"] for node in FLOW["nodes"]}
if CONTENT["scope"]["query"] != FLOW.get("query"):
    raise SystemExit("focus content query does not match the flow graph")
if set(CONTENT["papers"]) != flow_ids or set(DOSS) != flow_ids:
    raise SystemExit("focus content and dossier IDs do not exactly match the flow graph")
if CONTENT["scope"].get("source_support_review") != "PASS":
    raise SystemExit("focus content is not source-support reviewed")

# meta map for [W] chip resolution: flow nodes + all dossier parents/children
meta = {}
for n in FLOW["nodes"]:
    meta[n["id"]] = {"t": n["title"], "y": n["year"], "a": n["authors"], "c": n["cited"],
                     "kriss": n.get("kriss", False), "source_set": n.get("source_set")}
for w, d in DOSS.items():
    for p in d["parents"] + d["children"]:
        meta.setdefault(p["id"], {"t": p["t"], "y": p.get("y"), "a": [], "c": p.get("c", 0)})

nodes = [{"id": n["id"], "t": n["title"], "y": n["year"], "c": n["cited"],
          "main": n["main"], "seed": n["seed"], "kriss": n.get("kriss", False),
          "source_set": n.get("source_set")} for n in FLOW["nodes"]]
edges = [{"s": e["source"], "d": e["target"], "m": e.get("main", False)} for e in FLOW["edges"]]
dossiers = {paper_id: {key: value for key, value in dossier.items()
                       if key != "narrative_mode"}
            for paper_id, dossier in DOSS.items()}
payload = json.dumps({"nodes": nodes, "edges": edges, "dossiers": dossiers, "meta": meta,
                      "content": CONTENT["papers"], "content_scope": CONTENT["scope"]},
                     ensure_ascii=False)
stats = {"papers": len(nodes), "edges": len(edges)}

HTML = r"""<title>중량법 표준가스 — 논문별 근거와 인용 관계</title>
<style>
  :root{--paper:#FBFAF7;--ink:#1B2530;--ink2:#5A6675;--muted:#8B96A3;--line:#E4E0D8;
    --panel:#F3F0EA;--panel-br:#E0DBD1;--spine:#C8792E;--spine-soft:#E7B788;--node-off:#9AA6B2;--kriss:#2F7183;
    --grid:#EDE9E1;--link:#3F7385;--ext:#5E7A86;--dispute:#C0453B;--chip:#EFEAE1;--chip-br:#DED7CB;}
  @media (prefers-color-scheme:dark){:root{--paper:#0F151A;--ink:#E7EDF3;--ink2:#A9B6C2;
    --muted:#6E7C8A;--line:#232D36;--panel:#141C23;--panel-br:#27323C;--spine:#E0913F;--kriss:#75AEC0;
    --spine-soft:#7A5628;--node-off:#5A6B78;--grid:#1A222A;--link:#79AABC;--ext:#6FA0B0;
    --dispute:#D66A60;--chip:#18212A;--chip-br:#2A3540;}}
  :root[data-theme="light"]{--paper:#FBFAF7;--ink:#1B2530;--ink2:#5A6675;--muted:#8B96A3;--line:#E4E0D8;
    --panel:#F3F0EA;--panel-br:#E0DBD1;--spine:#C8792E;--spine-soft:#E7B788;--node-off:#9AA6B2;--kriss:#2F7183;
    --grid:#EDE9E1;--link:#3F7385;--ext:#5E7A86;--dispute:#C0453B;--chip:#EFEAE1;--chip-br:#DED7CB;}
  :root[data-theme="dark"]{--paper:#0F151A;--ink:#E7EDF3;--ink2:#A9B6C2;--muted:#6E7C8A;--line:#232D36;
    --panel:#141C23;--panel-br:#27323C;--spine:#E0913F;--spine-soft:#7A5628;--node-off:#5A6B78;--kriss:#75AEC0;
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
  .reviewline{font:11.5px ui-monospace,Menlo,monospace;color:var(--muted);margin:-8px 0 18px}
  .layout{display:grid;grid-template-columns:1.35fr 1fr;gap:20px;align-items:start}
  @media (max-width:900px){.layout{grid-template-columns:1fr}}
  .canvas-wrap{border:1px solid var(--line);border-radius:12px;overflow-x:auto}
  svg{display:block}
  .yr{font-family:ui-monospace,monospace;font-size:11px;fill:var(--muted)}
  .edge{fill:none;stroke:var(--node-off);opacity:.26;stroke-width:1}
  .edge.spine{stroke:var(--spine);opacity:.9;stroke-width:2.4}
  .node{cursor:pointer}
  .node circle{stroke:var(--paper);stroke-width:1.5}
  .node.main circle{stroke:var(--spine);stroke-width:3}
  .node.seed circle{stroke-dasharray:3 2}
  .node.sel circle{stroke:var(--ink);stroke-width:2.5}
  .dossier{border:1px solid var(--panel-br);background:var(--panel);border-radius:12px;
    padding:18px 20px;position:sticky;top:16px;min-height:340px}
  .role{display:inline-block;font-family:ui-monospace,monospace;font-size:10.5px;letter-spacing:.08em;
    text-transform:uppercase;color:var(--spine);border:1px solid var(--spine);border-radius:20px;
    padding:2px 9px;margin:0 6px 6px 0}
  .dossier h2{font-size:18px;line-height:1.25;margin:.4em 0 .2em}
  .dmeta{font-size:12.5px;color:var(--muted);font-variant-numeric:tabular-nums;margin-bottom:12px}
  .content-label{font-size:15px;font-weight:700;color:var(--ink);margin:0 0 5px}
  .narr{font-size:14.5px;margin:0 0 16px;line-height:1.62}
  .scope{font-size:12px;color:var(--muted);margin:-6px 0 14px}
  .struct{font-size:12.5px;color:var(--ink2);margin:0 0 14px;border-left:2px solid var(--spine);padding-left:10px}
  details.abstract{margin:0 0 16px;border-top:1px solid var(--panel-br);border-bottom:1px solid var(--panel-br);padding:8px 0}
  details.abstract summary{cursor:pointer;font-size:12px;color:var(--link)}
  details.abstract p{font-size:12.5px;color:var(--ink2);line-height:1.55;margin:8px 0 4px}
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
  <div class="eyebrow">질문으로 추린 문헌 · 논문별 근거 검토</div>
  <h1>논문의 내용과 직접 인용 관계를 함께 확인합니다</h1>
  <p class="lede"><b>“__QUERY__”</b> 질문으로 추린 문헌 중 하나를 선택하면,
  오른쪽에 제목·초록을 검토한 한국어 요약과 적용 범위, OpenAlex 초록, 이 논문이 인용한 문헌과 이 논문을 인용한 문헌이
  차례로 열립니다. 내용 요약과 인용 구조를 나누어 보여주며, 인용 관계만으로 과학적 기여를 추정하지 않습니다.</p>
  <p class="reviewline">출처 지지 범위 검토 완료 · 분야 전문가 검토 전</p>
  <div class="layout">
    <div class="canvas-wrap"><svg id="viz"></svg></div>
    <div class="dossier" id="dossier"><p class="empty">← 논문을 선택하면 검토 요약과 인용 구조가 표시됩니다.</p></div>
  </div>
  <p class="foot">범위: 질문으로 추린 문헌 __NPAPERS__편과 코퍼스 내부 직접 인용 __NEDGES__건입니다.
  내용 요약은 제목·초록의 지지 범위를 검토했고, 연결은 관측된 직접 인용만 사용했습니다. 선행 문헌은 해당 논문이 인용한
  문헌 집합 내부 논문, 후속 문헌은 해당 논문을 인용한 논문입니다. 목록은 다른 논문에 인용된 횟수 기준 각 5편까지
  표시하며 전체 수는 별도로 보존합니다. 측정·화학 분야 전문가 검토는 아직 수행하지 않았고, 인용 관계는
  영향력·계승·인과 또는 내용상 동의를 뜻하지 않습니다.</p>
</div>
<script>
const D=__DATA__; const NS='http://www.w3.org/2000/svg';
const svg=document.getElementById('viz'), dossier=document.getElementById('dossier');
const meta=D.meta, DOSS=D.dossiers, id2n=new Map(D.nodes.map(n=>[n.id,n]));

// ---- layout (X=year, barycentric Y) ----
const years=D.nodes.map(n=>n.y), yMin=Math.min(...years), yMax=Math.max(...years), yearSpan=Math.max(1,yMax-yMin);
const W=Math.max(560,(yMax-yMin)*26+120), H=560, padL=54,padR=54,padT=30,padB=42;
const xOf=y=>padL+(y-yMin)/yearSpan*(W-padL-padR);
const cmax=Math.max(1,...D.nodes.map(n=>n.c)); const rOf=c=>4.5+Math.sqrt(c/cmax)*17;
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
svg.setAttribute('role','img');svg.setAttribute('aria-label','중량법 표준가스 질문으로 추린 문헌; 노드를 선택하면 초록 검토 요약과 직접 인용 관계 표시');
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
  const g=document.createElementNS(NS,'g');g.setAttribute('class','node'+(n.main?' main':'')+(n.seed?' seed':''));g.setAttribute('tabindex','0');
  g.setAttribute('transform',`translate(${n._x},${n._y})`);
  const c=document.createElementNS(NS,'circle');c.setAttribute('r',rOf(n.c));
  c.setAttribute('fill',n.kriss?'var(--kriss)':'var(--node-off)');
  g.appendChild(c);
  g.addEventListener('click',()=>select(n.id));
  g.addEventListener('keydown',ev=>{if(ev.key==='Enter')select(n.id);});
  svg.appendChild(g);gmap[n.id]=g;});

function select(id){
  Object.values(gmap).forEach(g=>g.classList.remove('sel'));
  if(gmap[id])gmap[id].classList.add('sel');
  const d=DOSS[id], m=meta[id]||{}, c=D.content[id];
  if(!d){ // paper outside dossier set → offer OpenAlex
    dossier.innerHTML=`<h2>${esc(m.t||id)}</h2><div class="dmeta">${m.y||''} · 이 논문은 상세 검토 범위 밖입니다.</div>`+
      `<a class="cite" href="https://openalex.org/${id}" target="_blank">OpenAlex에서 열기 ↗</a>`;return;}
  const roles=[d.kriss?'KRISS 연구자 시드':'배경 문헌','출처 지지 범위 검토 완료',...(d.role||[])]
    .map(r=>`<span class="role">${esc(r)}</span>`).join('');
  const refRow=(p)=>`<div class="ref" data-id="${p.id}"><span>${esc(trunc(p.t,52))}</span>`+
    `<span style="display:flex;gap:6px"><span class="y">${p.y||''}</span>`+
    `${p.rel?`<span class="rel ${p.rel}">${p.rel}</span>`:''}</span></div>`;
  dossier.innerHTML=
    `<div>${roles}</div>`+
    `<h2>${esc(m.t||id)}</h2>`+
    `<div class="dmeta">${esc((m.a||[]).join(', '))} ${m.y?'· '+m.y:''} · 인용된 횟수 ${(m.c||0).toLocaleString()} · `+
      `선행 ${d.n_parents} / 후속 ${d.n_children}</div>`+
    `<p class="content-label">${esc(c.label)}</p><p class="narr">${esc(c.summary)}</p>`+
    `<p class="scope">범위: ${esc(c.scope_note)}</p>`+
    `<p class="struct">인용 구조: ${linkCites(d.narrative)}</p>`+
    (d.abstract?`<details class="abstract"><summary>OpenAlex 초록 보기</summary><p>${esc(d.abstract)}</p></details>`:'')+
    (d.parents.length?`<div class="lin"><div class="h">↑ 이 논문이 인용한 문헌 (상위 표시)</div>${d.parents.map(refRow).join('')}</div>`:'')+
    (d.children.length?`<div class="lin"><div class="h">↓ 이 논문을 인용한 문헌 (상위 표시)</div>${d.children.map(refRow).join('')}</div>`:'')+
    `<a class="cite" href="https://openalex.org/${id}" target="_blank">OpenAlex 레코드 ↗</a>`;
  dossier.querySelectorAll('.ref').forEach(r=>r.addEventListener('click',()=>nav(r.dataset.id)));
  dossier.querySelectorAll('.cite[data-id]').forEach(c=>c.addEventListener('click',()=>nav(c.dataset.id)));
}
function nav(id){ if(DOSS[id]){select(id); if(gmap[id])gmap[id].scrollIntoView({block:'nearest'});}
  else window.open('https://openalex.org/'+id,'_blank'); }
function linkCites(t){return esc(t||'').replace(/\[(W\d+)\]/g,(m,id)=>
  meta[id]?`<a class="cite" data-id="${id}" title="${esc(meta[id].t)}">[${id.slice(0,5)}…]</a>`:m);}
function trunc(s,n){s=s||'';return s.length>n?s.slice(0,n-1)+'…':s;}
function esc(s){return (s||'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}
// Open with a current main-path anchor, never a stale domain-specific ID.
select((D.nodes.find(n=>n.main)||D.nodes[0]).id);
</script>
"""
OUT.parent.mkdir(parents=True, exist_ok=True)
fragment = (HTML.replace("__DATA__", payload)
            .replace("__QUERY__", html.escape(FLOW.get("query", "")))
            .replace("__NPAPERS__", str(stats["papers"]))
            .replace("__NEDGES__", str(stats["edges"])))
write_artifact(OUT, fragment)
print(f"wrote {OUT}: {len(nodes)} nodes, {len(DOSS)} dossiers")
