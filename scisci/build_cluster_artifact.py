#!/usr/bin/env python3
"""Hierarchical micro-cluster map: themes laid out by similarity, sized by papers,
colored by a swappable encoding (domain / median year / KRISS share); inter-cluster
citation flow as arrows whose width carries strength. Click a cluster -> its papers
and its strongest links; click a paper -> its grounded dossier else OpenAlex.
A 4x4 domain flow matrix summarizes what cites what across fields."""
import json
from pathlib import Path

try:
    from scisci.artifact_html import write_artifact
except ModuleNotFoundError:  # direct: python scisci/build_cluster_artifact.py
    from artifact_html import write_artifact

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

# This is a reviewed error in the current observed snapshot, not a topic-based
# exclusion rule.  Keep the exact anchor fail-closed so a future clean rebuild
# cannot silently carry this status onto a different cluster.
SOURCE_ERROR_ANCHORS = {
    0: {
        "label": "대중교통 시스템 개선",
        "size": 478,
        "top_id": "W591077760",
    }
}
_clusters = []
for _cluster in CV["clusters"]:
    _cluster = dict(_cluster)
    _anchor = SOURCE_ERROR_ANCHORS.get(_cluster["c"])
    if _anchor:
        _top_ids = {paper["id"] for paper in _cluster.get("top", [])}
        if (
            _cluster.get("label") != _anchor["label"]
            or _cluster.get("size") != _anchor["size"]
            or _anchor["top_id"] not in _top_ids
        ):
            raise ValueError(
                "reviewed source-error cluster no longer matches the observed snapshot; "
                "inspect the rebuilt corpus before updating SOURCE_ERROR_ANCHORS"
            )
        _cluster["source_status"] = "SOURCE_IDENTITY_ERROR"
    else:
        _cluster["source_status"] = "OBSERVED_UNREVIEWED"
    _clusters.append(_cluster)

if set(SOURCE_ERROR_ANCHORS) - {cluster["c"] for cluster in CV["clusters"]}:
    raise ValueError("reviewed source-error cluster is missing from the observed snapshot")

payload = json.dumps({"clusters": _clusters, "links": CV["links"],
                      "dossiers": DOSS, "matrix": MAT, "domOrder": DOM_ORDER,
                      "status": {
                          "sourceIdentity": "FAIL",
                          "sourceErrorClusterIds": sorted(SOURCE_ERROR_ANCHORS),
                          "cleanRebuild": "NOT_RUN",
                      },
                      "matMeta": {"nLinks": len(FULL["links"]), "total": _tot,
                                  "intraPct": round(100 * _intra / max(1, _tot))}},
                     ensure_ascii=False)

HTML = r"""<title>KRISS 연구자 시드 문헌과 배경 문헌의 연구 테마 지도</title>
<style>
  :root{--paper:#FBFAF7;--ink:#1B2530;--ink2:#5A6675;--muted:#8B96A3;--line:#E4E0D8;
    --panel:#F3F0EA;--panel-br:#E0DBD1;--spine:#C8792E;--edge:#B9A88F;--link:#3F7385;
    --chip:#EFEAE1;--chip-br:#DED7CB;--ext:#5E7A86;--fail:#A84640;--fail-bg:#F8E9E6;
    --c0:#F0DCC2;--c1:#E7B788;--c2:#D4924E;--c3:#B9702B;--c4:#8C4A1E;
    --s1:#2a78d6;--s2:#eb6834;--s3:#1baf7a;--s0:#B4AEA3;
    --b0:#cde2fb;--b1:#9ec5f4;--b2:#5598e7;--b3:#2a78d6;--b4:#184f95;}
  @media (prefers-color-scheme:dark){:root{--paper:#0F151A;--ink:#E7EDF3;--ink2:#A9B6C2;
    --muted:#6E7C8A;--line:#232D36;--panel:#141C23;--panel-br:#27323C;--spine:#E0913F;
    --edge:#6B7A88;--link:#79AABC;--chip:#18212A;--chip-br:#2A3540;--ext:#6FA0B0;
    --fail:#E17A72;--fail-bg:#2C1C1C;
    --c0:#5A4526;--c1:#7A5628;--c2:#A56A2C;--c3:#C8843A;--c4:#E0A05A;}}
  :root[data-theme="light"]{--paper:#FBFAF7;--ink:#1B2530;--ink2:#5A6675;--muted:#8B96A3;
    --line:#E4E0D8;--panel:#F3F0EA;--panel-br:#E0DBD1;--spine:#C8792E;--edge:#B9A88F;--link:#3F7385;
    --chip:#EFEAE1;--chip-br:#DED7CB;--ext:#5E7A86;--fail:#A84640;--fail-bg:#F8E9E6;
    --c0:#F0DCC2;--c1:#E7B788;--c2:#D4924E;--c3:#B9702B;--c4:#8C4A1E;
    /* categorical slots 1-3 (validated all-pairs vs this surface) + neutral 기타 */
    --s1:#2a78d6;--s2:#eb6834;--s3:#1baf7a;--s0:#B4AEA3;
    /* second sequential ramp (blue), for KRISS share */
    --b0:#cde2fb;--b1:#9ec5f4;--b2:#5598e7;--b3:#2a78d6;--b4:#184f95;}
  :root[data-theme="dark"]{--paper:#0F151A;--ink:#E7EDF3;--ink2:#A9B6C2;--muted:#6E7C8A;
    --line:#232D36;--panel:#141C23;--panel-br:#27323C;--spine:#E0913F;--edge:#6B7A88;--link:#79AABC;
    --chip:#18212A;--chip-br:#2A3540;--ext:#6FA0B0;--fail:#E17A72;--fail-bg:#2C1C1C;
    --c0:#5A4526;--c1:#7A5628;--c2:#A56A2C;--c3:#C8843A;--c4:#E0A05A;
    --s1:#3987e5;--s2:#d95926;--s3:#199e70;--s0:#5A6472;
    --b0:#184f95;--b1:#256abf;--b2:#3987e5;--b3:#86b6ef;--b4:#cde2fb;}
  *{box-sizing:border-box}
  body{margin:0;background:var(--paper);color:var(--ink);font-family:inherit;line-height:1.5}
  .wrap{max-width:1280px;margin:0 auto;padding:36px 22px 56px}
  .eyebrow{font-family:inherit;font-size:12px;letter-spacing:.14em;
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
  .axnote{font-family:inherit;font-size:11px;fill:var(--muted);
    paint-order:stroke;stroke:var(--paper);stroke-width:3px;stroke-linejoin:round}
  .legend{display:flex;gap:16px;flex-wrap:wrap;font-size:12px;color:var(--ink2);align-items:center;margin-bottom:12px}
  .ramp{display:flex;align-items:center;gap:5px}
  .ramp i{width:16px;height:10px;border-radius:2px;display:inline-block}
  .ctrls{display:flex;gap:9px;align-items:center;flex-wrap:wrap;margin:0 0 12px}
  .primary-tools{display:flex;gap:9px;align-items:center;flex-wrap:wrap;margin-bottom:10px}
  .ctrl-lab{font-family:inherit;font-size:11px;letter-spacing:.08em;
    color:var(--muted);text-transform:uppercase}
  .ctrls .toggle{margin:0}
  .primary-tools .toggle{margin:0}
  .view-settings{margin:0 0 12px;border:1px solid var(--line);border-radius:9px;padding:0 10px}
  .view-settings summary{cursor:pointer;color:var(--link);font-size:13px;padding:8px 0}
  .view-settings .ctrls{padding:2px 0 10px;margin:0}
  .alert{border-left:4px solid var(--fail);background:var(--fail-bg);border-radius:8px;
    padding:10px 13px;margin:10px 0 14px;color:var(--ink);font-size:13px;max-width:90ch}
  .alert strong{color:var(--fail)}
  .key{display:inline-flex;align-items:center;gap:5px}
  .key i{width:11px;height:11px;border-radius:50%;display:inline-block}
  .tblwrap{margin-top:18px;border-top:1px solid var(--line);padding-top:12px}
  .tblwrap summary{font-size:13px;color:var(--link);cursor:pointer}
  .tbl{width:100%;border-collapse:collapse;font-size:12px;margin-top:10px}
  .tbl th,.tbl td{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left}
  .tbl th{color:var(--ink2);font-weight:600;white-space:nowrap}
  .tbl td.n{font-family:inherit;text-align:right;font-variant-numeric:tabular-nums}
  .tbl tr:hover td{background:var(--panel)}
  .tbl tr.source-error td{background:var(--fail-bg)}
  .status-badge{display:inline-flex;border:1px solid var(--fail);color:var(--fail);border-radius:99px;
    padding:1px 7px;font-size:11px;font-weight:650;white-space:nowrap}
  .dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px;vertical-align:baseline}
  .mapcol{display:flex;flex-direction:column;min-width:0}
  .canvas-wrap{border:1px solid var(--line);border-radius:12px;overflow:hidden}
  .mobile-theme-picker{display:none}
  .mobile-theme-picker label{font-size:13px;font-weight:700;color:var(--ink)}
  .mobile-theme-picker select{width:100%;min-height:48px;border:1px solid var(--panel-br);
    border-radius:9px;background:var(--paper);color:var(--ink);font:inherit;font-size:14px;padding:9px 36px 9px 12px}
  .picker-note{font-size:12px;color:var(--ink2);margin:0}
  svg{display:block;width:100%;height:auto}
  /* halo: labels sit over saturated fills once color encodes a category, so give
     each one a surface-colored outline instead of tinting the text itself */
  .clab{font-size:10.5px;fill:var(--ink);pointer-events:none;font-weight:600;
    paint-order:stroke;stroke:var(--paper);stroke-width:3.2px;stroke-linejoin:round}
  .cedge{stroke:var(--edge);fill:none;opacity:.16;stroke-linecap:round}
  .cnode{cursor:pointer;stroke:var(--paper);stroke-width:1.5;transition:cx .6s cubic-bezier(.4,0,.2,1),cy .6s cubic-bezier(.4,0,.2,1)}
  .cnode.sel{stroke:var(--ink);stroke-width:2.5}
  .cnode.nb{stroke:var(--spine);stroke-width:2.5}
  .cnode.source-error{stroke:var(--fail);stroke-width:3;stroke-dasharray:5 3}
  .cnode.source-error.sel{stroke:var(--ink);stroke-width:3.5;stroke-dasharray:none}
  .cnode.dim{opacity:.15}
  .cnode{transition:opacity .25s,cx .6s cubic-bezier(.4,0,.2,1),cy .6s cubic-bezier(.4,0,.2,1)}
  .clab.hot{font-weight:800}
  .zoomto{color:var(--link);cursor:pointer;text-transform:none;letter-spacing:0}
  .zoomto:hover{text-decoration:underline}
  #ztoggle button{min-width:34px;font-size:14px;line-height:1}
  .cedge{transition:opacity .3s,d .6s cubic-bezier(.4,0,.2,1)}
  @media (prefers-reduced-motion:reduce){.cnode,.cedge{transition:none}}
  [hidden]{display:none!important}
  .panel{border:1px solid var(--panel-br);background:var(--panel);border-radius:12px;
    padding:18px 20px;margin-top:16px;display:grid;grid-template-columns:minmax(220px,.8fr) minmax(340px,1.2fr);
    column-gap:28px;align-items:start}
  .panel .panel-head{grid-column:1}
  .panel .panel-body{grid-column:2;grid-row:1}
  @media (max-width:780px){
    .mobile-theme-picker{display:grid;gap:6px;margin:0 0 10px}
    .panel{grid-template-columns:1fr}.panel .panel-head,.panel .panel-body{grid-column:1;grid-row:auto}
  }
  .plabel{font-size:19px;font-weight:720;line-height:1.2;margin:.1em 0 .3em}
  .pmeta{font-family:inherit;font-size:11.5px;color:var(--muted);margin-bottom:10px}
  .pdesc{font-size:14px;color:var(--ink);margin:0 0 14px}
  .ph{font-family:inherit;font-size:11px;letter-spacing:.06em;color:var(--ink2);margin:12px 0 5px}
  .paper{font-size:12.5px;padding:5px 9px;border:1px solid var(--chip-br);background:var(--chip);
    border-radius:7px;cursor:pointer;margin-bottom:5px;display:flex;justify-content:space-between;gap:8px}
  .paper:hover{border-color:var(--spine)}
  .paper .y{font-family:inherit;color:var(--muted);font-size:11px;flex:none}
  .paper.hasdoss{border-left:3px solid var(--spine)}
  .conn{font-size:12.5px;padding:5px 9px;border:1px solid var(--chip-br);background:var(--chip);
    border-radius:7px;cursor:pointer;margin-bottom:5px;display:flex;justify-content:space-between;gap:8px}
  .conn:hover{border-color:var(--spine)}
  .conn .y{font-family:inherit;color:var(--ink2);font-size:11.5px;
    font-variant-numeric:tabular-nums;flex:none}
  .mat{margin-top:10px;padding:8px 0}
  .matrix-view{margin-top:18px;border-top:1px solid var(--line);padding-top:12px}
  .matrix-view summary{font-size:13px;color:var(--link);cursor:pointer}
  .mat h3{font-size:15px;margin:0 0 3px}
  .mat p{font-size:12.5px;color:var(--ink2);margin:0 0 10px;max-width:78ch}
  table.flow{border-collapse:collapse;font-size:12px}
  table.flow th{color:var(--ink2);font-weight:600;padding:5px 9px;text-align:left;white-space:nowrap}
  table.flow th.col{text-align:center}
  table.flow td{padding:6px 9px;text-align:right;font-family:inherit;
    font-variant-numeric:tabular-nums;border:2px solid var(--paper);border-radius:3px}
  table.flow td.diag{font-weight:700}
  .dossbox{margin-top:12px;border-top:1px dashed var(--panel-br);padding-top:12px}
  .dossbox h4{margin:.2em 0 .4em;font-size:14px}
  .narr{font-size:13.5px;line-height:1.6}
  .cite{color:var(--link);font-family:inherit;font-size:.78em;vertical-align:.3em;
    text-decoration:none;cursor:pointer}
  .cite:hover{text-decoration:underline}
  .back{font-size:12px;color:var(--link);cursor:pointer;margin-bottom:8px;display:inline-block}
  .empty{color:var(--muted);font-size:14px}
  .foot{margin-top:20px;font-size:12px;color:var(--muted);max-width:82ch;border-top:1px solid var(--line);padding-top:14px}
  :focus-visible{outline:2px solid var(--spine);outline-offset:2px}
</style>
<div class="wrap">
  <div class="eyebrow">KRISS 연구자 시드 문헌 7,970편 + 배경 문헌 10,882편 · 분석 문헌 전체</div>
  <h1>KRISS 연구자 시드 문헌과 배경 문헌의 연구 테마 지도</h1>
  <p class="lede">분석 문헌 __NPAPERS__편을 <b>__NCLUSTERS__개 연구 테마</b>로 묶었습니다.
  위치는 주제 유사도, 원 면적은 논문 수를 나타냅니다. 색상 기준은 분야·중앙 연도·KRISS 시드 문헌 비중으로
  전환할 수 있습니다. 처음에는 전체 지형과 큰 테마의 이름만 보입니다. 군집을 선택하면 그 군집에 직접 닿은
  표시용 인용 연결과 대표 논문을 아래에서 확인할 수 있습니다.</p>
  <div class="alert"><strong>출처 식별 오류 발견</strong> · 교통 분야 문헌으로 이루어진 군집 1개를
  지도에서 숨기지 않습니다. 출처 정제와 전체 재구축이 끝나기 전의 관측 스냅샷입니다.</div>
  <div class="primary-tools">
    <span class="ctrl-lab">색</span>
    <div class="toggle" id="ctoggle" role="tablist">
      <button data-cmode="domain" class="on">분야</button>
      <button data-cmode="year">중앙 연도</button>
      <button data-cmode="kriss">KRISS 시드 문헌 비중</button>
    </div>
  </div>
  <details class="view-settings">
    <summary>보기 설정</summary>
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
      <span class="ctrl-lab">확대</span>
      <div class="toggle" id="ztoggle">
        <button data-z="out" title="축소">−</button>
        <button data-z="in" title="확대">+</button>
        <button data-z="reset">전체 보기</button>
      </div>
    </div>
  </details>
  <div class="legend" id="legend"></div>
  <div class="mapcol">
    <div class="mobile-theme-picker">
      <label for="theme-picker">연구 테마 선택</label>
      <select id="theme-picker" aria-describedby="theme-picker-note">
        <option value="">40개 테마에서 선택하세요</option>
      </select>
      <p class="picker-note" id="theme-picker-note">출처 오류가 발견된 테마를 먼저 표시합니다. 선택하면 지도 아래에 연결과 대표 논문이 열립니다.</p>
    </div>
    <div class="canvas-wrap"><svg id="viz"></svg></div>
    <section class="panel" id="panel" hidden aria-live="polite"></section>
    <details class="matrix-view">
      <summary>분야 간 인용 집계 보기</summary>
      <div class="mat">
        <h3>분야 간 인용 연결</h3>
        <p id="matnote"></p>
        <div id="mat"></div>
      </div>
    </details>
  </div>
  <details class="tblwrap">
    <summary>40개 연구 테마를 표로 보기</summary>
    <div id="tbl"></div>
  </details>
  <p class="foot">방법: bge-m3 임베딩 기반 k-means로 __NCLUSTERS__개 세부 주제 군집을 구성했습니다.
  분야·이름·설명은 대표 논문을 바탕으로 언어 모델(LLM)이 만든 탐색용 분류입니다. 처음에는 논문 수
  상위 12개와 출처 오류 군집의 이름만 표시합니다. 화살표는 인용된 문헌의 군집에서 인용한 문헌의 군집으로
  향하며, 군집을 선택한 뒤에만 그 군집에 직접 닿은 표시용 연결을 보여줍니다. 이는 전체 군집 간 연결을
  모두 뜻하지 않으며 출판연도 순서를 보정하지 않은 기록된 직접 인용 집계입니다. 논문을 선택하면
  OpenAlex 레코드가 열립니다.</p>
</div>
<script>
const D=__DATA__; const NS='http://www.w3.org/2000/svg';
const svg=document.getElementById('viz'), panel=document.getElementById('panel');
const CL=D.clusters, DOSS=D.dossiers;
const cById={}; CL.forEach(c=>cById[c.c]=c);
const W=1160,H=640,pad=70;
const X=v=>pad+v*(W-2*pad), Y=v=>pad+v*(H-2*pad);
// Area is proportional to paper count: r = R*sqrt(s/smax), no constant term —
// a constant flattens the ratio (8x papers used to read as 2x radius).
const smax=Math.max(...CL.map(c=>c.size)), rOf=s=>38*Math.sqrt(s/smax);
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
const isSourceError=c=>c.source_status==='SOURCE_IDENTITY_ERROR';
function fillOf(c){
  if(isSourceError(c)) return 'var(--fail)';
  if(CMODE==='domain') return `var(${DOMVAR[c.domain]||'--s0'})`;
  if(CMODE==='year')   return `var(${RAMP[binOf(c.median_year,yearCuts)]})`;
  return `var(${BRAMP[binOf(c.kriss_share||0,krissCuts)]})`;
}
const pct=v=>Math.round((v||0)*100)+'%';
const themePicker=document.getElementById('theme-picker');
const pickerClusters=[...CL].sort((a,b)=>
  Number(isSourceError(b))-Number(isSourceError(a))||b.size-a.size||a.label.localeCompare(b.label));
themePicker.innerHTML='<option value="">40개 테마에서 선택하세요</option>'+pickerClusters.map(c=>
  `<option value="${c.c}">${isSourceError(c)?'출처 오류 · ':''}${esc(c.label)} · 논문 ${c.size.toLocaleString()}편</option>`
).join('');
themePicker.addEventListener('change',()=>{
  if(themePicker.value===''){clearSel();return;}
  selectCluster(+themePicker.value);
  panel.scrollIntoView({block:'nearest'});
});

// ---- three layouts: normalized (nx,ny) in [0,1] per cluster ----
function norm(vals){const lo=Math.min(...vals),hi=Math.max(...vals);return v=>(v-lo)/(hi-lo+1e-9);}
const nYear=norm(CL.map(c=>c.median_year));
const nCC=norm(CL.map(c=>Math.log(1+(c.tot_cc||0))));
const LCC=c=>Math.log(1+(c.tot_cc||0));
function computeLayout(){
  const P={}, V=CL;
  CL.forEach(c=>P[c.c]=[
    XMODE==='year'?nYear(c.median_year):c.x,
    YMODE==='impact'?1-nCC(LCC(c)):c.y]);
  // Renormalize the complete observed set. Source-error clusters stay visible;
  // correction happens in a clean rebuild, never through a display filter.
  for(const i of [0,1]){
    const vals=V.map(c=>P[c.c][i]), lo=Math.min(...vals), hi=Math.max(...vals);
    if(hi-lo>1e-9)V.forEach(c=>P[c.c][i]=(P[c.c][i]-lo)/(hi-lo));
  }
  // overlap resolution in pixel space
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
svg.setAttribute('aria-label','KRISS 연구자 시드 문헌과 배경 문헌의 연구 테마 지도');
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
// The overview contains no paths. Selecting one cluster reveals only the pruned
// map links directly incident to that exact cluster, matching selection and display.
const LK=D.links.filter(L=>cById[L.s]&&cById[L.t]).sort((a,b)=>b.v-a.v);
const vMax=Math.max(...LK.map(L=>L.v));
const wOf=v=>0.5+4.0*Math.sqrt(v/vMax);
const opOf=v=>0.20+0.50*Math.sqrt(v/vMax);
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
let SEL=null;
function applyEdgeStyle(){
  edgeEls.forEach(e=>{
    const rel=SEL!=null&&(e.dataset.s==SEL||e.dataset.t==SEL);
    e.style.display=rel?'':'none';
    e.style.opacity=rel?Math.max(.55,opOf(+e.dataset.v)):0;
  });
}
// nodes
const nodeEls={}, labelEls={}, gEls={};
CL.forEach(c=>{
  const g=document.createElementNS(NS,'g');gEls[c.c]=g;
  const ci=document.createElementNS(NS,'circle');
  ci.setAttribute('r',rOf(c.size));
  ci.setAttribute('fill',fillOf(c));ci.setAttribute('class',`cnode${isSourceError(c)?' source-error':''}`);
  // native tooltip: identity without a click, for the small unlabeled clusters
  const tt=document.createElementNS(NS,'title');
  tt.textContent=`${c.label} — 논문 ${c.size}편 · 중앙 ${c.median_year}년`
    +` · ${c.domain||'미분류'} · KRISS ${pct(c.kriss_share)}`
    +(isSourceError(c)?' · 서지 출처 오류가 발견된 군집':'');
  ci.appendChild(tt);
  ci.setAttribute('tabindex','0');
  ci.addEventListener('click',()=>selectCluster(c.c));
  ci.addEventListener('keydown',e=>{if(e.key==='Enter')selectCluster(c.c);});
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
  CL.forEach(c=>{const ci=nodeEls[c.c];ci.setAttribute('cx',px(c.c));ci.setAttribute('cy',py(c.c));});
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
  // With a selection, label that cluster and its neighbours. In the overview,
  // cap the reading burden at the 12 largest clusters plus every error cluster.
  const overviewIds=new Set([...CL].sort((a,b)=>b.size-a.size).slice(0,12).map(c=>c.c));
  let order=CL;
  if(SEL!=null)order=order.filter(c=>c.c===SEL||NBRS.has(c.c))
    .sort((a,b)=>(a.c===SEL?1e9:NBRS.get(a.c)||0)<(b.c===SEL?1e9:NBRS.get(b.c)||0)?1:-1);
  else order=order.filter(c=>overviewIds.has(c.c)||isSourceError(c)).sort((a,b)=>b.size-a.size);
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
function xOfYear(yr){const V=CL.map(c=>c.median_year);
  const lo=Math.min(...V),hi=Math.max(...V);return (yr-lo)/(hi-lo+1e-9);}
function yOfCC(cc){const V=CL.map(LCC);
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
    const V=CL.map(c=>c.median_year);
    const lo=Math.min(...V),hi=Math.max(...V);
    const step=(hi-lo)>24?10:((hi-lo)>9?5:2);
    for(let yr=Math.ceil(lo/step)*step;yr<=hi;yr+=step){
      const x=S(xOfYear(yr));if(!inX(x))continue;
      tick(x,pad-10,x,H-pad+6);tlabel(x,H-pad+21,String(yr));
    }
    tlabel(W/2,H-8,'발표 연도 (군집 중앙값) →');
  }
  if(YMODE==='impact'){
    const V=CL.map(c=>c.tot_cc||0);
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
  const sizeNote='<span>원 면적 = 논문 수</span>'
    +'<span>연결선 = 선택한 군집에 직접 닿은 표시용 인용</span>'
    +`<span class="key"><i style="background:var(--fail)"></i>서지 출처 오류 군집 (${D.status.sourceErrorClusterIds.length})</span>`;
  if(CMODE==='domain'){
    const present=DOMS.filter(d=>CL.some(c=>c.domain===d));
    L.innerHTML=present.map(d=>{const n=CL.filter(c=>c.domain===d).length;
      return `<span class="key"><i style="background:var(${DOMVAR[d]})"></i>${d} (${n})</span>`;}).join('')
      +sizeNote;
  }else if(CMODE==='year'){
    L.innerHTML=`<span class="ramp">중앙 연도 ${RAMP.map(v=>`<i style="background:var(${v})"></i>`).join('')}`
      +` ${yMin} → ${yMax}</span>`+sizeNote;
  }else{
    L.innerHTML=`<span class="ramp">KRISS 시드 문헌 비중 ${BRAMP.map(v=>`<i style="background:var(${v})"></i>`).join('')}`
      +` ${pct(Math.min(...CL.map(c=>c.kriss_share||0)))} → ${pct(Math.max(...CL.map(c=>c.kriss_share||0)))}</span>`
      +sizeNote;
  }
}
function renderTable(){
  const rows=[...CL].sort((a,b)=>b.size-a.size).map(c=>
    `<tr class="${isSourceError(c)?'source-error':''}"><td><span class="dot" style="background:${fillOf(c)}"></span>${esc(c.label)}</td>`
    +`<td>${esc(c.domain||'—')}</td><td class="n">${c.size}</td>`
    +`<td class="n">${c.median_year}</td><td class="n">${pct(c.kriss_share)}</td>`
    +`<td class="n">${(c.tot_cc||0).toLocaleString()}</td>`
    +`<td>${isSourceError(c)?'<span class="status-badge">출처 오류</span>':'—'}</td></tr>`).join('');
  document.getElementById('tbl').innerHTML=
    `<table class="tbl"><thead><tr><th>테마</th><th>분야</th><th>논문</th>`
    +`<th>중앙 연도</th><th>KRISS 시드 문헌</th><th>인용된 횟수</th><th>상태</th></tr></thead><tbody>${rows}</tbody></table>`;
}
document.getElementById('ztoggle').addEventListener('click',ev=>{
  const b=ev.target.closest('button');if(!b)return;
  if(b.dataset.z==='reset'){clearSel();zoomReset();}
  else zoomAt(W/2,H/2,b.dataset.z==='in'?1.4:1/1.4);
});
function clearSel(){SEL=null;NBRS=new Map();themePicker.value='';applyEmphasis();applyEdgeStyle();placeLabels();
  panel.hidden=true;panel.innerHTML='';}
svg.addEventListener('click',ev=>{if(!ev.target.classList.contains('cnode')&&SEL!=null&&!drag)clearSel();});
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
    `행 = 인용된 문헌의 군집, 열 = 인용한 문헌의 군집. 출판연도 순서를 보정하지 않은 기록된 직접 인용 집계입니다. `
    +`대각선이 같은 분야 내부 흐름입니다 — `
    +`전체의 <b>${meta.intraPct}%</b>. 특히 <b>화학·분석 ↔ 측정표준·물리</b>는 양방향 합쳐 `
    +`${ch.toLocaleString()}회이며, 전체 군집 간 인용량의 <b>${(100*ch/meta.total).toFixed(1)}%</b>입니다. `
    +`이는 이 분석 문헌 집합과 언어 모델(LLM) 기반 분야 분류 안의 기술통계이며, 두 분야 논문의 상호 인용률을 뜻하지 않습니다. `
    +`서지 출처 오류가 발견된 군집 1개도 집계에 포함되므로 정제 재구축 전 잠정값입니다. `
    +`(군집 간 연결 ${meta.nLinks}개 전체 기준. 지도에서는 군집 선택 뒤 직접 닿은 표시용 연결만 보여줍니다.)`;
}
document.querySelectorAll('#ctoggle button').forEach(b=>
  b.classList.toggle('on',b.dataset.cmode===CMODE));
document.querySelectorAll('#xtoggle button').forEach(b=>b.classList.toggle('on',b.dataset.x===XMODE));
document.querySelectorAll('#ytoggle button').forEach(b=>b.classList.toggle('on',b.dataset.y===YMODE));
positionAll();applyEdgeStyle();renderLegend();renderTable();renderMatrix();
// #sel=<cluster id> opens with that theme selected (a slide can link the hub)
const _sm=/sel=(\d+)/.exec(location.hash||'');
if(_sm&&cById[+_sm[1]])selectCluster(+_sm[1]);
// The first layout can run while the fallback font is still active. Once the
// local webfont is ready, discard every cached width and place labels again.
if(document.fonts&&document.fonts.ready){document.fonts.ready.then(()=>{
  CL.forEach(c=>{delete c._lw;});placeLabels();drawAxis();
});}

function selectCluster(c){
  Object.values(nodeEls).forEach(n=>n.classList.remove('sel'));
  nodeEls[c].classList.add('sel');
  themePicker.value=String(c);
  SEL=c;NBRS=neighbours(c);applyEmphasis();applyEdgeStyle();placeLabels();
  const cl=cById[c];
  // strongest links of this cluster, as numbers (readable without the colors)
  const conn=LK.filter(L=>L.s==c||L.t==c).slice(0,5).map(L=>{
    const other=L.s==c?L.t:L.s, dir=L.s==c?'→':'←';
    return {id:other,v:L.v,dir,label:cById[other].label};});
  const connHtml=`<div class="ph">이 테마 <span class="zoomto" id="zt">확대해서 보기 →</span></div>`
    +(conn.length?
    `<div class="ph">인용이 많은 직접 연결 5개</div>`+
    `<p class="pmeta">표시 방향은 인용된 문헌의 군집 → 인용한 문헌의 군집입니다.</p>`+
    conn.map(x=>`<div class="conn" data-go="${x.id}">`
      +`<span>${x.dir} ${esc(x.label)}</span><span class="y">${x.v}</span></div>`).join('')
    :'<p class="pmeta">이 지도용 연결 데이터에는 이 군집에 직접 닿은 인용 연결이 없습니다.</p>');
  const sourceErrorHtml=isSourceError(cl)
    ?`<div class="alert"><strong>서지 출처 오류가 발견된 군집</strong> · 교통 분야 문헌이 계량학 학술지 문헌으로 잘못 식별된 사례입니다. 정제 재구축 전에는 KRISS 연구 테마로 해석하지 않습니다.</div>`:'';
  panel.hidden=false;
  panel.innerHTML=
    `<div class="panel-head">${sourceErrorHtml}<div class="plabel">${esc(cl.label)}</div>`+
    `<div class="pmeta">논문 ${cl.size}편 · 중앙 ${cl.median_year}년 · ${esc(cl.domain||'미분류')}`+
    ` · KRISS 시드 문헌 ${cl.kriss_n||0}편 (${pct(cl.kriss_share)})</div>`+
    `<div class="pmeta">핵심어 ${esc((cl.terms||[]).slice(0,4).join(', '))}</div>`+
    `<p class="pdesc">${esc(cl.desc||'')}</p></div>`+
    `<div class="panel-body">${connHtml}`+
    `<div class="ph">대표 논문 (선택하면 OpenAlex 논문 정보 열기)</div>`+
    cl.top.map(p=>{const has=DOSS[p.id]?'hasdoss':'';
      return `<div class="paper ${has}" data-id="${p.id}"><span>${has?'★ ':''}${esc(trunc(p.t,54))}</span>`+
        `<span class="y">${p.y||''}</span></div>`;}).join('')+`</div>`;
  panel.querySelectorAll('.paper').forEach(el=>el.addEventListener('click',()=>selectPaper(el.dataset.id,c)));
  panel.querySelectorAll('.conn').forEach(el=>el.addEventListener('click',()=>selectCluster(+el.dataset.go)));
  const zt=document.getElementById('zt');if(zt)zt.addEventListener('click',()=>zoomTo(c,2.4));
}
function selectPaper(id,fromC){
  const d=DOSS[id];
  if(!d){window.open('https://openalex.org/'+id,'_blank');return;}
  const meta=paperMeta(id);
  panel.innerHTML=
    `<div class="panel-head"><span class="back" id="bk">← 군집으로 돌아가기</span>`+
    `<div class="plabel" style="font-size:16px">${esc(meta.t)}</div>`+
    `<div class="pmeta">${esc((meta.a||[]).join(', '))} ${meta.y?'· '+meta.y:''} · 선행 ${d.n_parents}/후속 ${d.n_children}</div></div>`+
    `<div class="panel-body"><div class="dossbox"><div class="narr">${linkCites(d.narrative)}</div>`+
    (d.parents.length?`<div class="ph">↑ 딛고 선 것</div>`+d.parents.map(refRow).join(''):'')+
    (d.children.length?`<div class="ph">↓ 이어짐</div>`+d.children.map(refRow).join(''):'')+
    `</div><a class="cite" href="https://openalex.org/${id}" target="_blank">OpenAlex ↗</a></div>`;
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
fragment = (
    HTML.replace("__DATA__", payload)
    .replace("__NPAPERS__", f"{sum(c.get('size', 0) for c in _cl):,}")
    .replace("__NCLUSTERS__", str(len(_cl)))
    .replace("__Y0__", str(min(_years)))
    .replace("__Y1__", str(max(_years)))
)
write_artifact(OUT, fragment)
print(f"wrote {OUT}: {len(CV['clusters'])} clusters, {len(CV['links'])} flows")
