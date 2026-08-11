#!/usr/bin/env python3
"""Temporal alluvial artifact: period-specific clusters linked by observed
cross-period citations. Ribbons encode citation counts, not theme identity or
causal transformation. Hover highlights connected clusters; click opens papers."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_dossiers = json.load((ROOT / "data" / "viz" / "dossiers.json").open())
OUT = ROOT / "artifacts" / "theme_alluvial.html"

# two Leiden resolutions: coarse (fewer, broader themes) & detailed (more, finer)
VIEWS = {}
for key, fn in [("coarse", "alluvial_res05.json"), ("detailed", "alluvial_res10.json")]:
    p = ROOT / "data" / "viz" / fn
    if p.exists():
        d = json.load(p.open())
        VIEWS[key] = {"periods": d["period_labels"], "nodes": d["nodes"], "links": d["links"]}
PERIODS0 = next(iter(VIEWS.values()))["periods"]
_view_ids = {p["id"] for view in VIEWS.values() for n in view["nodes"] for p in n.get("top", [])}
DOSS = {wid: d for wid, d in _dossiers.items() if wid in _view_ids}
payload = json.dumps({"views": VIEWS, "dossiers": DOSS}, ensure_ascii=False)

HTML = r"""<title>연구 테마의 인용 연결 — 시기별 클러스터 alluvial</title>
<style>
  :root{--paper:#FBFAF7;--ink:#1B2530;--ink2:#5A6675;--muted:#8B96A3;--line:#E4E0D8;
    --panel:#F3F0EA;--panel-br:#E0DBD1;--spine:#C8792E;--ribbon:#C8926A;--link:#3F7385;
    --chip:#EFEAE1;--chip-br:#DED7CB;
    --c0:#E7B788;--c1:#D4924E;--c2:#C8792E;--c3:#B9702B;--c4:#8C4A1E;}
  @media (prefers-color-scheme:dark){:root{--paper:#0F151A;--ink:#E7EDF3;--ink2:#A9B6C2;
    --muted:#6E7C8A;--line:#232D36;--panel:#141C23;--panel-br:#27323C;--spine:#E0913F;
    --ribbon:#7A5A3A;--link:#79AABC;--chip:#18212A;--chip-br:#2A3540;
    --c0:#7A5628;--c1:#A56A2C;--c2:#C8843A;--c3:#D89A4E;--c4:#E7B172;}}
  :root[data-theme="light"]{--paper:#FBFAF7;--ink:#1B2530;--ink2:#5A6675;--muted:#8B96A3;--line:#E4E0D8;
    --panel:#F3F0EA;--panel-br:#E0DBD1;--spine:#C8792E;--ribbon:#C8926A;--link:#3F7385;--chip:#EFEAE1;--chip-br:#DED7CB;
    --c0:#E7B788;--c1:#D4924E;--c2:#C8792E;--c3:#B9702B;--c4:#8C4A1E;}
  :root[data-theme="dark"]{--paper:#0F151A;--ink:#E7EDF3;--ink2:#A9B6C2;--muted:#6E7C8A;--line:#232D36;
    --panel:#141C23;--panel-br:#27323C;--spine:#E0913F;--ribbon:#7A5A3A;--link:#79AABC;--chip:#18212A;--chip-br:#2A3540;
    --c0:#7A5628;--c1:#A56A2C;--c2:#C8843A;--c3:#D89A4E;--c4:#E7B172;}
  *{box-sizing:border-box}
  body{margin:0;background:var(--paper);color:var(--ink);
    font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;line-height:1.5}
  .wrap{max-width:1280px;margin:0 auto;padding:36px 22px 56px}
  .eyebrow{font-family:ui-monospace,Menlo,monospace;font-size:12px;letter-spacing:.14em;
    text-transform:uppercase;color:var(--ink2)}
  h1{font-size:clamp(23px,3.4vw,34px);line-height:1.09;letter-spacing:-.02em;margin:.3em 0 .26em;
    text-wrap:balance;font-weight:760}
  .lede{font-size:15.5px;color:var(--ink2);max-width:74ch;margin:0 0 12px}
  .toggle{display:inline-flex;border:1px solid var(--panel-br);border-radius:9px;overflow:hidden;margin:0 0 14px}
  .toggle button{font:inherit;font-size:13px;padding:7px 14px;border:0;background:var(--paper);
    color:var(--ink2);cursor:pointer;border-right:1px solid var(--panel-br)}
  .toggle button:last-child{border-right:0}
  .toggle button.on{background:var(--spine);color:#fff;font-weight:600}
  .layout{display:grid;grid-template-columns:1.6fr 1fr;gap:18px;align-items:start}
  @media (max-width:900px){.layout{grid-template-columns:1fr}}
  .canvas-wrap{border:1px solid var(--line);border-radius:12px;overflow:hidden}
  svg{display:block;width:100%;height:auto}
  .plabel{font-family:ui-monospace,monospace;font-size:12px;fill:var(--ink2);font-weight:600}
  .ribbon{fill:var(--ribbon);opacity:.28;stroke:none}
  .nodeR{cursor:pointer;stroke:var(--paper);stroke-width:1}
  .nodeR.sel{stroke:var(--ink);stroke-width:2}
  .nlab{font-size:10px;fill:var(--ink);pointer-events:none}
  .dim{opacity:.08}
  .hlR{opacity:.72}
  .panel{border:1px solid var(--panel-br);background:var(--panel);border-radius:12px;
    padding:18px 20px;position:sticky;top:16px;min-height:360px}
  .plab{font-size:18px;font-weight:720;line-height:1.2;margin:.1em 0 .3em}
  .pmeta{font-family:ui-monospace,monospace;font-size:11.5px;color:var(--muted);margin-bottom:10px}
  .ph{font-family:ui-monospace,monospace;font-size:11px;letter-spacing:.06em;color:var(--ink2);margin:12px 0 5px}
  .lifespan{font-size:13px;color:var(--ink);background:var(--chip);border:1px solid var(--chip-br);
    border-radius:8px;padding:8px 11px;margin:6px 0 4px}
  .paper{font-size:12.5px;padding:5px 9px;border:1px solid var(--chip-br);background:var(--chip);
    border-radius:7px;cursor:pointer;margin-bottom:5px;display:flex;justify-content:space-between;gap:8px}
  .paper:hover{border-color:var(--spine)}.paper.hasdoss{border-left:3px solid var(--spine)}
  .paper .y{font-family:ui-monospace,monospace;color:var(--muted);font-size:11px;flex:none}
  .narr{font-size:13.5px;line-height:1.6}
  .cite{color:var(--link);font-family:ui-monospace,monospace;font-size:.78em;vertical-align:.3em;text-decoration:none;cursor:pointer}
  .back{font-size:12px;color:var(--link);cursor:pointer;margin-bottom:8px;display:inline-block}
  .empty{color:var(--muted);font-size:14px}
  .foot{margin-top:20px;font-size:12px;color:var(--muted);max-width:84ch;border-top:1px solid var(--line);padding-top:14px}
  :focus-visible{outline:2px solid var(--spine);outline-offset:2px}
</style>
<div class="wrap">
  <div class="eyebrow">KRISS 7,970편 + 배경 문헌 10,882편 · Citation lineage</div>
  <h1>시기별 연구 테마는 인용으로 어떻게 연결되는가</h1>
  <p class="lede">혼합 코퍼스를 시기마다 독립적으로 클러스터링하고, <b>인용 연결</b>(후속 시기 논문이 이전 시기
  논문을 인용)로 이은 alluvial입니다. 리본은 시기별 클러스터 사이의 연결 강도이며, 한 테마가 다른 테마로
  변했다는 동일성이나 인과를 뜻하지 않습니다. 테마에
  마우스를 올리면 연결된 클러스터가 시기를 가로질러 켜지고, 클릭하면 대표 논문으로 내려갑니다.</p>
  <div class="toggle" id="toggle" role="tablist">
    <button data-view="coarse" class="on">굵직하게 (해상도↓)</button>
    <button data-view="detailed">세밀하게 (해상도↑)</button>
  </div>
  <div class="layout">
    <div class="canvas-wrap"><svg id="viz"></svg></div>
    <div class="panel" id="panel"><p class="empty">← 테마 블록을 클릭하세요. 세로 크기 = 논문 수, 리본 = 인용 연결.</p></div>
  </div>
  <p class="foot">시기별 클러스터링 = BC(서지결합)+bge-m3 임베딩 융합특징 k-NN 그래프에 <b>Leiden</b>
  커뮤니티 검출 — 클러스터 수를 데이터가 결정. 토글로 해상도(굵직/세밀) 전환. 리본 = 후속 시기 테마가
  직전 시기 테마를 인용한 연결. 세로 크기 = 논문 수, 리본 폭 = 인용 수. 라벨은 대표 논문을 입력으로
  LLM이 생성한 탐색용 명칭입니다. 논문 클릭 시 OpenAlex 레코드로 연결합니다.</p>
</div>
<script>
const D=__DATA__; const NS='http://www.w3.org/2000/svg';
const svg=document.getElementById('viz'),panel=document.getElementById('panel');
const DOSS=D.dossiers;
const W=980,H=600,padT=40,padB=20,colW=150,gap=8;
// module state, set per render
let NODES,LINKS,PL,nP,byKey,inL,outL,ribEls,nodeEls;

function render(viewKey){
  const V=D.views[viewKey];
  NODES=V.nodes;LINKS=V.links;PL=V.periods;nP=PL.length;
  byKey={};NODES.forEach(n=>byKey[n.key]=n);
  const colX=p=>40+p*((W-80-colW)/(nP-1));
  const colSum={},colN={};
  NODES.forEach(n=>{colSum[n.period]=(colSum[n.period]||0)+n.size;colN[n.period]=(colN[n.period]||0)+1;});
  const maxCol=Math.max(...Object.values(colSum)),maxN=Math.max(...Object.values(colN));
  const unit=(H-padT-padB-(maxN-1)*gap)/maxCol;
  const byPeriod={};for(let p=0;p<nP;p++)byPeriod[p]=NODES.filter(n=>n.period===p).sort((a,b)=>b.size-a.size);
  inL={};outL={};LINKS.forEach(l=>{(outL[l.s]=outL[l.s]||[]).push(l);(inL[l.t]=inL[l.t]||[]).push(l);});
  const orderIdx={};for(let p=0;p<nP;p++)byPeriod[p].forEach((n,i)=>orderIdx[n.key]=i);
  for(let it=0;it<12;it++)for(let p=0;p<nP;p++){
    byPeriod[p].forEach(n=>{const nb=[...(inL[n.key]||[]).map(l=>l.s),...(outL[n.key]||[]).map(l=>l.t)];
      n._bary=nb.length?nb.reduce((s,k)=>s+(orderIdx[k]||0),0)/nb.length:orderIdx[n.key];});
    byPeriod[p].sort((a,b)=>a._bary-b._bary);byPeriod[p].forEach((n,i)=>orderIdx[n.key]=i);
  }
  for(let p=0;p<nP;p++){let y=padT;byPeriod[p].forEach(n=>{n._h=n.size*unit;n._y=y;n._x=colX(p);y+=n._h+gap;});}
  svg.innerHTML='';
  svg.setAttribute('viewBox',`0 0 ${W} ${H}`);  // width/height via CSS (100%) so all periods fit
  svg.setAttribute('preserveAspectRatio','xMidYMid meet');
  svg.setAttribute('role','img');svg.setAttribute('aria-label','연구 테마 인용 연결 alluvial 다이어그램');
  PL.forEach((pl,p)=>{const t=document.createElementNS(NS,'text');
    t.setAttribute('x',colX(p)+colW/2);t.setAttribute('y',20);t.setAttribute('text-anchor','middle');
    t.setAttribute('class','plabel');t.textContent=pl;svg.appendChild(t);});
  const outCur={},inCur={};NODES.forEach(n=>{outCur[n.key]=n._y;inCur[n.key]=n._y;});
  ribEls=[];
  LINKS.slice().sort((a,b)=>b.v-a.v).forEach(l=>{
    const s=byKey[l.s],t=byKey[l.t];if(!s||!t)return;
    const w=Math.max(1.5,l.v*unit);
    const y0=outCur[l.s];outCur[l.s]+=w;const y1=inCur[l.t];inCur[l.t]+=w;
    const x0=s._x+colW,x1=t._x,xm=(x0+x1)/2;
    const p=document.createElementNS(NS,'path');
    p.setAttribute('d',`M${x0},${y0} C${xm},${y0} ${xm},${y1} ${x1},${y1} L${x1},${y1+w} C${xm},${y1+w} ${xm},${y0+w} ${x0},${y0+w} Z`);
    p.setAttribute('class','ribbon');p.dataset.s=l.s;p.dataset.t=l.t;svg.appendChild(p);ribEls.push(p);
  });
  nodeEls={};
  NODES.forEach(n=>{
    const g=document.createElementNS(NS,'g');
    const r=document.createElementNS(NS,'rect');
    r.setAttribute('x',n._x);r.setAttribute('y',n._y);r.setAttribute('width',colW);
    r.setAttribute('height',Math.max(n._h,3));r.setAttribute('rx',2.5);
    r.setAttribute('fill',`var(--c${n.period})`);r.setAttribute('class','nodeR');r.setAttribute('tabindex','0');
    r.addEventListener('mouseenter',()=>lineage(n.key,true));
    r.addEventListener('mouseleave',()=>lineage(n.key,false));
    r.addEventListener('click',()=>selectNode(n.key));
    r.addEventListener('keydown',e=>{if(e.key==='Enter')selectNode(n.key);});
    g.appendChild(r);nodeEls[n.key]=r;
    if(n._h>9){const t=document.createElementNS(NS,'text');
      t.setAttribute('x',n._x+6);t.setAttribute('y',n._y+n._h/2+3);t.setAttribute('class','nlab');
      t.textContent=(n.label||'').slice(0,16);g.appendChild(t);}
    svg.appendChild(g);
  });
  panel.innerHTML='<p class="empty">← 테마 블록을 클릭하세요. 세로 크기 = 논문 수, 리본 = 인용 연결.</p>';
}
// toggle
document.getElementById('toggle').addEventListener('click',ev=>{
  const b=ev.target.closest('button');if(!b||!D.views[b.dataset.view])return;
  document.querySelectorAll('#toggle button').forEach(x=>x.classList.remove('on'));
  b.classList.add('on');render(b.dataset.view);
});
render(D.views.detailed?'detailed':Object.keys(D.views)[0]);

function chain(key){ // BFS both directions = full lineage
  const seen=new Set([key]),q=[key];
  while(q.length){const k=q.pop();
    [...(inL[k]||[]).map(l=>l.s),...(outL[k]||[]).map(l=>l.t)].forEach(x=>{if(!seen.has(x)){seen.add(x);q.push(x);}});}
  return seen;
}
function lineage(key,on){
  if(!on){ribEls.forEach(e=>{e.classList.remove('dim','hlR');});Object.values(nodeEls).forEach(n=>n.classList.remove('dim'));return;}
  const ch=chain(key);
  ribEls.forEach(e=>{const rel=ch.has(e.dataset.s)&&ch.has(e.dataset.t);e.classList.toggle('hlR',rel);e.classList.toggle('dim',!rel);});
  Object.entries(nodeEls).forEach(([k,n])=>n.classList.toggle('dim',!ch.has(k)));
}
function selectNode(key){
  Object.values(nodeEls).forEach(n=>n.classList.remove('sel'));nodeEls[key].classList.add('sel');
  const n=byKey[key],ch=[...chain(key)].map(k=>byKey[k]).sort((a,b)=>a.period-b.period);
  const span=[...new Set(ch.map(x=>x.period))].sort();
  const spanTxt=`${PL[span[0]]} 부터 ${PL[span[span.length-1]]} 까지 (${span.length}개 시기의 연결)`;
  panel.innerHTML=
    `<div class="plab">${esc(n.label)}</div>`+
    `<div class="pmeta">${PL[n.period]} · 논문 ${n.size}편 · 핵심어 ${esc((n.terms||[]).slice(0,3).join(', '))}</div>`+
    `<div class="lifespan">이 테마의 인용 연결 범위: <b>${spanTxt}</b><br>`+
    `<span style="color:var(--muted);font-size:12px">${ch.map(x=>PL[x.period]+' '+esc(x.label)).join(' → ')}</span></div>`+
    `<div class="ph">대표 논문 (클릭 → OpenAlex 레코드)</div>`+
    n.top.map(p=>{const has=DOSS[p.id]?'hasdoss':'';
      return `<div class="paper ${has}" data-id="${p.id}"><span>${has?'★ ':''}${esc(trunc(p.t,50))}</span><span class="y">${p.y||''}</span></div>`;}).join('');
  panel.querySelectorAll('.paper').forEach(el=>el.addEventListener('click',()=>selectPaper(el.dataset.id,key)));
}
function selectPaper(id,fromKey){
  const d=DOSS[id];if(!d){window.open('https://openalex.org/'+id,'_blank');return;}
  const meta=pmeta(id);
  panel.innerHTML=`<span class="back" id="bk">← 테마로</span>`+
    `<div class="plab" style="font-size:15px">${esc(meta.t)}</div>`+
    `<div class="pmeta">${meta.y||''} · 부모 ${d.n_parents}/자식 ${d.n_children}</div>`+
    `<div class="narr">${linkCites(d.narrative)}</div>`+
    `<a class="cite" href="https://openalex.org/${id}" target="_blank">OpenAlex ↗</a>`;
  document.getElementById('bk').addEventListener('click',()=>selectNode(fromKey));
  panel.querySelectorAll('.cite[data-id]').forEach(el=>el.addEventListener('click',()=>{
    if(DOSS[el.dataset.id])selectPaper(el.dataset.id,fromKey);else window.open('https://openalex.org/'+el.dataset.id,'_blank');}));
}
function pmeta(id){for(const w in DOSS){for(const p of DOSS[w].parents.concat(DOSS[w].children)){if(p.id===id)return{t:p.t,y:p.y};}}
  for(const n of NODES){for(const p of n.top){if(p.id===id)return{t:p.t,y:p.y};}}return{t:id,y:''};}
function linkCites(t){return esc(t||'').replace(/\[(W\d+)\]/g,(m,id)=>`<a class="cite" data-id="${id}">[${id.slice(0,5)}…]</a>`);}
function trunc(s,n){s=s||'';return s.length>n?s.slice(0,n-1)+'…':s;}
function esc(s){return (s||'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}
</script>
"""
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(HTML.replace("__DATA__", payload))
print(f"wrote {OUT}: views={ {k: len(v['nodes']) for k, v in VIEWS.items()} }")
