#!/usr/bin/env python3
"""Hierarchical micro-cluster map: themes laid out by similarity, sized by papers,
colored by era; inter-cluster citation flow as faint arrows. Click a cluster ->
its papers; click a paper -> its grounded dossier (where available) else OpenAlex.
The paper->micro-cluster zoom-out, drillable back down to paper narrative."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CV = json.load((ROOT / "data" / "viz" / "clusters_viz.json").open())
DOSS = json.load((ROOT / "data" / "viz" / "dossiers.json").open())
OUT = ROOT / "artifacts" / "cluster_map.html"

payload = json.dumps({"clusters": CV["clusters"], "links": CV["links"],
                      "dossiers": DOSS}, ensure_ascii=False)

HTML = r"""<title>연구 테마 지도 — micro-cluster에서 논문 서사까지</title>
<style>
  :root{--paper:#FBFAF7;--ink:#1B2530;--ink2:#5A6675;--muted:#8B96A3;--line:#E4E0D8;
    --panel:#F3F0EA;--panel-br:#E0DBD1;--spine:#C8792E;--edge:#B9A88F;--link:#3F7385;
    --chip:#EFEAE1;--chip-br:#DED7CB;--ext:#5E7A86;
    --c0:#F0DCC2;--c1:#E7B788;--c2:#D4924E;--c3:#B9702B;--c4:#8C4A1E;}
  @media (prefers-color-scheme:dark){:root{--paper:#0F151A;--ink:#E7EDF3;--ink2:#A9B6C2;
    --muted:#6E7C8A;--line:#232D36;--panel:#141C23;--panel-br:#27323C;--spine:#E0913F;
    --edge:#3A4650;--link:#79AABC;--chip:#18212A;--chip-br:#2A3540;--ext:#6FA0B0;
    --c0:#5A4526;--c1:#7A5628;--c2:#A56A2C;--c3:#C8843A;--c4:#E0A05A;}}
  :root[data-theme="light"]{--paper:#FBFAF7;--ink:#1B2530;--ink2:#5A6675;--muted:#8B96A3;
    --line:#E4E0D8;--panel:#F3F0EA;--panel-br:#E0DBD1;--spine:#C8792E;--edge:#B9A88F;--link:#3F7385;
    --chip:#EFEAE1;--chip-br:#DED7CB;--ext:#5E7A86;
    --c0:#F0DCC2;--c1:#E7B788;--c2:#D4924E;--c3:#B9702B;--c4:#8C4A1E;}
  :root[data-theme="dark"]{--paper:#0F151A;--ink:#E7EDF3;--ink2:#A9B6C2;--muted:#6E7C8A;
    --line:#232D36;--panel:#141C23;--panel-br:#27323C;--spine:#E0913F;--edge:#3A4650;--link:#79AABC;
    --chip:#18212A;--chip-br:#2A3540;--ext:#6FA0B0;
    --c0:#5A4526;--c1:#7A5628;--c2:#A56A2C;--c3:#C8843A;--c4:#E0A05A;}
  *{box-sizing:border-box}
  body{margin:0;background:var(--paper);color:var(--ink);
    font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;line-height:1.5}
  .wrap{max-width:1280px;margin:0 auto;padding:36px 22px 56px}
  .eyebrow{font-family:ui-monospace,Menlo,monospace;font-size:12px;letter-spacing:.14em;
    text-transform:uppercase;color:var(--ink2)}
  h1{font-size:clamp(23px,3.4vw,34px);line-height:1.09;letter-spacing:-.02em;margin:.3em 0 .26em;
    text-wrap:balance;font-weight:760}
  .lede{font-size:15.5px;color:var(--ink2);max-width:72ch;margin:0 0 12px}
  .toggle{display:inline-flex;border:1px solid var(--panel-br);border-radius:9px;overflow:hidden;margin:0 0 12px}
  .toggle button{font:inherit;font-size:13px;padding:7px 14px;border:0;background:var(--paper);
    color:var(--ink2);cursor:pointer;border-right:1px solid var(--panel-br)}
  .toggle button:last-child{border-right:0}
  .toggle button.on{background:var(--spine);color:#fff;font-weight:600}
  .axnote{font-family:ui-monospace,monospace;font-size:11px;fill:var(--muted)}
  .legend{display:flex;gap:16px;flex-wrap:wrap;font-size:12px;color:var(--ink2);align-items:center;margin-bottom:12px}
  .ramp{display:flex;align-items:center;gap:5px}
  .ramp i{width:16px;height:10px;border-radius:2px;display:inline-block}
  .layout{display:grid;grid-template-columns:1.5fr 1fr;gap:20px;align-items:start}
  @media (max-width:900px){.layout{grid-template-columns:1fr}}
  .canvas-wrap{border:1px solid var(--line);border-radius:12px;overflow:hidden}
  svg{display:block;width:100%;height:auto}
  .clab{font-size:10.5px;fill:var(--ink);pointer-events:none;font-weight:600}
  .cedge{stroke:var(--edge);fill:none;opacity:.16}
  .cnode{cursor:pointer;stroke:var(--paper);stroke-width:1.5;transition:cx .6s cubic-bezier(.4,0,.2,1),cy .6s cubic-bezier(.4,0,.2,1)}
  .cnode.sel{stroke:var(--ink);stroke-width:2.5}
  .cedge{transition:opacity .3s,d .6s cubic-bezier(.4,0,.2,1)}
  @media (prefers-reduced-motion:reduce){.cnode,.cedge{transition:none}}
  .panel{border:1px solid var(--panel-br);background:var(--panel);border-radius:12px;
    padding:18px 20px;position:sticky;top:16px;min-height:360px}
  .plabel{font-size:19px;font-weight:720;line-height:1.2;margin:.1em 0 .3em}
  .pmeta{font-family:ui-monospace,monospace;font-size:11.5px;color:var(--muted);margin-bottom:10px}
  .pdesc{font-size:14px;color:var(--ink);margin:0 0 14px}
  .ph{font-family:ui-monospace,monospace;font-size:11px;letter-spacing:.06em;color:var(--ink2);margin:12px 0 5px}
  .paper{font-size:12.5px;padding:5px 9px;border:1px solid var(--chip-br);background:var(--chip);
    border-radius:7px;cursor:pointer;margin-bottom:5px;display:flex;justify-content:space-between;gap:8px}
  .paper:hover{border-color:var(--spine)}
  .paper .y{font-family:ui-monospace,monospace;color:var(--muted);font-size:11px;flex:none}
  .paper.hasdoss{border-left:3px solid var(--spine)}
  .dossbox{margin-top:12px;border-top:1px dashed var(--panel-br);padding-top:12px}
  .dossbox h4{margin:.2em 0 .4em;font-size:14px}
  .narr{font-size:13.5px;line-height:1.6}
  .cite{color:var(--link);font-family:ui-monospace,monospace;font-size:.78em;vertical-align:.3em;
    text-decoration:none;cursor:pointer}
  .cite:hover{text-decoration:underline}
  .back{font-size:12px;color:var(--link);cursor:pointer;margin-bottom:8px;display:inline-block}
  .empty{color:var(--muted);font-size:14px}
  .foot{margin-top:20px;font-size:12px;color:var(--muted);max-width:82ch;border-top:1px solid var(--line);padding-top:14px}
  :focus-visible{outline:2px solid var(--spine);outline-offset:2px}
</style>
<div class="wrap">
  <div class="eyebrow">KRISS 화학·측정 코퍼스 · Theme map (paper → micro-cluster)</div>
  <h1>테마에서 논문 서사까지, 한 화면에서 줌인</h1>
  <p class="lede">__NPAPERS__편을 <b>__NCLUSTERS__개 micro-cluster</b>로 묶은 주제 지도. 위치 = 주제 유사도,
  크기 = 논문 수, 색 = 중앙 연도. 얇은 화살표 = 클러스터 간 인용 흐름(과거→현재). 클러스터를
  클릭하면 소속 논문이, 논문을 클릭하면 그 논문의 <b>근거 기반 서사</b>가 열립니다.</p>
  <div class="toggle" id="toggle" role="tablist">
    <button data-mode="thematic" class="on">주제 유사도</button>
    <button data-mode="timeline">시간축 (X=연도)</button>
    <button data-mode="impact">임팩트 (Y=피인용)</button>
  </div>
  <div class="legend">
    <span class="ramp">연도 <i style="background:var(--c0)"></i><i style="background:var(--c1)"></i><i style="background:var(--c2)"></i><i style="background:var(--c3)"></i><i style="background:var(--c4)"></i> __Y0__→__Y1__</span>
    <span>원 크기 = 논문 수 · 화살표 = 인용 흐름</span>
  </div>
  <div class="layout">
    <div class="canvas-wrap"><svg id="viz"></svg></div>
    <div class="panel" id="panel"><p class="empty">← 클러스터를 클릭하세요. 왼쪽 지도의 각 원이 하나의 연구 테마입니다.</p></div>
  </div>
  <p class="foot">클러스터 = bge-m3 임베딩 k-means(__NCLUSTERS__), 라벨은 각 클러스터 대표 논문에 근거해 생성.
  화살표 = 클러스터 간 실제 인용(각 클러스터 상위 흐름만). 논문 클릭 시 OpenAlex 원문 정보로 연결
  (근거 기반 서사는 웹 UI에서 온디맨드 생성). 테마→논문→서사의 계층 줌.</p>
</div>
<script>
const D=__DATA__; const NS='http://www.w3.org/2000/svg';
const svg=document.getElementById('viz'), panel=document.getElementById('panel');
const CL=D.clusters, DOSS=D.dossiers;
const cById={}; CL.forEach(c=>cById[c.c]=c);
const W=760,H=560,pad=56;
const X=v=>pad+v*(W-2*pad), Y=v=>pad+v*(H-2*pad);
const smax=Math.max(...CL.map(c=>c.size)), rOf=s=>10+Math.sqrt(s/smax)*30;
const yMin=Math.min(...CL.map(c=>c.median_year)), yMax=Math.max(...CL.map(c=>c.median_year));
const ccMax=Math.max(...CL.map(c=>c.tot_cc||1));
const RAMP=['--c0','--c1','--c2','--c3','--c4'];
const colOf=y=>`var(${RAMP[Math.min(RAMP.length-1,Math.floor((y-yMin)/(yMax-yMin+.001)*RAMP.length))]})`;

// ---- three layouts: normalized (nx,ny) in [0,1] per cluster ----
function norm(vals){const lo=Math.min(...vals),hi=Math.max(...vals);return v=>(v-lo)/(hi-lo+1e-9);}
const nYear=norm(CL.map(c=>c.median_year));
const nCC=norm(CL.map(c=>Math.log(1+(c.tot_cc||0))));
const nMy=norm(CL.map(c=>c.y));
function computeLayout(mode){
  const P={};
  if(mode==='thematic'){CL.forEach(c=>P[c.c]=[c.x,c.y]);}
  else if(mode==='timeline'){CL.forEach(c=>P[c.c]=[nYear(c.median_year),nMy(c.y)]);}
  else {CL.forEach(c=>P[c.c]=[nYear(c.median_year),1-nCC(Math.log(1+(c.tot_cc||0)))]);}
  // overlap resolution in pixel space
  const keys=CL.map(c=>c.c);
  for(let it=0;it<60;it++){
    for(let a=0;a<keys.length;a++)for(let b=a+1;b<keys.length;b++){
      const A=P[keys[a]],B=P[keys[b]];
      const ax=X(A[0]),ay=Y(A[1]),bx=X(B[0]),by=Y(B[1]);
      const dx=ax-bx,dy=ay-by,dist=Math.hypot(dx,dy)||1;
      const need=rOf(cById[keys[a]].size)+rOf(cById[keys[b]].size)+6;
      if(dist<need){const push=(need-dist)/2/dist;
        A[0]+=dx*push/(W-2*pad);A[1]+=dy*push/(H-2*pad);
        B[0]-=dx*push/(W-2*pad);B[1]-=dy*push/(H-2*pad);
        A[0]=Math.max(0,Math.min(1,A[0]));A[1]=Math.max(0,Math.min(1,A[1]));
        B[0]=Math.max(0,Math.min(1,B[0]));B[1]=Math.max(0,Math.min(1,B[1]));}
    }
  }
  return P;
}
let POS=computeLayout('thematic'), MODE='thematic';
const px=c=>X(POS[c][0]), py=c=>Y(POS[c][1]);

svg.setAttribute('viewBox',`0 0 ${W} ${H}`);svg.setAttribute('role','img');
svg.setAttribute('aria-label','연구 테마 micro-cluster 지도');
// arrowhead
const defs=document.createElementNS(NS,'defs');
defs.innerHTML=`<marker id="a" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="var(--edge)"/></marker>`;
svg.appendChild(defs);
// axis layer (labels for timeline/impact)
const axis=document.createElementNS(NS,'g');svg.appendChild(axis);
// edges
const edgeEls=[];
D.links.forEach(L=>{
  if(!cById[L.s]||!cById[L.t])return;
  const p=document.createElementNS(NS,'path');
  p.setAttribute('class','cedge');p.setAttribute('marker-end','url(#a)');
  p.dataset.s=L.s;p.dataset.t=L.t;svg.appendChild(p);edgeEls.push(p);
});
// nodes
const nodeEls={}, labelEls={};
CL.forEach(c=>{
  const g=document.createElementNS(NS,'g');
  const ci=document.createElementNS(NS,'circle');
  ci.setAttribute('r',rOf(c.size));
  ci.setAttribute('fill',colOf(c.median_year));ci.setAttribute('class','cnode');
  ci.setAttribute('tabindex','0');
  ci.addEventListener('click',()=>selectCluster(c.c));
  ci.addEventListener('keydown',e=>{if(e.key==='Enter')selectCluster(c.c);});
  ci.addEventListener('mouseenter',()=>hi(c.c,true));
  ci.addEventListener('mouseleave',()=>hi(c.c,false));
  g.appendChild(ci);nodeEls[c.c]=ci;
  if(c.size>=230){
    const t=document.createElementNS(NS,'text');
    t.setAttribute('text-anchor','middle');t.setAttribute('class','clab');
    t.textContent=(c.label||'').slice(0,16);g.appendChild(t);labelEls[c.c]=t;
  }
  svg.appendChild(g);
});
function positionAll(){
  edgeEls.forEach(e=>{const s=+e.dataset.s,t=+e.dataset.t;
    const x0=px(s),y0=py(s),x1=px(t),y1=py(t),mx=(x0+x1)/2,my=(y0+y1)/2-18;
    e.setAttribute('d',`M${x0},${y0} Q${mx},${my} ${x1},${y1}`);});
  CL.forEach(c=>{const ci=nodeEls[c.c];ci.setAttribute('cx',px(c.c));ci.setAttribute('cy',py(c.c));
    const t=labelEls[c.c];if(t){t.setAttribute('x',px(c.c));t.setAttribute('y',py(c.c)+rOf(c.size)+11);}});
  drawAxis();
}
function drawAxis(){
  axis.innerHTML='';
  if(MODE==='thematic')return;
  // X = year for timeline & impact
  const xlab=document.createElementNS(NS,'text');
  xlab.setAttribute('x',W/2);xlab.setAttribute('y',H-14);xlab.setAttribute('text-anchor','middle');
  xlab.setAttribute('class','axnote');xlab.textContent='← 과거    발표 연도 (중앙)    현재 →';axis.appendChild(xlab);
  if(MODE==='impact'){
    const yl=document.createElementNS(NS,'text');
    yl.setAttribute('transform',`translate(16,${H/2}) rotate(-90)`);yl.setAttribute('text-anchor','middle');
    yl.setAttribute('class','axnote');yl.textContent='↑ 총 피인용 (임팩트)';axis.appendChild(yl);
  }
}
function hi(c,on){edgeEls.forEach(e=>{const rel=(e.dataset.s==c||e.dataset.t==c);
  e.style.opacity=on?(rel?0.7:0.05):0.16;});}
// layout toggle
document.getElementById('toggle').addEventListener('click',ev=>{
  const b=ev.target.closest('button');if(!b)return;
  document.querySelectorAll('#toggle button').forEach(x=>x.classList.remove('on'));
  b.classList.add('on');MODE=b.dataset.mode;POS=computeLayout(MODE);positionAll();
});
positionAll();

function selectCluster(c){
  Object.values(nodeEls).forEach(n=>n.classList.remove('sel'));
  nodeEls[c].classList.add('sel');
  const cl=cById[c];
  panel.innerHTML=
    `<div class="plabel">${esc(cl.label)}</div>`+
    `<div class="pmeta">논문 ${cl.size}편 · 중앙 ${cl.median_year}년 · 핵심어 ${esc((cl.terms||[]).slice(0,4).join(', '))}</div>`+
    `<p class="pdesc">${esc(cl.desc||'')}</p>`+
    `<div class="ph">대표 논문 (클릭 → 서사/원문)</div>`+
    cl.top.map(p=>{const has=DOSS[p.id]?'hasdoss':'';
      return `<div class="paper ${has}" data-id="${p.id}"><span>${has?'★ ':''}${esc(trunc(p.t,54))}</span>`+
        `<span class="y">${p.y||''}</span></div>`;}).join('');
  panel.querySelectorAll('.paper').forEach(el=>el.addEventListener('click',()=>selectPaper(el.dataset.id,c)));
}
function selectPaper(id,fromC){
  const d=DOSS[id];
  if(!d){window.open('https://openalex.org/'+id,'_blank');return;}
  const meta=paperMeta(id);
  panel.innerHTML=
    `<span class="back" id="bk">← 클러스터로</span>`+
    `<div class="plabel" style="font-size:16px">${esc(meta.t)}</div>`+
    `<div class="pmeta">${esc((meta.a||[]).join(', '))} ${meta.y?'· '+meta.y:''} · 부모 ${d.n_parents}/자식 ${d.n_children}</div>`+
    `<div class="dossbox"><div class="narr">${linkCites(d.narrative)}</div>`+
    (d.parents.length?`<div class="ph">↑ 딛고 선 것</div>`+d.parents.map(refRow).join(''):'')+
    (d.children.length?`<div class="ph">↓ 이어짐</div>`+d.children.map(refRow).join(''):'')+
    `</div><a class="cite" href="https://openalex.org/${id}" target="_blank">OpenAlex ↗</a>`;
  document.getElementById('bk').addEventListener('click',()=>selectCluster(fromC));
  panel.querySelectorAll('.paper[data-id]').forEach(el=>el.addEventListener('click',()=>selectPaper(el.dataset.id,fromC)));
  panel.querySelectorAll('.cite[data-id]').forEach(el=>el.addEventListener('click',()=>{
    if(DOSS[el.dataset.id])selectPaper(el.dataset.id,fromC);else window.open('https://openalex.org/'+el.dataset.id,'_blank');}));
}
function refRow(p){const has=DOSS[p.id]?'hasdoss':'';
  return `<div class="paper ${has}" data-id="${p.id}"><span>${has?'★ ':''}${esc(trunc(p.t,50))}</span><span class="y">${p.y||''}</span></div>`;}
function paperMeta(id){
  for(const w in DOSS){for(const p of DOSS[w].parents.concat(DOSS[w].children)){if(p.id===id)return{t:p.t,y:p.y,a:[]};}}
  // it's a dossier focal paper — find in clusters' top
  for(const c of CL){for(const p of c.top){if(p.id===id)return{t:p.t,y:p.y,a:[]};}}
  return{t:id,y:'',a:[]};
}
function linkCites(t){return esc(t||'').replace(/\[(W\d+)\]/g,(m,id)=>
  `<a class="cite" data-id="${id}">[${id.slice(0,5)}…]</a>`);}
function trunc(s,n){s=s||'';return s.length>n?s.slice(0,n-1)+'…':s;}
function esc(s){return (s||'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}
</script>
"""
OUT.parent.mkdir(parents=True, exist_ok=True)
_cl = CV["clusters"]
_years = [c["median_year"] for c in _cl if c.get("median_year")]
OUT.write_text(
    HTML.replace("__DATA__", payload)
    .replace("__NPAPERS__", f"{sum(c.get('size', 0) for c in _cl):,}")
    .replace("__NCLUSTERS__", str(len(_cl)))
    .replace("__Y0__", str(min(_years)))
    .replace("__Y1__", str(max(_years)))
)
print(f"wrote {OUT}: {len(CV['clusters'])} clusters, {len(CV['links'])} flows")
