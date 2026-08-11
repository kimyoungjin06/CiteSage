#!/usr/bin/env python3
"""Hierarchical micro-cluster map: themes laid out by similarity, sized by papers,
colored by a swappable encoding (domain / median year / KRISS share); inter-cluster
citation flow as arrows whose width carries strength. Click a cluster -> its papers
and its strongest links; click a paper -> its grounded dossier else OpenAlex.
A 4x4 domain flow matrix summarizes what cites what across fields."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CV = json.load((ROOT / "data" / "viz" / "clusters_viz.json").open())
_dossiers = json.load((ROOT / "data" / "viz" / "dossiers.json").open())
OUT = ROOT / "artifacts" / "cluster_map.html"

# Dossiers can outlive a corpus rebuild. Never bake a narrative from another
# corpus merely because the file is still present; retain only IDs surfaced by
# this map. A missing dossier falls back to the OpenAlex record in the UI.
_map_ids = {p["id"] for c in CV["clusters"] for p in c.get("top", [])}
DOSS = {wid: d for wid, d in _dossiers.items() if wid in _map_ids}

# The map draws the PRUNED links (top-3 in/out per cluster) — good for a readable
# map, wrong for a flow statistic. The domain matrix is therefore computed on the
# FULL inter-cluster link set from clusters.json, and says so in its footnote.
FULL = json.load((ROOT / "data" / "viz" / "clusters.json").open())
DOM_ORDER = ["화학·분석", "측정표준·물리", "소재·소자", "기타"]
_dom = {c["c"]: (c.get("domain") or "기타") for c in FULL["clusters"]}
MAT = {a: {b: 0 for b in DOM_ORDER} for a in DOM_ORDER}
for _l in FULL["links"]:
    MAT[_dom.get(_l["s"], "기타")][_dom.get(_l["t"], "기타")] += _l["v"]
_tot = sum(MAT[a][b] for a in DOM_ORDER for b in DOM_ORDER)
_intra = sum(MAT[a][a] for a in DOM_ORDER)

payload = json.dumps({"clusters": CV["clusters"], "links": CV["links"],
                      "dossiers": DOSS, "matrix": MAT, "domOrder": DOM_ORDER,
                      "matMeta": {"nLinks": len(FULL["links"]), "total": _tot,
                                  "intraPct": round(100 * _intra / max(1, _tot))}},
                     ensure_ascii=False)

HTML = r"""<title>연구 테마 지도 — micro-cluster에서 대표 논문까지</title>
<style>
  :root{--paper:#FBFAF7;--ink:#1B2530;--ink2:#5A6675;--muted:#8B96A3;--line:#E4E0D8;
    --panel:#F3F0EA;--panel-br:#E0DBD1;--spine:#C8792E;--edge:#B9A88F;--link:#3F7385;
    --chip:#EFEAE1;--chip-br:#DED7CB;--ext:#5E7A86;
    --c0:#F0DCC2;--c1:#E7B788;--c2:#D4924E;--c3:#B9702B;--c4:#8C4A1E;
    --s1:#2a78d6;--s2:#eb6834;--s3:#1baf7a;--s0:#B4AEA3;
    --b0:#cde2fb;--b1:#9ec5f4;--b2:#5598e7;--b3:#2a78d6;--b4:#184f95;}
  @media (prefers-color-scheme:dark){:root{--paper:#0F151A;--ink:#E7EDF3;--ink2:#A9B6C2;
    --muted:#6E7C8A;--line:#232D36;--panel:#141C23;--panel-br:#27323C;--spine:#E0913F;
    --edge:#6B7A88;--link:#79AABC;--chip:#18212A;--chip-br:#2A3540;--ext:#6FA0B0;
    --c0:#5A4526;--c1:#7A5628;--c2:#A56A2C;--c3:#C8843A;--c4:#E0A05A;}}
  :root[data-theme="light"]{--paper:#FBFAF7;--ink:#1B2530;--ink2:#5A6675;--muted:#8B96A3;
    --line:#E4E0D8;--panel:#F3F0EA;--panel-br:#E0DBD1;--spine:#C8792E;--edge:#B9A88F;--link:#3F7385;
    --chip:#EFEAE1;--chip-br:#DED7CB;--ext:#5E7A86;
    --c0:#F0DCC2;--c1:#E7B788;--c2:#D4924E;--c3:#B9702B;--c4:#8C4A1E;
    /* categorical slots 1-3 (validated all-pairs vs this surface) + neutral 기타 */
    --s1:#2a78d6;--s2:#eb6834;--s3:#1baf7a;--s0:#B4AEA3;
    /* second sequential ramp (blue), for KRISS share */
    --b0:#cde2fb;--b1:#9ec5f4;--b2:#5598e7;--b3:#2a78d6;--b4:#184f95;}
  :root[data-theme="dark"]{--paper:#0F151A;--ink:#E7EDF3;--ink2:#A9B6C2;--muted:#6E7C8A;
    --line:#232D36;--panel:#141C23;--panel-br:#27323C;--spine:#E0913F;--edge:#6B7A88;--link:#79AABC;
    --chip:#18212A;--chip-br:#2A3540;--ext:#6FA0B0;
    --c0:#5A4526;--c1:#7A5628;--c2:#A56A2C;--c3:#C8843A;--c4:#E0A05A;
    --s1:#3987e5;--s2:#d95926;--s3:#199e70;--s0:#5A6472;
    --b0:#184f95;--b1:#256abf;--b2:#3987e5;--b3:#86b6ef;--b4:#cde2fb;}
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
  .axgrid{stroke:var(--line);stroke-width:1;shape-rendering:crispEdges}
  .axnote{font-family:ui-monospace,monospace;font-size:11px;fill:var(--muted);
    paint-order:stroke;stroke:var(--paper);stroke-width:3px;stroke-linejoin:round}
  .legend{display:flex;gap:16px;flex-wrap:wrap;font-size:12px;color:var(--ink2);align-items:center;margin-bottom:12px}
  .ramp{display:flex;align-items:center;gap:5px}
  .ramp i{width:16px;height:10px;border-radius:2px;display:inline-block}
  .ctrls{display:flex;gap:9px;align-items:center;flex-wrap:wrap;margin:0 0 12px}
  .ctrl-lab{font-family:ui-monospace,monospace;font-size:11px;letter-spacing:.08em;
    color:var(--muted);text-transform:uppercase}
  .ctrls .toggle{margin:0}
  .key{display:inline-flex;align-items:center;gap:5px}
  .key i{width:11px;height:11px;border-radius:50%;display:inline-block}
  .tblwrap{margin-top:18px;border-top:1px solid var(--line);padding-top:12px}
  .tblwrap summary{font-size:13px;color:var(--link);cursor:pointer}
  .tbl{width:100%;border-collapse:collapse;font-size:12px;margin-top:10px}
  .tbl th,.tbl td{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left}
  .tbl th{color:var(--ink2);font-weight:600;white-space:nowrap}
  .tbl td.n{font-family:ui-monospace,monospace;text-align:right;font-variant-numeric:tabular-nums}
  .tbl tr:hover td{background:var(--panel)}
  .dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px;vertical-align:baseline}
  .layout{display:grid;grid-template-columns:1.5fr 1fr;gap:20px;align-items:start}
  .mapcol{display:flex;flex-direction:column;min-width:0}
  @media (max-width:900px){.layout{grid-template-columns:1fr}}
  .canvas-wrap{border:1px solid var(--line);border-radius:12px;overflow:hidden}
  svg{display:block;width:100%;height:auto}
  /* halo: labels sit over saturated fills once color encodes a category, so give
     each one a surface-colored outline instead of tinting the text itself */
  .clab{font-size:10.5px;fill:var(--ink);pointer-events:none;font-weight:600;
    paint-order:stroke;stroke:var(--paper);stroke-width:3.2px;stroke-linejoin:round}
  .cedge{stroke:var(--edge);fill:none;opacity:.16;stroke-linecap:round}
  .cnode{cursor:pointer;stroke:var(--paper);stroke-width:1.5;transition:cx .6s cubic-bezier(.4,0,.2,1),cy .6s cubic-bezier(.4,0,.2,1)}
  .cnode.sel{stroke:var(--ink);stroke-width:2.5}
  .cnode.nb{stroke:var(--spine);stroke-width:2.5}
  .cnode.dim{opacity:.15}
  .cnode{transition:opacity .25s,cx .6s cubic-bezier(.4,0,.2,1),cy .6s cubic-bezier(.4,0,.2,1)}
  .clab.hot{font-weight:800}
  .zoomto{color:var(--link);cursor:pointer;text-transform:none;letter-spacing:0}
  .zoomto:hover{text-decoration:underline}
  #ztoggle button{min-width:34px;font-size:14px;line-height:1}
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
  .conn{font-size:12.5px;padding:5px 9px;border:1px solid var(--chip-br);background:var(--chip);
    border-radius:7px;cursor:pointer;margin-bottom:5px;display:flex;justify-content:space-between;gap:8px}
  .conn:hover{border-color:var(--spine)}
  .conn .y{font-family:ui-monospace,monospace;color:var(--ink2);font-size:11.5px;
    font-variant-numeric:tabular-nums;flex:none}
  .mat{margin-top:18px;border-top:1px solid var(--line);padding-top:14px}
  .mat h3{font-size:15px;margin:0 0 3px}
  .mat p{font-size:12.5px;color:var(--ink2);margin:0 0 10px;max-width:78ch}
  table.flow{border-collapse:collapse;font-size:12px}
  table.flow th{color:var(--ink2);font-weight:600;padding:5px 9px;text-align:left;white-space:nowrap}
  table.flow th.col{text-align:center}
  table.flow td{padding:6px 9px;text-align:right;font-family:ui-monospace,monospace;
    font-variant-numeric:tabular-nums;border:2px solid var(--paper);border-radius:3px}
  table.flow td.diag{font-weight:700}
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
  <div class="eyebrow">KRISS 7,970편 + 배경 문헌 10,882편 · Theme map</div>
  <h1>테마에서 대표 논문까지, 한 화면에서 줌인</h1>
  <p class="lede">혼합 코퍼스 __NPAPERS__편을 <b>__NCLUSTERS__개 micro-cluster</b>로 묶은 탐색 지도. 위치 = 주제 유사도,
  원 면적 = 논문 수, <b>색은 아래에서 바꿔 끼울 수 있습니다</b>(분야 / 중앙 연도 / KRISS 비중).
  <b>화살표 굵기 = 인용 세기</b>(과거→현재). 클러스터를
  클릭하면 소속 논문이, 논문을 클릭하면 OpenAlex 레코드가 열립니다.</p>
  <div class="ctrls">
    <span class="ctrl-lab">X축</span>
    <div class="toggle" id="xtoggle" role="tablist">
      <button data-x="theme" class="on">주제</button>
      <button data-x="year">발표 연도</button>
    </div>
    <span class="ctrl-lab">Y축</span>
    <div class="toggle" id="ytoggle" role="tablist">
      <button data-y="theme" class="on">주제</button>
      <button data-y="impact">총 피인용</button>
    </div>
    <span class="ctrl-lab">색</span>
    <div class="toggle" id="ctoggle" role="tablist">
      <button data-cmode="domain" class="on">분야</button>
      <button data-cmode="year">중앙 연도</button>
      <button data-cmode="kriss">KRISS 비중</button>
    </div>
    <span class="ctrl-lab">연결</span>
    <div class="toggle" id="etoggle" role="tablist">
      <button data-all="0" class="on">강한 것만</button>
      <button data-all="1">전체</button>
    </div>
    <span class="ctrl-lab">보기</span>
    <div class="toggle" id="ztoggle">
      <button data-z="out" title="축소">−</button>
      <button data-z="in" title="확대">+</button>
      <button data-z="reset">전체</button>
    </div>
    <span class="ctrl-lab">범위</span>
    <div class="toggle" id="ftoggle" role="tablist">
      <button data-core="0" class="on">전 분야</button>
      <button data-core="1">기타 제외</button>
    </div>
  </div>
  <div class="legend" id="legend"></div>
  <div class="layout">
    <div class="mapcol">
      <div class="canvas-wrap"><svg id="viz"></svg></div>
      <div class="mat">
        <h3>분야는 서로 얼마나 인용하나</h3>
        <p id="matnote"></p>
        <div id="mat"></div>
      </div>
    </div>
    <div class="panel" id="panel"><p class="empty">← 클러스터를 클릭하세요. 왼쪽 지도의 각 원이 하나의 연구 테마입니다.</p></div>
  </div>
  <details class="tblwrap">
    <summary>표로 보기 — 40개 테마 전체 (색으로만 읽지 않아도 되는 대체 경로)</summary>
    <div id="tbl"></div>
  </details>
  <p class="foot">클러스터 = bge-m3 임베딩 k-means(__NCLUSTERS__), 분야·라벨·설명은 대표 논문을 입력으로 LLM이 생성한 탐색용 분류.
  화살표 = 클러스터 간 실제 인용(각 클러스터 상위 흐름만). 논문 클릭 시 OpenAlex 레코드로 연결합니다.</p>
</div>
<script>
const D=__DATA__; const NS='http://www.w3.org/2000/svg';
const svg=document.getElementById('viz'), panel=document.getElementById('panel');
const CL=D.clusters, DOSS=D.dossiers;
const cById={}; CL.forEach(c=>cById[c.c]=c);
const W=760,H=560,pad=56;
const X=v=>pad+v*(W-2*pad), Y=v=>pad+v*(H-2*pad);
// Area is proportional to paper count: r = R*sqrt(s/smax), no constant term —
// a constant flattens the ratio (8x papers used to read as 2x radius).
const smax=Math.max(...CL.map(c=>c.size)), rOf=s=>29*Math.sqrt(s/smax);
const yMin=Math.min(...CL.map(c=>c.median_year)), yMax=Math.max(...CL.map(c=>c.median_year));
const ccMax=Math.max(...CL.map(c=>c.tot_cc||1));

// ---- color: three exclusive modes (one encoding on screen at a time) ----
// domain = categorical (3 validated slots + neutral 기타); year and kriss = one-hue
// sequential ramps, binned on quantiles so the bins are actually populated.
const RAMP=['--c0','--c1','--c2','--c3','--c4'];          // amber, for year
const BRAMP=['--b0','--b1','--b2','--b3','--b4'];         // blue, for KRISS share
const DOMS=['화학·분석','측정표준·물리','소재·소자','기타'];
const DOMVAR={'화학·분석':'--s1','측정표준·물리':'--s2','소재·소자':'--s3','기타':'--s0'};
function quantileBins(vals,n){          // n-1 cut points at equal counts
  const s=[...vals].sort((a,b)=>a-b), cuts=[];
  for(let i=1;i<n;i++) cuts.push(s[Math.floor(i*s.length/n)]);
  return cuts;
}
function binOf(v,cuts){let i=0;while(i<cuts.length&&v>=cuts[i])i++;return i;}
const yearCuts=quantileBins(CL.map(c=>c.median_year),RAMP.length);
const krissCuts=quantileBins(CL.map(c=>c.kriss_share||0),BRAMP.length);
// #color=year / #color=kriss preselects an encoding (used for slide captures)
const _hm=/color=(domain|year|kriss)/.exec(location.hash||'');
let CMODE=_hm?_hm[1]:'domain';
function fillOf(c){
  if(CMODE==='domain') return `var(${DOMVAR[c.domain]||'--s0'})`;
  if(CMODE==='year')   return `var(${RAMP[binOf(c.median_year,yearCuts)]})`;
  return `var(${BRAMP[binOf(c.kriss_share||0,krissCuts)]})`;
}
const pct=v=>Math.round((v||0)*100)+'%';

// ---- three layouts: normalized (nx,ny) in [0,1] per cluster ----
function norm(vals){const lo=Math.min(...vals),hi=Math.max(...vals);return v=>(v-lo)/(hi-lo+1e-9);}
const nYear=norm(CL.map(c=>c.median_year));
const nCC=norm(CL.map(c=>Math.log(1+(c.tot_cc||0))));
const nMy=norm(CL.map(c=>c.y));
// '기타' clusters come from the topic backfill and sit far off the semantic map —
// one of them alone was holding 36% of the canvas width. Filtering them is an
// explicit, labeled control (never a silent drop) and the rest is renormalized
// to fill the space.
let CORE_ONLY=/filter=core/.test(location.hash||'');
function vis(c){return !CORE_ONLY||c.domain!=='기타';}
const LCC=c=>Math.log(1+(c.tot_cc||0));
function computeLayout(){
  const P={}, V=CL.filter(vis);
  CL.forEach(c=>P[c.c]=[
    XMODE==='year'?nYear(c.median_year):c.x,
    YMODE==='impact'?1-nCC(LCC(c)):c.y]);
  // renormalize over the VISIBLE set so it fills the canvas
  for(const i of [0,1]){
    const vals=V.map(c=>P[c.c][i]), lo=Math.min(...vals), hi=Math.max(...vals);
    if(hi-lo>1e-9)V.forEach(c=>P[c.c][i]=(P[c.c][i]-lo)/(hi-lo));
  }
  // overlap resolution in pixel space (visible clusters only)
  const keys=V.map(c=>c.c);
  for(let it=0;it<60;it++){
    for(let a=0;a<keys.length;a++)for(let b=a+1;b<keys.length;b++){
      const A=P[keys[a]],B=P[keys[b]];
      const ax=X(A[0]),ay=Y(A[1]),bx=X(B[0]),by=Y(B[1]);
      const dx=ax-bx,dy=ay-by,dist=Math.hypot(dx,dy)||1;
      const need=rOf(cById[keys[a]].size)+rOf(cById[keys[b]].size)+17;
      if(dist<need){const push=(need-dist)/2/dist;
        A[0]+=dx*push/(W-2*pad);A[1]+=dy*push/(H-2*pad);
        B[0]-=dx*push/(W-2*pad);B[1]-=dy*push/(H-2*pad);
        A[0]=Math.max(0,Math.min(1,A[0]));A[1]=Math.max(0,Math.min(1,A[1]));
        B[0]=Math.max(0,Math.min(1,B[0]));B[1]=Math.max(0,Math.min(1,B[1]));}
    }
  }
  return P;
}
const _hx=/[#&]x=(theme|year)/.exec(location.hash||''), _hy=/[#&]y=(theme|impact)/.exec(location.hash||'');
let XMODE=_hx?_hx[1]:'theme', YMODE=_hy?_hy[1]:'theme';
let POS=computeLayout();
const px=c=>X(POS[c][0]), py=c=>Y(POS[c][1]);

svg.setAttribute('viewBox',`0 0 ${W} ${H}`);svg.setAttribute('role','img');
svg.setAttribute('aria-label','연구 테마 micro-cluster 지도');
// arrowhead
const defs=document.createElementNS(NS,'defs');
defs.innerHTML=`<marker id="a" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="var(--edge)"/></marker>`;
svg.appendChild(defs);
// axis layer (labels for timeline/impact)
const axis=document.createElementNS(NS,'g');svg.appendChild(axis);
// scene = everything the zoom transform applies to; labels live OUTSIDE it so they
// keep a constant screen size — zooming in then frees room and reveals more of them.
const scene=document.createElementNS(NS,'g');svg.appendChild(scene);
const gEdges=document.createElementNS(NS,'g');scene.appendChild(gEdges);
const gNodes=document.createElementNS(NS,'g');scene.appendChild(gNodes);
const gFocus=document.createElementNS(NS,'g');scene.appendChild(gFocus); // edges raised on focus
const gLabels=document.createElementNS(NS,'g');svg.appendChild(gLabels);
// ---- edges: width AND opacity carry citation strength ----
// Flow is heavily skewed (median 48, max 619): drawing 170 identical hairlines
// hid the hierarchy. Default view keeps the strongest TOP_N (their share of flow
// is printed in the legend) — the rest are one toggle away, never silently gone.
const LK=D.links.filter(L=>cById[L.s]&&cById[L.t]).sort((a,b)=>b.v-a.v);
const vMax=Math.max(...LK.map(L=>L.v)), TOP_N=40;
let SHOW_ALL=false;
const wOf=v=>0.5+4.0*Math.sqrt(v/vMax);
const opOf=v=>0.20+0.50*Math.sqrt(v/vMax);
const flowShare=n=>{const s=LK.slice(0,n).reduce((a,L)=>a+L.v,0),
  t=LK.reduce((a,L)=>a+L.v,0);return Math.round(100*s/t);};
const edgeEls=[];
LK.forEach((L,i)=>{
  const p=document.createElementNS(NS,'path');
  p.setAttribute('class','cedge');p.setAttribute('marker-end','url(#a)');
  p.setAttribute('stroke-width',wOf(L.v));
  p.dataset.s=L.s;p.dataset.t=L.t;p.dataset.v=L.v;p.dataset.rank=i;
  const tt=document.createElementNS(NS,'title');
  tt.textContent=`${cById[L.s].label} → ${cById[L.t].label} · 인용 ${L.v}회`;
  p.appendChild(tt);
  gEdges.appendChild(p);edgeEls.push(p);
});
// FOCUS = cluster whose links are isolated right now (hover or selection);
// SEL = the clicked one, so leaving a hover falls back to it instead of resetting.
let FOCUS=null, SEL=null;
function edgeVisible(e){return SHOW_ALL||+e.dataset.rank<TOP_N;}
function applyEdgeStyle(){
  edgeEls.forEach(e=>{
    const on=edgeVisible(e);
    const rel=FOCUS!=null&&(e.dataset.s==FOCUS||e.dataset.t==FOCUS);
    // focusing a cluster reveals ALL of its links, even weak ones
    const ends=vis(cById[+e.dataset.s])&&vis(cById[+e.dataset.t]);
    const show=ends&&(on||rel);
    e.style.display=show?'':'none';
    e.style.opacity=FOCUS==null?opOf(+e.dataset.v):(rel?Math.max(.55,opOf(+e.dataset.v)):0.04);
  });
}
// nodes
const nodeEls={}, labelEls={}, gEls={};
CL.forEach(c=>{
  const g=document.createElementNS(NS,'g');gEls[c.c]=g;
  const ci=document.createElementNS(NS,'circle');
  ci.setAttribute('r',rOf(c.size));
  ci.setAttribute('fill',fillOf(c));ci.setAttribute('class','cnode');
  // native tooltip: identity without a click, for the small unlabeled clusters
  const tt=document.createElementNS(NS,'title');
  tt.textContent=`${c.label} — 논문 ${c.size}편 · 중앙 ${c.median_year}년`
    +` · ${c.domain||'미분류'} · KRISS ${pct(c.kriss_share)}`;
  ci.appendChild(tt);
  ci.setAttribute('tabindex','0');
  ci.addEventListener('click',()=>selectCluster(c.c));
  ci.addEventListener('keydown',e=>{if(e.key==='Enter')selectCluster(c.c);});
  ci.addEventListener('mouseenter',()=>hi(c.c,true));
  ci.addEventListener('mouseleave',()=>hi(c.c,false));
  g.appendChild(ci);nodeEls[c.c]=ci;
  // every cluster gets a label; placeLabels() decides which ones actually fit
  const t=document.createElementNS(NS,'text');
  t.setAttribute('text-anchor','middle');t.setAttribute('class','clab');
  t.textContent=(c.label||'').slice(0,22);gLabels.appendChild(t);labelEls[c.c]=t;
  gNodes.appendChild(g);
});
// ---- zoom / pan ----
let Z={k:1,tx:0,ty:0};
const sx=c=>px(c)*Z.k+Z.tx, sy=c=>py(c)*Z.k+Z.ty;   // screen coords of a cluster
function applyZoom(){
  scene.setAttribute('transform',`translate(${Z.tx},${Z.ty}) scale(${Z.k})`);
  placeLabels();drawAxis();
}
function clampZoom(){
  Z.k=Math.max(1,Math.min(6,Z.k));
  const margin=60;                       // keep the scene overlapping the viewport
  Z.tx=Math.min(margin,Math.max(W-W*Z.k-margin,Z.tx));
  Z.ty=Math.min(margin,Math.max(H-H*Z.k-margin,Z.ty));
}
function zoomAt(px_,py_,factor){
  const k0=Z.k;Z.k*=factor;clampZoom();
  const r=Z.k/k0;Z.tx=px_-(px_-Z.tx)*r;Z.ty=py_-(py_-Z.ty)*r;clampZoom();applyZoom();
}
function zoomReset(){Z={k:1,tx:0,ty:0};applyZoom();}
function zoomTo(c,k){                    // centre a cluster at scale k
  Z.k=k;clampZoom();
  Z.tx=W/2-px(c)*Z.k;Z.ty=H/2-py(c)*Z.k;clampZoom();applyZoom();
}
function svgPoint(ev){
  const r=svg.getBoundingClientRect();
  return [(ev.clientX-r.left)/r.width*W,(ev.clientY-r.top)/r.height*H];
}
svg.addEventListener('wheel',ev=>{ev.preventDefault();
  const [mx,my]=svgPoint(ev);zoomAt(mx,my,ev.deltaY<0?1.18:1/1.18);},{passive:false});
let drag=null;
svg.addEventListener('pointerdown',ev=>{if(ev.target.classList.contains('cnode'))return;
  drag={x:ev.clientX,y:ev.clientY,tx:Z.tx,ty:Z.ty};svg.style.cursor='grabbing';});
svg.addEventListener('pointermove',ev=>{if(!drag)return;
  const r=svg.getBoundingClientRect();
  Z.tx=drag.tx+(ev.clientX-drag.x)/r.width*W;Z.ty=drag.ty+(ev.clientY-drag.y)/r.height*H;
  clampZoom();applyZoom();});
addEventListener('pointerup',()=>{drag=null;svg.style.cursor='';});

// neighbours of the selected cluster, with their strongest link value
function neighbours(c){
  const m=new Map();
  LK.forEach(L=>{if(L.s==c||L.t==c){const o=L.s==c?L.t:L.s;
    if(!m.has(o)||m.get(o)<L.v)m.set(o,L.v);}});
  return m;
}
let NBRS=new Map();
// Selection emphasis: the picked node comes forward, its neighbours keep their
// colour and get a ring, everything else recedes — so "who is connected" reads
// from the nodes, not only from the arrows.
function applyEmphasis(){
  CL.forEach(c=>{
    const el=nodeEls[c.c];
    el.classList.toggle('sel',SEL===c.c);
    el.classList.toggle('nb',SEL!=null&&NBRS.has(c.c));
    el.classList.toggle('dim',SEL!=null&&SEL!==c.c&&!NBRS.has(c.c));
  });
  if(SEL!=null)gNodes.appendChild(gEls[SEL]);      // raise the selected node
  // raise the selected cluster's edges above the nodes so they are never covered
  edgeEls.forEach(e=>{
    const rel=SEL!=null&&(e.dataset.s==SEL||e.dataset.t==SEL);
    (rel?gFocus:gEdges).appendChild(e);
  });
}
function positionAll(){
  // Trim each path to the circle boundaries: center-to-center paths buried both
  // ends (and the arrowhead) under the bubbles, which is why flow was invisible.
  edgeEls.forEach(e=>{const s=+e.dataset.s,t=+e.dataset.t;
    const x0=px(s),y0=py(s),x1=px(t),y1=py(t);
    const dx=x1-x0,dy=y1-y0,d=Math.hypot(dx,dy)||1,ux=dx/d,uy=dy/d;
    const gapS=rOf(cById[s].size)+2, gapT=rOf(cById[t].size)+4;
    if(d<=gapS+gapT+6){e.setAttribute('d','');return;}   // neighbours touching
    const ax=x0+ux*gapS, ay=y0+uy*gapS, bx=x1-ux*gapT, by=y1-uy*gapT;
    const mx=(ax+bx)/2-uy*Math.min(14,d*0.10), my=(ay+by)/2+ux*Math.min(14,d*0.10);
    e.setAttribute('d',`M${ax},${ay} Q${mx},${my} ${bx},${by}`);});
  CL.forEach(c=>{const ci=nodeEls[c.c];ci.setAttribute('cx',px(c.c));ci.setAttribute('cy',py(c.c));
    gEls[c.c].style.display=vis(c)?'':'none';});
  placeLabels();
  drawAxis();
}
// Greedy label placement: biggest clusters pick first, 8 candidate slots around
// the circle, reject anything that leaves the canvas or hits a placed label.
// A label with no free slot stays hidden — the tooltip and the table still carry it.
function placeLabels(){
  const placed=[];
  // reserve the axis bands so a theme label never lands on a tick value
  if(XMODE==='year')placed.push({x0:0,y0:H-pad+9,x1:W,y1:H});
  if(YMODE==='impact')placed.push({x0:0,y0:0,x1:pad-3,y1:H});
  // With a selection, only the selected cluster and its neighbours are labelled —
  // that IS the highlight. Otherwise: biggest first.
  let order=CL.filter(vis);
  if(SEL!=null)order=order.filter(c=>c.c===SEL||NBRS.has(c.c))
    .sort((a,b)=>(a.c===SEL?1e9:NBRS.get(a.c)||0)<(b.c===SEL?1e9:NBRS.get(b.c)||0)?1:-1);
  else order=order.sort((a,b)=>b.size-a.size);
  CL.forEach(c=>{labelEls[c.c].style.display='none';
    labelEls[c.c].classList.toggle('hot',SEL!=null&&(c.c===SEL||NBRS.has(c.c)));});
  order.forEach(c=>{
    const t=labelEls[c.c];
    if(!c._lw){t.style.display='';c._lw=t.getComputedTextLength()||60;t.style.display='none';}
    const w=c._lw, h=11, x=sx(c.c), y=sy(c.c), r=rOf(c.size)*Z.k, d=r*0.72;
    const cands=[[0,r+11,'middle'],[0,-(r+5),'middle'],[r+6,4,'start'],[-(r+6),4,'end'],
                 [d+4,-d,'start'],[-(d+4),-d,'end'],[d+4,d+9,'start'],[-(d+4),d+9,'end']];
    for(const [dx,dy,anchor] of cands){
      const cx=x+dx, cy=y+dy;
      const x0=anchor==='middle'?cx-w/2:(anchor==='start'?cx:cx-w);
      const box={x0,y0:cy-h,x1:x0+w,y1:cy+3};
      if(box.x0<3||box.x1>W-3||box.y0<3||box.y1>H-3)continue;
      if(placed.some(p=>!(box.x1<p.x0||box.x0>p.x1||box.y1<p.y0||box.y0>p.y1)))continue;
      t.setAttribute('x',cx);t.setAttribute('y',cy);t.setAttribute('text-anchor',anchor);
      t.style.display='';placed.push(box);return;
    }
  });
}
// Data->position for the quantitative axes. computeLayout normalizes twice (over
// all clusters, then over the visible ones); composing both collapses to a single
// linear map, so ticks land exactly where the nodes do — before overlap nudging,
// which displaces a node by a median 0.3 yr / max 2.0 yr on the year axis.
function xOfYear(yr){const V=CL.filter(vis).map(c=>c.median_year);
  const lo=Math.min(...V),hi=Math.max(...V);return (yr-lo)/(hi-lo+1e-9);}
function yOfCC(cc){const V=CL.filter(vis).map(LCC);
  const lo=Math.min(...V),hi=Math.max(...V);return (hi-Math.log(1+cc))/(hi-lo+1e-9);}
function tick(x1,y1,x2,y2){const l=document.createElementNS(NS,'line');
  l.setAttribute('x1',x1);l.setAttribute('y1',y1);l.setAttribute('x2',x2);l.setAttribute('y2',y2);
  l.setAttribute('class','axgrid');axis.appendChild(l);}
function tlabel(x,y,txt,anchor){const t=document.createElementNS(NS,'text');
  t.setAttribute('x',x);t.setAttribute('y',y);t.setAttribute('text-anchor',anchor||'middle');
  t.setAttribute('class','axnote');t.textContent=txt;axis.appendChild(t);}
function drawAxis(){
  axis.innerHTML='';
  const S=v=>X(v)*Z.k+Z.tx, T=v=>Y(v)*Z.k+Z.ty;   // data-space -> screen
  const inX=x=>x>=pad-24&&x<=W-pad+24, inY=y=>y>=pad-24&&y<=H-pad+24;
  if(XMODE==='year'){
    const V=CL.filter(vis).map(c=>c.median_year);
    const lo=Math.min(...V),hi=Math.max(...V);
    const step=(hi-lo)>24?10:((hi-lo)>9?5:2);
    for(let yr=Math.ceil(lo/step)*step;yr<=hi;yr+=step){
      const x=S(xOfYear(yr));if(!inX(x))continue;
      tick(x,pad-10,x,H-pad+6);tlabel(x,H-pad+21,String(yr));
    }
    tlabel(W/2,H-8,'발표 연도 (클러스터 중앙값) →');
  }
  if(YMODE==='impact'){
    const V=CL.filter(vis).map(c=>c.tot_cc||0);
    const lo=Math.min(...V),hi=Math.max(...V);
    [100,300,1e3,3e3,1e4,3e4,1e5,3e5].filter(v=>v>=lo&&v<=hi).slice(-4).forEach(v=>{
      const y=T(yOfCC(v));if(!inY(y))return;
      tick(pad-6,y,W-pad+6,y);
      tlabel(pad-14,y+3,v>=1e4?(v/1e3)+'k':String(v),'end');
    });
    const yl=document.createElementNS(NS,'text');
    yl.setAttribute('transform',`translate(13,${H/2}) rotate(-90)`);
    yl.setAttribute('text-anchor','middle');yl.setAttribute('class','axnote');
    yl.textContent='↑ 총 피인용 (로그)';axis.appendChild(yl);
  }
  if(XMODE==='theme'&&YMODE==='theme')return;
  if(YMODE==='theme')tlabel(13,pad-14,'Y = 주제 유사도 (정량 축 아님)','start');
  if(XMODE==='theme')tlabel(pad,H-8,'X = 주제 유사도 (정량 축 아님)','start');
}
function hi(c,on){FOCUS=on?c:(SEL!=null?SEL:null);applyEdgeStyle();}
// axis toggles (X and Y are independent — picking 피인용 no longer changes X too)
function axisToggle(id,attr,set){
  document.getElementById(id).addEventListener('click',ev=>{
    const b=ev.target.closest('button');if(!b)return;
    document.querySelectorAll('#'+id+' button').forEach(x=>x.classList.remove('on'));
    b.classList.add('on');set(b.dataset[attr]);POS=computeLayout();positionAll();
  });
}
axisToggle('xtoggle','x',v=>XMODE=v);
axisToggle('ytoggle','y',v=>YMODE=v);
// color toggle — one encoding at a time; legend follows the mode
document.getElementById('ctoggle').addEventListener('click',ev=>{
  const b=ev.target.closest('button');if(!b)return;
  document.querySelectorAll('#ctoggle button').forEach(x=>x.classList.remove('on'));
  b.classList.add('on');CMODE=b.dataset.cmode;recolor();
});
function recolor(){
  CL.forEach(c=>nodeEls[c.c].setAttribute('fill',fillOf(c)));
  renderLegend();renderTable();
}
function renderLegend(){
  const L=document.getElementById('legend');
  const shown=SHOW_ALL?LK.length:Math.min(TOP_N,LK.length);
  const sizeNote='<span>원 면적 = 논문 수</span>'
    +`<span>화살표 굵기 = 인용 세기 · ${shown}/${LK.length}개 표시`
    +` (흐름의 ${flowShare(shown)}%)</span>`;
  const hidden=CL.length-CL.filter(vis).length;
  const scopeNote=hidden?`<span>기타 ${hidden}개 제외 (표에는 남아 있음)</span>`:'';
  if(CMODE==='domain'){
    const present=DOMS.filter(d=>CL.filter(vis).some(c=>c.domain===d));
    L.innerHTML=present.map(d=>{const n=CL.filter(c=>vis(c)&&c.domain===d).length;
      return `<span class="key"><i style="background:var(${DOMVAR[d]})"></i>${d} (${n})</span>`;}).join('')
      +sizeNote+scopeNote;
  }else if(CMODE==='year'){
    L.innerHTML=`<span class="ramp">중앙 연도 ${RAMP.map(v=>`<i style="background:var(${v})"></i>`).join('')}`
      +` ${yMin} → ${yMax}</span>`+sizeNote+scopeNote;
  }else{
    L.innerHTML=`<span class="ramp">KRISS 논문 비중 ${BRAMP.map(v=>`<i style="background:var(${v})"></i>`).join('')}`
      +` ${pct(Math.min(...CL.map(c=>c.kriss_share||0)))} → ${pct(Math.max(...CL.map(c=>c.kriss_share||0)))}</span>`
      +sizeNote+scopeNote;
  }
}
function renderTable(){
  const rows=[...CL].sort((a,b)=>b.size-a.size).map(c=>
    `<tr><td><span class="dot" style="background:${fillOf(c)}"></span>${esc(c.label)}</td>`
    +`<td>${esc(c.domain||'—')}</td><td class="n">${c.size}</td>`
    +`<td class="n">${c.median_year}</td><td class="n">${pct(c.kriss_share)}</td>`
    +`<td class="n">${(c.tot_cc||0).toLocaleString()}</td></tr>`).join('');
  document.getElementById('tbl').innerHTML=
    `<table class="tbl"><thead><tr><th>테마</th><th>분야</th><th>논문</th>`
    +`<th>중앙연도</th><th>KRISS</th><th>피인용</th></tr></thead><tbody>${rows}</tbody></table>`;
}
document.getElementById('ztoggle').addEventListener('click',ev=>{
  const b=ev.target.closest('button');if(!b)return;
  if(b.dataset.z==='reset'){clearSel();zoomReset();}
  else zoomAt(W/2,H/2,b.dataset.z==='in'?1.4:1/1.4);
});
function clearSel(){SEL=null;FOCUS=null;NBRS=new Map();applyEmphasis();applyEdgeStyle();
  placeLabels();
  panel.innerHTML='<p class="empty">← 클러스터를 클릭하세요. 왼쪽 지도의 각 원이 하나의 연구 테마입니다.</p>';}
svg.addEventListener('click',ev=>{if(!ev.target.classList.contains('cnode')&&SEL!=null&&!drag)clearSel();});
// scope filter: drop the backfill '기타' clusters and refit the map
document.getElementById('ftoggle').addEventListener('click',ev=>{
  const b=ev.target.closest('button');if(!b)return;
  document.querySelectorAll('#ftoggle button').forEach(x=>x.classList.remove('on'));
  b.classList.add('on');CORE_ONLY=b.dataset.core==='1';
  if(SEL!=null&&!vis(cById[SEL])){SEL=null;FOCUS=null;
    panel.innerHTML='<p class="empty">← 클러스터를 클릭하세요. 왼쪽 지도의 각 원이 하나의 연구 테마입니다.</p>';}
  POS=computeLayout();positionAll();applyEdgeStyle();renderLegend();
});
// connection-density toggle
document.getElementById('etoggle').addEventListener('click',ev=>{
  const b=ev.target.closest('button');if(!b)return;
  document.querySelectorAll('#etoggle button').forEach(x=>x.classList.remove('on'));
  b.classList.add('on');SHOW_ALL=b.dataset.all==='1';applyEdgeStyle();renderLegend();
});
// ---- domain flow matrix: the 4x4 story the arrows can't tell at a glance ----
function renderMatrix(){
  const M=D.matrix, O=D.domOrder, meta=D.matMeta;
  const vals=O.flatMap(a=>O.map(b=>M[a][b]));
  const mx=Math.max(...vals);
  const cell=v=>{ // one-hue sequential; the number is printed, so never color-only
    const k=Math.min(RAMP.length-1,Math.floor(Math.sqrt(v/mx)*RAMP.length));
    return `background:var(${RAMP[k]});color:${k>=3?'#fff':'var(--ink)'}`;};
  const head=`<tr><th></th>`+O.map(b=>`<th class="col">${b} →</th>`).join('')+`</tr>`;
  const rows=O.map(a=>`<tr><th>${a}</th>`+O.map(b=>
    `<td class="${a===b?'diag':''}" style="${cell(M[a][b])}">${M[a][b].toLocaleString()}</td>`
    ).join('')+`</tr>`).join('');
  document.getElementById('mat').innerHTML=
    `<table class="flow"><thead>${head}</thead><tbody>${rows}</tbody></table>`;
  const ch=M['화학·분석']['측정표준·물리']+M['측정표준·물리']['화학·분석'];
  document.getElementById('matnote').innerHTML=
    `행 = 인용된 쪽(과거), 열 = 인용한 쪽(현재). 대각선이 같은 분야 내부 흐름입니다 — `
    +`전체의 <b>${meta.intraPct}%</b>. 특히 <b>화학·분석 ↔ 측정표준·물리</b>는 양방향 합쳐 `
    +`${ch.toLocaleString()}회이며, 전체 클러스터 간 인용량의 <b>${(100*ch/meta.total).toFixed(1)}%</b>입니다. `
    +`이는 이 혼합 코퍼스와 LLM 기반 분야 분류 안의 기술통계이며, 두 분야 논문의 상호 인용률을 뜻하지 않습니다. `
    +`(클러스터 간 링크 ${meta.nLinks}개 전체 기준. 지도에는 읽기 좋게 가지치기한 일부만 그려집니다.)`;
}
document.querySelectorAll('#ctoggle button').forEach(b=>
  b.classList.toggle('on',b.dataset.cmode===CMODE));
document.querySelectorAll('#xtoggle button').forEach(b=>b.classList.toggle('on',b.dataset.x===XMODE));
document.querySelectorAll('#ytoggle button').forEach(b=>b.classList.toggle('on',b.dataset.y===YMODE));
document.querySelectorAll('#ftoggle button').forEach(b=>
  b.classList.toggle('on',(b.dataset.core==='1')===CORE_ONLY));
positionAll();applyEdgeStyle();renderLegend();renderTable();renderMatrix();
// #sel=<cluster id> opens with that theme selected (a slide can link the hub)
const _sm=/sel=(\d+)/.exec(location.hash||'');
if(_sm&&cById[+_sm[1]])selectCluster(+_sm[1]);

function selectCluster(c){
  Object.values(nodeEls).forEach(n=>n.classList.remove('sel'));
  nodeEls[c].classList.add('sel');
  SEL=c;FOCUS=c;NBRS=neighbours(c);applyEmphasis();applyEdgeStyle();placeLabels();
  const cl=cById[c];
  // strongest links of this cluster, as numbers (readable without the colors)
  const conn=LK.filter(L=>L.s==c||L.t==c).slice(0,5).map(L=>{
    const other=L.s==c?L.t:L.s, dir=L.s==c?'→':'←';
    return {id:other,v:L.v,dir,label:cById[other].label};});
  const connHtml=`<div class="ph">이 테마 <span class="zoomto" id="zt">확대해서 보기 →</span></div>`
    +(conn.length?
    `<div class="ph">가장 강한 연결 (인용 횟수)</div>`+
    conn.map(x=>`<div class="conn" data-go="${x.id}">`
      +`<span>${x.dir} ${esc(x.label)}</span><span class="y">${x.v}</span></div>`).join('')
    :'');
  panel.innerHTML=
    `<div class="plabel">${esc(cl.label)}</div>`+
    `<div class="pmeta">논문 ${cl.size}편 · 중앙 ${cl.median_year}년 · ${esc(cl.domain||'미분류')}`+
    ` · KRISS 논문 ${cl.kriss_n||0}편 (${pct(cl.kriss_share)})</div>`+
    `<div class="pmeta">핵심어 ${esc((cl.terms||[]).slice(0,4).join(', '))}</div>`+
    `<p class="pdesc">${esc(cl.desc||'')}</p>`+
    connHtml+
    `<div class="ph">대표 논문 (클릭 → OpenAlex 레코드)</div>`+
    cl.top.map(p=>{const has=DOSS[p.id]?'hasdoss':'';
      return `<div class="paper ${has}" data-id="${p.id}"><span>${has?'★ ':''}${esc(trunc(p.t,54))}</span>`+
        `<span class="y">${p.y||''}</span></div>`;}).join('');
  panel.querySelectorAll('.paper').forEach(el=>el.addEventListener('click',()=>selectPaper(el.dataset.id,c)));
  panel.querySelectorAll('.conn').forEach(el=>el.addEventListener('click',()=>selectCluster(+el.dataset.go)));
  const zt=document.getElementById('zt');if(zt)zt.addEventListener('click',()=>zoomTo(c,2.4));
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
