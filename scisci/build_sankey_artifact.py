#!/usr/bin/env python3
"""Build an honest period-citation composition view and a secondary raw Sankey.

The public question is comparative: for each later period, what share of valid
in-corpus cross-period citations points to each earlier period?  Raw citation
counts remain available in a secondary all-pairs flow and table.  Same-period,
outside-corpus, and year-anomaly references are separate denominators.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

try:
    from scisci.artifact_html import write_artifact
except ModuleNotFoundError:  # direct: python scisci/build_sankey_artifact.py
    from artifact_html import write_artifact
from viz_periods import PERIOD_LABELS, PERIODS, period_of


ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data/corpus/openalex_scisci.jsonl"
OUT = ROOT / "artifacts/knowledge_sankey.html"
DATA_OUT = ROOT / "data/viz/period_citation_composition.json"
LEGACY_OUT = ROOT / "data/viz/sankey_plotly.html"

papers = {}
for line in CORPUS.open():
    record = json.loads(line)
    papers[record["id"]] = record

paper_counts = Counter()
for record in papers.values():
    period = period_of(record.get("year"))
    if period is not None:
        paper_counts[period] += 1

flows: Counter[tuple[int, int]] = Counter()
examples: dict[tuple[int, int], list[dict]] = defaultdict(list)
same_by_citing = Counter()
outside_by_citing = Counter()
future_by_citing = Counter()
missing_year_by_citing = Counter()

for citing_id, citing in papers.items():
    citing_period = period_of(citing.get("year"))
    if citing_period is None:
        continue
    for cited_id in citing.get("referenced_works") or []:
        cited = papers.get(cited_id)
        if cited is None:
            outside_by_citing[citing_period] += 1
            continue
        cited_period = period_of(cited.get("year"))
        if cited_period is None:
            missing_year_by_citing[citing_period] += 1
            continue
        if cited_period < citing_period:
            flows[(cited_period, citing_period)] += 1
            if len(examples[(cited_period, citing_period)]) < 5:
                examples[(cited_period, citing_period)].append(
                    {
                        "citing_id": citing_id,
                        "citing_title": citing.get("title") or citing_id,
                        "citing_year": citing.get("year"),
                        "cited_id": cited_id,
                        "cited_title": cited.get("title") or cited_id,
                        "cited_year": cited.get("year"),
                    }
                )
        elif cited_period == citing_period:
            same_by_citing[citing_period] += 1
        else:
            future_by_citing[citing_period] += 1

links = [
    {"s": source, "t": target, "v": value, "examples": examples[(source, target)]}
    for (source, target), value in sorted(flows.items())
]

composition = []
for target in range(1, len(PERIODS)):
    total = sum(flows[(source, target)] for source in range(target))
    segments = [
        {
            "s": source,
            "t": target,
            "v": flows[(source, target)],
            "share": flows[(source, target)] / total if total else 0,
        }
        for source in range(target)
        if flows[(source, target)]
    ]
    composition.append({"period": target, "total": total, "segments": segments})

cross_period = sum(flows.values())
same_period = sum(same_by_citing.values())
outside_corpus = sum(outside_by_citing.values())
future_year_anomaly = sum(future_by_citing.values())
missing_cited_year = sum(missing_year_by_citing.values())
recorded_reference_ids = (
    cross_period + same_period + outside_corpus + future_year_anomaly + missing_cited_year
)
interpretable_internal = cross_period + same_period

data = {
    "contract": "citesage-period-citation-v2",
    "periods": [
        {
            "i": index,
            "label": label,
            "start": PERIODS[index][0],
            "end": PERIODS[index][1],
            "papers": paper_counts[index],
        }
        for index, label in enumerate(PERIOD_LABELS)
    ],
    "composition": composition,
    "links": links,
    "partitions_by_citing_period": [
        {
            "period": period,
            "cross_period": sum(value for (source, target), value in flows.items() if target == period),
            "same_period": same_by_citing[period],
            "outside_corpus": outside_by_citing[period],
            "future_year_anomaly": future_by_citing[period],
            "missing_cited_year": missing_year_by_citing[period],
        }
        for period in range(len(PERIODS))
    ],
    "meta": {
        "papers": len(papers),
        "cross_period": cross_period,
        "same_period": same_period,
        "outside_corpus": outside_corpus,
        "future_year_anomaly": future_year_anomaly,
        "missing_cited_year": missing_cited_year,
        "recorded_reference_ids": recorded_reference_ids,
        "interpretable_internal": interpretable_internal,
        "interpretable_internal_share": (
            interpretable_internal / recorded_reference_ids if recorded_reference_ids else 0
        ),
        "period_contract": [list(period) for period in PERIODS],
        "composition_denominator": "valid in-corpus cross-period direct citations by citing period",
    },
}
DATA_OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
payload = json.dumps(data, ensure_ascii=False)

HTML = r"""<title>후속 시기별 선행 문헌 인용 구성</title>
<style>
  :root{--paper:#fbfaf7;--surface:#fff;--ink:#1b2530;--ink2:#596776;--muted:#82909d;
    --line:#dfddd7;--panel:#f3f0ea;--accent:#c8792e;--link:#39758a;
    --p0:#704324;--p1:#9a5a2c;--p2:#c8792e;--p3:#dfa45e;--p4:#efcf9b}
  @media(prefers-color-scheme:dark){:root{--paper:#0f151a;--surface:#111920;--ink:#e7edf3;
    --ink2:#a9b6c2;--muted:#71808d;--line:#28323b;--panel:#151e25;--accent:#e79645;
    --link:#79aabc;--p0:#774924;--p1:#9b5e2d;--p2:#c57b35;--p3:#dda257;--p4:#ecc98e}}
  *{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);line-height:1.55}
  .wrap{max-width:1320px;margin:0 auto;padding:36px 24px 58px}
  .eyebrow{font-size:12px;letter-spacing:.12em;color:var(--ink2)}
  h1{font-size:clamp(27px,3.8vw,40px);line-height:1.08;letter-spacing:-.035em;margin:.28em 0 .3em}
  .lede{font-size:15.5px;color:var(--ink2);max-width:82ch;margin:0 0 20px}
  .scope{display:grid;grid-template-columns:1.15fr repeat(4,1fr);border:1px solid var(--line);
    border-radius:12px;overflow:hidden;background:var(--surface);margin-bottom:24px}
  .scope>div{padding:13px 15px;border-left:1px solid var(--line)}.scope>div:first-child{border-left:0}
  .scope b{display:block;font-size:19px;font-variant-numeric:tabular-nums}.scope span{font-size:11.5px;color:var(--muted)}
  .scope .coverage{background:var(--panel)}
  .section-head{display:flex;justify-content:space-between;gap:18px;align-items:end;margin-bottom:13px}
  .section-head h2{font-size:19px;margin:0}.section-head p{font-size:12.5px;color:var(--muted);margin:0;max-width:60ch}
  .composition{display:grid;gap:15px;min-width:0}.citation-row{min-width:0;max-width:100%}
  .row-head{display:flex;justify-content:space-between;gap:14px;margin-bottom:6px;font-size:13px;min-width:0}
  .row-head>*{min-width:0}
  .row-head b{font-size:14px}.row-head span{color:var(--muted);font-variant-numeric:tabular-nums}
  .bar{display:flex;height:54px;border-radius:9px;overflow:hidden;background:var(--panel);border:1px solid var(--line)}
  .segment{border:0;border-right:1px solid rgb(255 255 255/.55);color:#fff;cursor:pointer;
    padding:5px 9px;text-align:left;min-width:0;transition:filter .15s,opacity .15s}
  .segment:last-child{border-right:0}.segment:hover,.segment.on{filter:saturate(1.2) brightness(1.08)}
  .segment.on{box-shadow:inset 0 0 0 3px rgb(255 255 255/.72)}.segment b,.segment span{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .segment b{font-size:12px}.segment span{font-size:11px;font-variant-numeric:tabular-nums}
  .detail{margin-top:18px;border:1px solid var(--line);border-left:4px solid var(--accent);border-radius:10px;
    background:var(--surface);padding:17px 19px;min-height:110px}
  .detail .kicker{font-size:11px;letter-spacing:.08em;color:var(--accent)}
  .detail h3{font-size:20px;margin:.22em 0}.detail p{font-size:13px;color:var(--ink2);margin:.2em 0 .7em}
  .examples{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:7px 15px}
  .example{font-size:11.5px;color:var(--ink2);border-top:1px solid var(--line);padding-top:6px}
  .example a{color:var(--link);text-decoration:none}.example b{color:var(--ink);font-weight:600}
  details{margin-top:24px;border-top:1px solid var(--line);padding-top:14px}summary{font-size:13px;color:var(--link);cursor:pointer}
  .raw-note{font-size:12px;color:var(--muted);max-width:84ch;margin:9px 0}
  .raw-key{display:flex;gap:16px;flex-wrap:wrap;align-items:center;margin:8px 0 10px;font-size:11.5px;color:var(--ink2)}
  .key-item{display:flex;gap:6px;align-items:center}.key-rails{display:inline-flex;align-items:end;gap:3px;width:21px;height:20px;padding:2px 3px;border:1px solid var(--line);border-radius:3px}
  .key-rails i{display:block;width:5px;background:var(--accent);border-radius:1px}.key-rails i:first-child{height:11px}.key-rails i:last-child{height:16px}
  .raw-scroll{overflow-x:auto;border:1px solid var(--line);border-radius:11px;background:var(--surface)}
  .raw-scroll svg{display:block;width:100%;min-width:820px;height:auto}
  .ribbon{opacity:.24;cursor:pointer}.ribbon:hover{opacity:.68}.node-frame{fill:var(--panel);stroke:var(--line);stroke-width:1}
  .node-rail{stroke:var(--surface);stroke-width:1}.scale-line,.scale-tick{stroke:var(--muted);stroke-width:1}.scale-label{font-size:9.5px;fill:var(--muted)}
  .period{font-size:12px;font-weight:700;fill:var(--accent)}.flow-count{font-size:10px;fill:var(--ink2)}
  table{border-collapse:collapse;width:100%;font-size:12px;margin-top:10px}th,td{border-bottom:1px solid var(--line);padding:7px 8px;text-align:left}
  td.n{text-align:right;font-variant-numeric:tabular-nums}.foot{margin-top:22px;padding-top:14px;border-top:1px solid var(--line);font-size:12px;color:var(--muted);max-width:96ch}
  :focus-visible{outline:2px solid var(--accent);outline-offset:2px}
  @media(max-width:820px){.scope{grid-template-columns:repeat(2,1fr)}.scope>div{border-top:1px solid var(--line)}
    .scope>div:nth-child(odd){border-left:0}.scope .coverage{grid-column:1/-1;border-top:0}.examples{grid-template-columns:1fr}}
  @media(max-width:560px){.wrap{padding:26px 14px 44px}.section-head{display:block}.section-head p{margin-top:4px}
    .bar{height:auto;min-height:48px;overflow-x:auto}.segment{min-width:96px;flex-basis:auto!important}.row-head{display:block}.row-head span{display:block;white-space:normal}.scope b{font-size:16px}}
</style>
<div class="wrap">
  <div class="eyebrow">KRISS 연구자 시드 문헌 7,970편 + 배경 문헌 10,882편 · 분석 문헌 집합 내부 인용</div>
  <h1>후속 시기 문헌은 이전 어느 시기를 인용했는가</h1>
  <p class="lede">각 막대는 해당 후속 시기의 <b>유효한 문헌 집합 내부 시기 간 직접 인용</b>을 100%로 놓고,
  인용된 선행 시기의 구성비를 비교합니다. 같은 시기 인용과 문헌 집합 밖 참고문헌은 이 구성비에 섞지 않고
  아래 범위에서 별도로 공개합니다.</p>
  <section class="scope" aria-label="인용 데이터 범위">
    <div class="coverage"><b>__COVERAGE__%</b><span>전체 참고문헌 연결 중 연도 순서가 정상인 문헌 집합 내부 인용</span></div>
    <div><b>__NCROSS__</b><span>시기 간 직접 인용</span></div>
    <div><b>__NSAME__</b><span>같은 시기 직접 인용</span></div>
    <div><b>__NOUT__</b><span>분석 문헌 집합 밖 참고문헌 연결</span></div>
    <div><b>__NANOM__</b><span>미래 연도로 기록된 인용·연도 누락</span></div>
  </section>
  <div class="section-head"><h2>후속 시기별 선행 인용 구성</h2>
    <p>막대 안의 비율은 각 행 안에서만 비교합니다. 행 오른쪽에는 구성비의 분모인 시기 간 직접 인용 건수를 표시합니다.</p></div>
  <div class="composition" id="composition"></div>
  <section class="detail" id="detail" aria-live="polite"></section>
  <details><summary>원시 시기 간 흐름도 보기 · 10개 시기쌍</summary>
    <p class="raw-note">원시 흐름도는 24,377건을 건수 그대로 그립니다. 막대 높이와 리본 폭은 모두 시기 간 직접 인용 건수이며,
    논문 수를 높이로 사용하지 않습니다.</p>
    <div class="raw-key" aria-label="원시 흐름도 시기 막대 크기 범례"><span class="key-item"><span class="key-rails" aria-hidden="true"><i></i><i></i></span>시기 막대 왼쪽 = 앞 시기에서 받음 · 오른쪽 = 뒤 시기로 보냄</span><span class="key-item">높이와 띠 폭 = 직접 인용 건수 · 전체 시기 공통 선형 눈금</span></div>
    <div class="raw-scroll"><svg id="raw" viewBox="0 0 1000 500" role="img" aria-label="모든 시기쌍의 원시 직접 인용 흐름"></svg></div>
  </details>
  <details><summary>정확한 건수를 표로 보기</summary><div id="table"></div></details>
  <p class="foot">구성비 분모는 후속 시기별 유효한 분석 문헌 집합 내부 시기 간 직접 인용입니다.
  화면에 표시된 흐름은 인용된 선행 시기 → 인용한 후속 시기이며, 실제 인용 행위는 후속 → 선행입니다.
  외부 참고문헌 연결은 분석 문헌 집합에 해당 문헌이 없으므로 시기 구성을 판정하지 않았습니다.
  직접 인용 건수는 영향력·계승·인과를 뜻하지 않으며, 출처 식별 오류를 바로잡은 정제 재구축 전의 관측값입니다.</p>
</div>
<script>
const D=__DATA__,NS='http://www.w3.org/2000/svg';
const composition=document.getElementById('composition'),detail=document.getElementById('detail');
const fmt=n=>Number(n).toLocaleString(),pct=n=>(n*100).toFixed(1)+'%';
const esc=s=>String(s||'').replace(/[&<>\"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));
const linkByKey=new Map(D.links.map(l=>[`${l.s}-${l.t}`,l]));
composition.innerHTML=D.composition.map(row=>`<section class="citation-row">
  <div class="row-head"><b>${esc(D.periods[row.period].label)} 문헌</b><span>선행 시기 내부 인용 ${fmt(row.total)}건</span></div>
  <div class="bar" role="group" aria-label="${esc(D.periods[row.period].label)} 문헌의 선행 시기 인용 구성">
  ${row.segments.map(s=>`<button class="segment" data-key="${s.s}-${s.t}" style="flex-basis:${s.share*100}%;background:var(--p${s.s})">
    <b>${esc(D.periods[s.s].label)}</b><span>${pct(s.share)} · ${fmt(s.v)}건</span></button>`).join('')}</div></section>`).join('');
function selectSegment(key){const link=linkByKey.get(key);if(!link)return;
  document.querySelectorAll('.segment').forEach(b=>b.classList.toggle('on',b.dataset.key===key));
  const row=D.composition.find(r=>r.period===link.t),share=link.v/row.total;
  detail.innerHTML=`<div class="kicker">${esc(D.periods[link.t].label)} 문헌의 선행 시기 인용</div>
    <h3>${esc(D.periods[link.s].label)} 문헌 ${pct(share)} · ${fmt(link.v)}건</h3>
    <p>${esc(D.periods[link.t].label)} 문헌이 분석 문헌 집합 내부의 더 이른 시기 문헌을 인용한 ${fmt(row.total)}건 중 해당 시기 연결입니다.</p>
    <div class="examples">${(link.examples||[]).map(x=>`<div class="example"><b>${esc(x.citing_title)}</b> (${x.citing_year})<br>인용한 논문 → <a href="https://openalex.org/${x.cited_id}" target="_blank" rel="noopener">${esc(x.cited_title)}</a> (${x.cited_year})</div>`).join('')}</div>`;}
composition.addEventListener('click',e=>{const b=e.target.closest('.segment');if(b)selectSegment(b.dataset.key);});
const defaultRow=D.composition[D.composition.length-1],defaultSegment=defaultRow.segments.reduce((a,b)=>a.v>b.v?a:b);selectSegment(`${defaultSegment.s}-${defaultSegment.t}`);

const svg=document.getElementById('raw'),W=1000,H=500,padX=72,padY=76,barW=32,railW=11;
const xOf=i=>padX+i*((W-2*padX-barW)/(D.periods.length-1));
const maxFlow=Math.max(...D.periods.map(e=>{const incoming=D.links.filter(l=>l.t===e.i).reduce((a,l)=>a+l.v,0);const outgoing=D.links.filter(l=>l.s===e.i).reduce((a,l)=>a+l.v,0);return Math.max(incoming,outgoing)}));
const unit=(H-2*padY)/maxFlow,layout=D.periods.map(e=>{const incoming=D.links.filter(l=>l.t===e.i).reduce((a,l)=>a+l.v,0),outgoing=D.links.filter(l=>l.s===e.i).reduce((a,l)=>a+l.v,0),h=Math.max(4,Math.max(incoming,outgoing)*unit);return {...e,incoming,outgoing,x:xOf(e.i),y:(H-h)/2,h}});
const outCur={},inCur={};layout.forEach(e=>{outCur[e.i]=e.y+(e.h-e.outgoing*unit)/2;inCur[e.i]=e.y+(e.h-e.incoming*unit)/2});
D.links.forEach(l=>{const s=layout[l.s],t=layout[l.t],w=l.v*unit,y0=outCur[l.s],y1=inCur[l.t];outCur[l.s]+=w;inCur[l.t]+=w;const x0=s.x+barW,x1=t.x,b=(x1-x0)*.42,p=document.createElementNS(NS,'path');p.setAttribute('d',`M${x0},${y0} C${x0+b},${y0} ${x1-b},${y1} ${x1},${y1} L${x1},${y1+w} C${x1-b},${y1+w} ${x0+b},${y0+w} ${x0},${y0+w} Z`);p.setAttribute('fill',`var(--p${l.s})`);p.setAttribute('class','ribbon');p.addEventListener('click',()=>selectSegment(`${l.s}-${l.t}`));svg.appendChild(p)});
layout.forEach(e=>{const frame=document.createElementNS(NS,'rect');frame.setAttribute('x',e.x);frame.setAttribute('y',e.y);frame.setAttribute('width',barW);frame.setAttribute('height',e.h);frame.setAttribute('rx',3);frame.setAttribute('class','node-frame');frame.dataset.throughput=Math.max(e.incoming,e.outgoing);svg.appendChild(frame);const addRail=(side,value)=>{if(!value)return;const h=value*unit,r=document.createElementNS(NS,'rect');r.setAttribute('x',side==='in'?e.x:e.x+barW-railW);r.setAttribute('y',e.y+(e.h-h)/2);r.setAttribute('width',railW);r.setAttribute('height',h);r.setAttribute('rx',2);r.setAttribute('fill',`var(--p${e.i})`);r.setAttribute('class',`node-rail node-${side}`);r.dataset.value=value;const title=document.createElementNS(NS,'title');title.textContent=`${e.label} ${side==='in'?'앞 시기에서 받은':'뒤 시기로 보낸'} 직접 인용 ${fmt(value)}건`;r.appendChild(title);svg.appendChild(r)};addRail('in',e.incoming);addRail('out',e.outgoing);const add=(cls,y,value)=>{const t=document.createElementNS(NS,'text');t.setAttribute('x',e.x+barW/2);t.setAttribute('y',y);t.setAttribute('text-anchor','middle');t.setAttribute('class',cls);t.textContent=value;svg.appendChild(t)};add('period',Math.max(21,e.y-31),e.label);add('flow-count',Math.max(39,e.y-14),`받음 ${fmt(e.incoming)} · 보냄 ${fmt(e.outgoing)}`)});
const scaleValue=1000,scaleH=scaleValue*unit,scaleX=35,scaleBottom=H-padY;[['line',scaleX,scaleBottom-scaleH,scaleX,scaleBottom],['tick',scaleX-4,scaleBottom-scaleH,scaleX+4,scaleBottom-scaleH],['tick',scaleX-4,scaleBottom,scaleX+4,scaleBottom]].forEach(([kind,x1,y1,x2,y2])=>{const line=document.createElementNS(NS,'line');line.setAttribute('x1',x1);line.setAttribute('y1',y1);line.setAttribute('x2',x2);line.setAttribute('y2',y2);line.setAttribute('class',kind==='line'?'scale-line':'scale-tick');svg.appendChild(line)});const scaleLabel=document.createElementNS(NS,'text');scaleLabel.setAttribute('x',scaleX+8);scaleLabel.setAttribute('y',scaleBottom-scaleH/2+3);scaleLabel.setAttribute('text-anchor','start');scaleLabel.setAttribute('class','scale-label');scaleLabel.textContent='1,000건';svg.appendChild(scaleLabel);
document.getElementById('table').innerHTML=`<table><thead><tr><th>인용된 선행 시기</th><th>인용한 후속 시기</th><th>직접 인용</th><th>후속 시기 내 구성비</th></tr></thead><tbody>${D.links.map(l=>{const row=D.composition.find(r=>r.period===l.t);return `<tr><td>${esc(D.periods[l.s].label)}</td><td>${esc(D.periods[l.t].label)}</td><td class="n">${fmt(l.v)}</td><td class="n">${pct(l.v/row.total)}</td></tr>`}).join('')}</tbody></table>`;
</script>
"""

rendered = (
    HTML.replace("__DATA__", payload)
    .replace("__COVERAGE__", f"{data['meta']['interpretable_internal_share'] * 100:.1f}")
    .replace("__NCROSS__", f"{cross_period:,}")
    .replace("__NSAME__", f"{same_period:,}")
    .replace("__NOUT__", f"{outside_corpus:,}")
    .replace("__NANOM__", f"{future_year_anomaly + missing_cited_year:,}")
)
OUT.parent.mkdir(parents=True, exist_ok=True)
write_artifact(OUT, rendered)
write_artifact(LEGACY_OUT, rendered, stylesheet_href="../../assets/citesage-base.css")
print(
    f"wrote {OUT}: composition_rows={len(composition)}, raw_links={len(links)}, "
    f"cross_period={cross_period:,}, interpretable_internal_share="
    f"{data['meta']['interpretable_internal_share']:.3%}"
)
