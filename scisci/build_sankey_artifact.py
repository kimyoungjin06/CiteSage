#!/usr/bin/env python3
"""Build a corpus-wide, audited cross-period citation Sankey for KRISS.

Ribbon direction is knowledge-flow direction (older cited period -> newer
citing period). The citation action therefore runs in the opposite direction.
Only direct, in-corpus, cross-period references are encoded; same-period links
and year-order anomalies are reported separately instead of being hidden.
"""

import json
from collections import Counter, defaultdict
from pathlib import Path

from viz_periods import PERIOD_LABELS, PERIODS, period_of

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data" / "corpus" / "openalex_scisci.jsonl"
OUT = ROOT / "artifacts" / "knowledge_sankey.html"
LEGACY_OUT = ROOT / "data" / "viz" / "sankey_plotly.html"

papers = {}
for line in CORPUS.open():
    record = json.loads(line)
    papers[record["id"]] = record

paper_counts = Counter()
kriss_counts = Counter()
for record in papers.values():
    period = period_of(record.get("year"))
    if period is None:
        continue
    paper_counts[period] += 1
    if record.get("source_set") == "seed_authors":
        kriss_counts[period] += 1

flows = Counter()
examples = defaultdict(list)
same_period = 0
future_year_anomaly = 0
outside_corpus = 0
for citing_id, citing in papers.items():
    citing_period = period_of(citing.get("year"))
    if citing_period is None:
        continue
    for cited_id in citing.get("referenced_works") or []:
        cited = papers.get(cited_id)
        if cited is None:
            outside_corpus += 1
            continue
        cited_period = period_of(cited.get("year"))
        if cited_period is None:
            continue
        if cited_period < citing_period:
            flows[(cited_period, citing_period)] += 1
            if len(examples[(cited_period, citing_period)]) < 5:
                examples[(cited_period, citing_period)].append({
                    "citing_id": citing_id,
                    "citing_title": citing.get("title") or citing_id,
                    "citing_year": citing.get("year"),
                    "cited_id": cited_id,
                    "cited_title": cited.get("title") or cited_id,
                    "cited_year": cited.get("year"),
                })
        elif cited_period == citing_period:
            same_period += 1
        else:
            # A reference to a record dated in a later period is not drawn as
            # historical knowledge flow. Metadata/year anomalies stay visible.
            future_year_anomaly += 1

eras = []
for index, ((start, end), label) in enumerate(zip(PERIODS, PERIOD_LABELS)):
    eras.append({
        "i": index,
        "start": start,
        "end": end,
        "label": label,
        "papers": paper_counts[index],
        "kriss": kriss_counts[index],
        "incoming": sum(value for (source, target), value in flows.items() if target == index),
        "outgoing": sum(value for (source, target), value in flows.items() if source == index),
    })

links = [{"s": source, "t": target, "v": value, "examples": examples[(source, target)]}
         for (source, target), value in sorted(flows.items())]
meta = {
    "papers": len(papers),
    "cross_period": sum(flows.values()),
    "same_period": same_period,
    "future_year_anomaly": future_year_anomaly,
    "outside_corpus": outside_corpus,
    "period_contract": [list(period) for period in PERIODS],
}
payload = json.dumps({"eras": eras, "links": links, "meta": meta}, ensure_ascii=False)

HTML = r"""<!doctype html><meta charset="utf-8">
<title>KRISS 혼합 코퍼스 — 시기 간 인용 Sankey</title>
<style>
  :root{--paper:#FBFAF7;--ink:#1B2530;--ink2:#5A6675;--muted:#8B96A3;--line:#E4E0D8;
    --panel:#F3F0EA;--panel-br:#E0DBD1;--spine:#C8792E;--link:#3F7385;
    --p0:#8C4A1E;--p1:#A95F24;--p2:#C8792E;--p3:#D99652;--p4:#E7B788}
  @media (prefers-color-scheme:dark){:root{--paper:#0F151A;--ink:#E7EDF3;--ink2:#A9B6C2;
    --muted:#6E7C8A;--line:#232D36;--panel:#141C23;--panel-br:#27323C;--spine:#E0913F;
    --link:#79AABC;--p0:#8C4A1E;--p1:#A95F24;--p2:#C8792E;--p3:#D99652;--p4:#E7B788}}
  *{box-sizing:border-box}
  body{margin:0;background:var(--paper);color:var(--ink);
    font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;line-height:1.5}
  .wrap{max-width:1480px;margin:0 auto;padding:38px 24px 60px}
  .eyebrow{font:12px ui-monospace,Menlo,monospace;letter-spacing:.14em;text-transform:uppercase;color:var(--ink2)}
  h1{font-size:clamp(26px,3.8vw,38px);line-height:1.08;letter-spacing:-.02em;margin:.3em 0 .28em}
  .lede{font-size:16px;color:var(--ink2);max-width:78ch;margin:0 0 14px}
  .contract{display:flex;gap:7px;flex-wrap:wrap;margin:0 0 16px}
  .badge{border:1px solid var(--panel-br);background:var(--panel);border-radius:999px;padding:4px 9px;
    font:11px/1.3 ui-monospace,Menlo,monospace;color:var(--ink2)}
  .controls{display:flex;gap:10px;align-items:center;margin:0 0 12px;flex-wrap:wrap}
  .toggle{display:inline-flex;border:1px solid var(--panel-br);border-radius:9px;overflow:hidden}
  .toggle button{font:13px inherit;padding:7px 13px;border:0;border-right:1px solid var(--panel-br);
    color:var(--ink2);background:var(--paper);cursor:pointer}.toggle button:last-child{border-right:0}
  .toggle button.on{background:var(--spine);color:#fff;font-weight:650}
  .insight{color:var(--ink2);font-size:13px;max-width:86ch}
  .layout{display:grid;grid-template-columns:minmax(0,3.2fr) minmax(290px,.8fr);gap:18px;align-items:start}
  @media(max-width:1050px){.layout{grid-template-columns:1fr}.panel{position:static;min-height:180px}}
  .canvas{border:1px solid var(--line);border-radius:13px;overflow:hidden;min-width:0}
  svg{display:block;width:100%;height:auto}
  .ribbon{opacity:.27;stroke:none;cursor:pointer;transition:opacity .15s}
  .ribbon:hover,.ribbon.hot{opacity:.72}.ribbon.dim{opacity:.05}
  .node{fill:var(--spine);stroke:var(--paper);stroke-width:1.5}
  .period{font:650 13px ui-monospace,Menlo,monospace;fill:var(--spine)}
  .paper-count{font-size:12px;fill:var(--ink)}
  .panel{border:1px solid var(--panel-br);background:var(--panel);border-radius:12px;
    padding:17px 19px;position:sticky;top:14px;min-height:310px}
  .panel .kicker{font:11px ui-monospace,Menlo,monospace;letter-spacing:.08em;color:var(--spine)}
  .panel h2{font-size:18px;line-height:1.25;margin:.4em 0 .4em}
  .panel p{font-size:13.5px;color:var(--ink2);margin:.3em 0 1em}
  .example{font-size:12px;border-top:1px solid var(--panel-br);padding:7px 0;color:var(--ink2)}
  .example b{color:var(--ink);font-weight:600}.example a{color:var(--link);text-decoration:none}
  details{margin-top:17px;border-top:1px solid var(--line);padding-top:12px}
  summary{font-size:13px;color:var(--link);cursor:pointer}
  table{border-collapse:collapse;width:100%;font-size:12px;margin-top:9px}
  th,td{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left}
  td.n{text-align:right;font-family:ui-monospace,monospace}
  .foot{margin-top:20px;font-size:12px;color:var(--muted);max-width:94ch;border-top:1px solid var(--line);padding-top:14px}
</style>
<div class="wrap">
  <div class="eyebrow">KRISS 7,970편 + 배경 문헌 10,882편 · Cross-period citations</div>
  <h1>후속 시기 문헌은 어느 시기의 문헌을 인용했는가</h1>
  <p class="lede">띠는 코퍼스 내부의 직접 인용을 시기 쌍으로 합친 것입니다. 화면의 왼쪽→오른쪽은
  <b>인용된 선행 시기 → 인용한 후속 시기</b>라는 지식 흐름 방향이며, 실제 인용 행위는 후속→선행입니다.</p>
  <div class="contract">
    <span class="badge">PAPERS __NP__</span><span class="badge">CROSS_PERIOD CITATIONS __NCROSS__</span>
  </div>
  <div class="controls">
    <div class="toggle" id="toggle"><button data-mode="adjacent" class="on">핵심 보기 · 인접 시기</button>
      <button data-mode="all">전체 보기 · 10개 시기쌍</button></div>
    <span class="insight" id="insight"></span>
  </div>
  <div class="layout">
    <div class="canvas"><svg id="viz"></svg></div>
    <div class="panel" id="panel"><p>띠를 가리키거나 클릭하면 시기 쌍의 정확한 횟수와 실제 인용 예시가 열립니다.</p></div>
  </div>
  <details><summary>표로 보기 — 시기 쌍 10개 전체</summary><div id="table"></div></details>
  <p class="foot">집계 단위는 OpenAlex <code>referenced_works</code>의 코퍼스 내부 직접 인용입니다.
  같은 시기 인용은 띠에서 제외하고 별도 계수했으며, 인용 논문보다 미래 연도로 기록된 139건은 연도 이상치로 제외했습니다.
  코퍼스 밖 참고문헌은 분모에 넣지 않았습니다. 띠 폭은 인용 횟수이고, 영향력·계승·인과를 뜻하지 않습니다.</p>
</div>
<script>
const D=__DATA__,NS='http://www.w3.org/2000/svg';
const svg=document.getElementById('viz'),panel=document.getElementById('panel');
const W=1000,H=600,padX=82,padY=78,barW=18;
let mode='adjacent',hotKey=null,lockedKey=null,currentLinks=[];
const colX=i=>padX+i*((W-2*padX-barW)/(D.eras.length-1));
function esc(s){return String(s||'').replace(/[&<>\"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));}
function trunc(s,n){s=String(s||'');return s.length>n?s.slice(0,n-1)+'…':s;}
function activeLinks(){return D.links.filter(l=>mode==='all'||l.t===l.s+1);}
function ribbonPath(x0,y0,x1,y1,w){const bend=Math.max(34,(x1-x0)*.43);
  return `M${x0},${y0} C${x0+bend},${y0} ${x1-bend},${y1} ${x1},${y1} `+
    `L${x1},${y1+w} C${x1-bend},${y1+w} ${x0+bend},${y0+w} ${x0},${y0+w} Z`;}
function showLink(l){hotKey=`${l.s}-${l.t}`;
  document.querySelectorAll('.ribbon').forEach(p=>{p.classList.toggle('hot',p.dataset.key===hotKey);p.classList.toggle('dim',p.dataset.key!==hotKey);});
  const s=D.eras[l.s],t=D.eras[l.t];
  panel.innerHTML=`<div class="kicker">KNOWLEDGE FLOW ${esc(s.label)} → ${esc(t.label)}</div>`+
    `<h2>${l.v.toLocaleString()}회</h2><p>후속 시기 ${esc(t.label)} 문헌이 선행 시기 ${esc(s.label)} 문헌을 인용한 횟수입니다.</p>`+
    (l.examples||[]).map(x=>`<div class="example"><b>${esc(trunc(x.citing_title,48))}</b> (${x.citing_year})<br>`+
      `→ 인용 → <a href="https://openalex.org/${x.cited_id}" target="_blank">${esc(trunc(x.cited_title,48))}</a> (${x.cited_year})</div>`).join('');}
function clearHot(){hotKey=null;document.querySelectorAll('.ribbon').forEach(p=>p.classList.remove('hot','dim'));}
function restoreHot(){
  if(lockedKey){const locked=currentLinks.find(l=>l.key===lockedKey);if(locked){showLink(locked);return;}}
  clearHot();
}
function render(){svg.innerHTML='';svg.setAttribute('viewBox',`0 0 ${W} ${H}`);svg.setAttribute('role','img');
  svg.setAttribute('aria-label','시기 간 직접 인용 Sankey; 왼쪽은 인용된 선행 시기, 오른쪽은 인용한 후속 시기');
  currentLinks=activeLinks().map(l=>({...l,key:`${l.s}-${l.t}`}));
  const links=currentLinks;
  D.eras.forEach(e=>{e._in=links.filter(l=>l.t===e.i).reduce((a,l)=>a+l.v,0);e._out=links.filter(l=>l.s===e.i).reduce((a,l)=>a+l.v,0);});
  const maxFlow=Math.max(1,...D.eras.map(e=>Math.max(e._in,e._out)));
  const unit=(H-2*padY)/maxFlow;
  D.eras.forEach(e=>{e.x=colX(e.i);e.h=Math.max(4,Math.max(e._in,e._out)*unit);e.y=(H-e.h)/2;});
  const outBy={},inBy={};D.eras.forEach(e=>{outBy[e.i]=links.filter(l=>l.s===e.i).sort((a,b)=>a.t-b.t);
    inBy[e.i]=links.filter(l=>l.t===e.i).sort((a,b)=>a.s-b.s);});
  D.eras.forEach(e=>{let y=e.y+(e.h-e._out*unit)/2;outBy[e.i].forEach(l=>{l.sy=y;y+=l.v*unit;});
    y=e.y+(e.h-e._in*unit)/2;inBy[e.i].forEach(l=>{l.ty=y;y+=l.v*unit;});});
  links.forEach(l=>{const p=document.createElementNS(NS,'path'),s=D.eras[l.s],t=D.eras[l.t];
    p.setAttribute('d',ribbonPath(s.x+barW,l.sy,t.x,l.ty,l.v*unit));p.setAttribute('class','ribbon');
    p.setAttribute('fill',`var(--p${l.s})`);p.dataset.key=l.key;
    p.addEventListener('mouseenter',()=>showLink(l));p.addEventListener('mouseleave',restoreHot);
    p.addEventListener('click',()=>{if(lockedKey===l.key){lockedKey=null;clearHot();}else{lockedKey=l.key;showLink(l);}});svg.appendChild(p);});
  D.eras.forEach(e=>{const r=document.createElementNS(NS,'rect');r.setAttribute('x',e.x);r.setAttribute('y',e.y);
    r.setAttribute('width',barW);r.setAttribute('height',e.h);r.setAttribute('rx',3);r.setAttribute('class','node');
    r.setAttribute('fill',`var(--p${e.i})`);svg.appendChild(r);
    const text=(cls,y,value)=>{const t=document.createElementNS(NS,'text');t.setAttribute('x',e.x+barW/2);t.setAttribute('y',y);
      t.setAttribute('text-anchor','middle');t.setAttribute('class',cls);t.textContent=value;svg.appendChild(t);};
    text('period',Math.max(20,e.y-28),e.label);text('paper-count',Math.max(38,e.y-11),`${e.papers.toLocaleString()}편`);});
  clearHot();}
function updateModeNote(){document.getElementById('insight').textContent=mode==='adjacent'
  ?'먼저 인접 시기 흐름만 읽습니다. 비인접 연결은 전체 보기에서 확인하세요.'
  :'비인접 시기까지 모두 표시합니다. 띠를 선택하면 정확한 횟수와 예시가 열립니다.';}
document.getElementById('toggle').addEventListener('click',ev=>{const b=ev.target.closest('button');if(!b)return;
  document.querySelectorAll('#toggle button').forEach(x=>x.classList.toggle('on',x===b));
  mode=b.dataset.mode;lockedKey=null;render();updateModeNote();});
document.getElementById('table').innerHTML='<table><thead><tr><th>인용된 선행 시기</th><th>인용한 후속 시기</th><th>직접 인용</th></tr></thead><tbody>'+
  D.links.map(l=>`<tr><td>${esc(D.eras[l.s].label)}</td><td>${esc(D.eras[l.t].label)}</td><td class="n">${l.v.toLocaleString()}</td></tr>`).join('')+'</tbody></table>';
updateModeNote();render();
</script>
"""

OUT.parent.mkdir(parents=True, exist_ok=True)
rendered = (HTML.replace("__DATA__", payload)
            .replace("__NP__", f"{meta['papers']:,}")
            .replace("__NCROSS__", f"{meta['cross_period']:,}"))
OUT.write_text(rendered)
# Retain the historical filename for downstream links, but keep its contents
# identical to the audited KRISS artifact rather than the old SciSci snapshot.
LEGACY_OUT.write_text(rendered)
print(f"wrote {OUT}: {len(eras)} periods, {len(links)} flows, "
      f"{meta['cross_period']:,} cross-period citations")
