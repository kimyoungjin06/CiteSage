#!/usr/bin/env python3
"""Build the two-level temporal theme explorer from the reviewed hierarchy."""

from __future__ import annotations

import json
from pathlib import Path

try:
    from scisci.artifact_html import write_artifact
except ModuleNotFoundError:  # direct: python scisci/build_alluvial_artifact.py
    from artifact_html import write_artifact


ROOT = Path(__file__).resolve().parent.parent
HIERARCHY = ROOT / "data/viz/alluvial_hierarchy.json"
DOSSIERS = ROOT / "data/viz/dossiers.json"
OUT = ROOT / "artifacts/theme_alluvial.html"

if not HIERARCHY.is_file():
    raise FileNotFoundError("run scisci/build_alluvial_hierarchy.py before building the artifact")

hierarchy = json.loads(HIERARCHY.read_text(encoding="utf-8"))
dossiers = json.loads(DOSSIERS.read_text(encoding="utf-8"))
paper_ids = {
    paper["id"]
    for level in hierarchy["levels"].values()
    for node in level["nodes"]
    for child in node["children"]
    for paper in child.get("top", [])
}
payload = json.dumps(
    {"hierarchy": hierarchy, "dossiers": {key: value for key, value in dossiers.items() if key in paper_ids}},
    ensure_ascii=False,
)

HTML = r"""<title>시기별 상위 주제와 세부 군집의 인용 연결</title>
<style>
  :root{--paper:#fbfaf7;--surface:#fff;--ink:#1b2530;--ink2:#596776;--muted:#82909d;
    --line:#dfddd7;--panel:#f3f0ea;--accent:#c8792e;--link:#39758a;--fail:#a84640;--fail-bg:#faece9}
  @media(prefers-color-scheme:dark){:root{--paper:#0f151a;--surface:#111920;--ink:#e7edf3;
    --ink2:#a9b6c2;--muted:#71808d;--line:#28323b;--panel:#151e25;--accent:#e79645;
    --link:#79aabc;--fail:#ef8d83;--fail-bg:#2b1b1c}}
  *{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);line-height:1.55}
  .wrap{max-width:1360px;margin:0 auto;padding:36px 24px 58px}
  .eyebrow{font-size:12px;letter-spacing:.12em;color:var(--ink2)}
  h1{font-size:clamp(27px,3.8vw,40px);line-height:1.08;letter-spacing:-.035em;margin:.28em 0 .3em}
  .lede{font-size:15.5px;color:var(--ink2);max-width:84ch;margin:0 0 13px}
  .status{display:flex;gap:7px;flex-wrap:wrap;margin-bottom:18px}.badge{font-size:11.5px;color:var(--ink2);
    border:1px solid var(--line);background:var(--surface);border-radius:999px;padding:5px 10px}.badge.fail{color:var(--fail);background:var(--fail-bg);border-color:color-mix(in srgb,var(--fail) 35%,transparent)}
  .interaction-note{font-size:12px;color:var(--muted);margin:0 0 8px}.family-nav{display:flex;gap:7px;flex-wrap:wrap;margin-bottom:12px}.family{border:1px solid var(--line);background:var(--surface);
    color:var(--ink2);border-radius:8px;padding:7px 10px;cursor:pointer;font-size:12px}.family::before{content:"";display:inline-block;
    width:8px;height:8px;border-radius:50%;background:var(--family);margin-right:6px}.family.on{border-color:var(--family);box-shadow:inset 0 -3px var(--family);color:var(--ink);font-weight:650}
  .overview{border:1px solid var(--line);background:var(--surface);border-radius:12px;overflow-x:auto}
  .overview svg{display:block;width:100%;min-width:980px;height:auto}.period{font-size:13px;font-weight:700;fill:var(--ink)}
  .period-total{font-size:10.5px;fill:var(--muted)}
  .family-label{font-size:11px;font-weight:650;fill:var(--ink2)}.cell{cursor:pointer;transition:opacity .15s,filter .15s}
  .cell:hover,.cell.selected{filter:brightness(1.08) saturate(1.08)}.cell.selected{stroke:var(--ink);stroke-width:3}.cell.dim{opacity:.18}.cell.connected{opacity:.75}
  .cell-title{font-size:11px;font-weight:650;fill:#fff;pointer-events:none}.cell-meta{font-size:10px;fill:#fff;opacity:.9;pointer-events:none}
  .weight-track{stroke:rgb(255 255 255/.28);stroke-width:3;stroke-linecap:round;pointer-events:none}
  .weight-fill{stroke:#fff;stroke-width:3;stroke-linecap:round;pointer-events:none}.weight-dot{fill:#fff;pointer-events:none}
  .route{fill:none;opacity:.32;stroke-linecap:round;pointer-events:none}.route.same{opacity:.72}.route.dim{opacity:.08}
  .overview-note{font-size:12px;color:var(--muted);margin:8px 2px 0}
  .flow-focus{margin-top:18px;border:1px solid var(--line);border-left:4px solid var(--family);border-radius:12px;background:var(--surface);padding:18px 20px}
  .flow-focus[hidden]{display:none}.focus-head{display:flex;justify-content:space-between;gap:18px;align-items:start;margin-bottom:8px}
  .focus-kicker{font-size:11px;letter-spacing:.08em;color:var(--family);font-weight:700}.focus-head h2{font-size:20px;margin:.15em 0 0}
  .focus-node-total{font-size:13px;color:var(--ink2);font-variant-numeric:tabular-nums;white-space:nowrap}.focus-scope{font-size:12px;color:var(--muted);margin:0 0 14px}
  .flow-groups{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:12px}.flow-group{border:1px solid var(--line);border-radius:10px;background:var(--paper);padding:14px 15px}
  .flow-group h3{font-size:14px;margin:0}.flow-group-note{font-size:11.5px;color:var(--muted);margin:2px 0 11px}.focus-list{display:grid;gap:9px}
  .focus-item{display:grid;grid-template-columns:minmax(0,1fr) auto auto;gap:5px 10px;align-items:center}.focus-label{font-size:12px;font-weight:650;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .focus-count,.focus-share{font-size:11.5px;font-variant-numeric:tabular-nums}.focus-count{color:var(--ink2)}.focus-share{min-width:42px;text-align:right;color:var(--muted)}
  .focus-track{grid-column:1/-1;height:7px;border-radius:999px;background:var(--panel);overflow:hidden}.focus-fill{display:block;height:100%;min-width:3px;border-radius:inherit;background:var(--item-color)}
  .detail{margin-top:18px;border:1px solid var(--line);border-radius:12px;background:var(--surface);padding:19px 20px}
  .detail-head{display:flex;justify-content:space-between;gap:18px;align-items:start;margin-bottom:13px}.detail-head h2{font-size:20px;margin:0}
  .detail-head p{font-size:12px;color:var(--muted);margin:.25em 0 0}.detail-total{font-size:13px;color:var(--ink2);font-variant-numeric:tabular-nums;white-space:nowrap}
  .clusters{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}.cluster{border:1px solid var(--line);
    border-left:4px solid var(--family);border-radius:9px;background:var(--paper);padding:11px 12px}.cluster h3{font-size:13px;margin:0 0 4px;line-height:1.35}
  .cluster .meta{font-size:11px;color:var(--muted);margin-bottom:7px}.terms{font-size:11.5px;color:var(--ink2)}
  .papers{margin-top:8px;padding-top:7px;border-top:1px solid var(--line)}.paper{display:block;font-size:11px;color:var(--link);text-decoration:none;margin:4px 0}
  details.table-view{margin-top:22px;border-top:1px solid var(--line);padding-top:13px}summary{font-size:13px;color:var(--link);cursor:pointer}
  .table-controls{display:flex;gap:8px;align-items:center;margin:10px 0}.table-controls label{font-size:12px;color:var(--muted)}
  select{font-size:12px;border:1px solid var(--line);background:var(--surface);color:var(--ink);border-radius:7px;padding:6px 8px}
  table{border-collapse:collapse;width:100%;font-size:11.5px}th,td{border-bottom:1px solid var(--line);padding:6px 7px;text-align:left}td.n{text-align:right;font-variant-numeric:tabular-nums}
  .foot{margin-top:22px;padding-top:14px;border-top:1px solid var(--line);font-size:12px;color:var(--muted);max-width:98ch}
  :focus-visible{outline:2px solid var(--accent);outline-offset:2px}
  @media(max-width:900px){.clusters{grid-template-columns:repeat(2,minmax(0,1fr))}}
  @media(max-width:560px){.wrap{padding:26px 14px 44px}.clusters{grid-template-columns:1fr}.detail-head,.focus-head{display:block}.detail-total,.focus-node-total{margin-top:5px}.family{font-size:11px;padding:6px 8px}.flow-focus{padding:16px 14px}.flow-groups{grid-template-columns:1fr}.focus-label{white-space:normal}}
</style>
<div class="wrap">
  <div class="eyebrow">시기별 기본 군집 98개를 상위 주제군 7개로 묶은 탐색 화면</div>
  <h1>상위 주제를 먼저 보고, 선택한 주제의 세부 군집을 펼칩니다</h1>
  <p class="lede">각 열은 그 시기에 출판된 분석 문헌을 일곱 상위 주제군으로 나눈 구성입니다. 블록의 숫자는
  <b>논문 수와 해당 시기 안의 비중</b>이고, 하단 막대도 같은 비중을 나타냅니다. 시기 길이가 다르므로 절대 논문 수를
  시기 사이의 증가·감소로 해석하지 않습니다. 주제를 선택하면 인접 시기 군집 사이의 직접 인용 연결을 따로 표시합니다.</p>
  <div class="status"><span class="badge">상위 주제군 7개</span><span class="badge">기본 군집 98개 · 더 세분한 군집 148개</span>
    <span class="badge fail">출처 식별 오류 발견</span><span class="badge">정제 재구축 전</span></div>
  <p class="interaction-note">처음에는 시기별 주제 구성만 표시합니다. 블록을 선택하면 그 블록에 직접 닿은 인접 시기 연결만 남기고, 상위 주제 버튼은 해당 주제의 첫 관측 블록을 선택합니다.</p>
  <nav class="family-nav" id="family-nav" aria-label="상위 주제 선택 및 인용 연결 표시"></nav>
  <div class="overview"><svg id="viz" viewBox="0 0 1280 580" role="img" aria-label="시기별 일곱 상위 주제군과 선택한 주제군의 직접 인용 연결"></svg></div>
  <p class="overview-note" id="overview-note"></p>
  <section class="flow-focus" id="flow-focus" aria-live="polite" hidden></section>
  <section class="detail" id="detail" aria-live="polite"></section>
  <details class="table-view"><summary>모든 세부 군집을 표로 확인</summary>
    <div class="table-controls"><label for="table-level">분류 수준</label><select id="table-level">
      <option value="standard">기본 군집 98개</option><option value="detailed">더 세분한 군집 148개</option></select></div>
    <div id="cluster-table"></div>
  </details>
  <p class="foot">상위 주제군은 각 시기 군집의 대표 논문 임베딩 평균을 논문 수로 가중한 k-means 7개 군으로 묶고,
  검토한 기준 군집으로 이름을 고정한 <b>화면 탐색용 계층</b>입니다. 과학적 분류 체계나 검증된 시대 구분이 아닙니다.
  블록 하단 길이는 각 열의 총논문을 100%로 둔 시기 내 구성비이며, 숫자는 그 분자와 비율입니다. 시기 구간의 길이가
  서로 다르므로 절대 논문 수나 구성비만으로 연구량의 증가·감소를 판정하지 않습니다.
  선은 기존 기본 군집 데이터가 보존한 표시용 연결 195개를 상위 주제군별로 합친 것으로, 전체 인용을 뜻하지 않습니다.
  출처 오류로 확인된 교통 문헌은 숨기지 않고 별도 주제군으로 표시했습니다. 출처 식별 교정과 정제 재구축 뒤에는
  상위 주제 매핑과 명칭을 다시 검토해야 합니다.</p>
</div>
<script>
const DATA=__DATA__,D=DATA.hierarchy,F=D.families,L=D.levels.standard,NS='http://www.w3.org/2000/svg';
const svg=document.getElementById('viz'),detail=document.getElementById('detail'),flowFocus=document.getElementById('flow-focus'),familyNav=document.getElementById('family-nav');
const familyById=Object.fromEntries(F.map(f=>[f.id,f])),nodeByKey=Object.fromEntries(L.nodes.map(n=>[n.key,n]));
const fmt=n=>Number(n).toLocaleString(),esc=s=>String(s||'').replace(/[&<>\"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]));
const W=1280,H=580,left=170,padTop=78,cellW=180,cellH=56,laneGap=14;
const xOf=p=>left+p*((W-left-30-cellW)/(L.period_labels.length-1)),yOf=f=>padTop+F.findIndex(x=>x.id===f)*(cellH+laneGap);
const weightX=10,weightW=cellW-20,pct=n=>(n*100).toFixed(1)+'%';
let selectedFamily=null,selectedNode=null;
familyNav.innerHTML=F.map(f=>`<button class="family" type="button" aria-pressed="false" data-family="${f.id}" style="--family:${f.color}">${esc(f.label)}</button>`).join('');
familyNav.addEventListener('click',e=>{const b=e.target.closest('.family');if(!b)return;if(selectedFamily===b.dataset.family){selectedFamily=null;selectedNode=null}else{selectedFamily=b.dataset.family;const nodes=L.nodes.filter(n=>n.family===selectedFamily).sort((a,b)=>a.period-b.period||b.size-a.size);selectedNode=nodes[0]?.key||null}render()});
function addText(cls,x,y,value,anchor='start'){const t=document.createElementNS(NS,'text');t.setAttribute('class',cls);t.setAttribute('x',x);t.setAttribute('y',y);t.setAttribute('text-anchor',anchor);t.textContent=value;svg.appendChild(t)}
function render(){svg.innerHTML='';if(selectedFamily&&(!selectedNode||nodeByKey[selectedNode]?.family!==selectedFamily)){const initial=L.nodes.filter(n=>n.family===selectedFamily).sort((a,b)=>a.period-b.period||b.size-a.size);selectedNode=initial[0]?.key||null}familyNav.querySelectorAll('.family').forEach(b=>{const on=b.dataset.family===selectedFamily;b.classList.toggle('on',on);b.setAttribute('aria-pressed',String(on))});
  L.period_display_labels.forEach((label,p)=>{addText('period',xOf(p)+cellW/2,25,label,'middle');addText('period-total',xOf(p)+cellW/2,43,`총 ${fmt(L.period_totals[p])}편 · 이 열 안에서 100%`,'middle')});
  F.forEach(f=>{addText('family-label',12,yOf(f.id)+cellH/2+4,f.label);const dot=document.createElementNS(NS,'circle');dot.setAttribute('cx',154);dot.setAttribute('cy',yOf(f.id)+cellH/2);dot.setAttribute('r',5);dot.setAttribute('fill',f.color);svg.appendChild(dot)});
  const visibleLinks=selectedNode?L.links.filter(l=>l.s===selectedNode||l.t===selectedNode):[],maxV=Math.max(1,...visibleLinks.map(l=>l.v));
  const connected=new Set();visibleLinks.forEach(l=>{connected.add(l.s);connected.add(l.t);const s=nodeByKey[l.s],t=nodeByKey[l.t],x0=xOf(s.period)+cellW,x1=xOf(t.period),y0=yOf(s.family)+cellH/2,y1=yOf(t.family)+cellH/2,b=(x1-x0)*.42,p=document.createElementNS(NS,'path');p.setAttribute('d',`M${x0},${y0} C${x0+b},${y0} ${x1-b},${y1} ${x1},${y1}`);p.setAttribute('stroke',familyById[s.family].color);p.setAttribute('stroke-width',String(1.3+Math.sqrt(l.v/maxV)*7));p.setAttribute('class','route'+(s.family===selectedFamily&&t.family===selectedFamily?' same':'')+(s.family!==selectedFamily&&t.family!==selectedFamily?' dim':''));const title=document.createElementNS(NS,'title');title.textContent=`${L.period_labels[s.period]} ${s.label} → ${L.period_labels[t.period]} ${t.label}: 직접 인용 ${fmt(l.v)}건`;p.appendChild(title);svg.appendChild(p)});
  L.nodes.forEach(n=>{const f=familyById[n.family],g=document.createElementNS(NS,'g'),r=document.createElementNS(NS,'rect'),nodeX=xOf(n.period),nodeY=yOf(n.family),share=n.size/L.period_totals[n.period];r.setAttribute('x',nodeX);r.setAttribute('y',nodeY);r.setAttribute('width',cellW);r.setAttribute('height',cellH);r.setAttribute('rx',7);r.setAttribute('fill',f.color);r.setAttribute('tabindex','0');r.dataset.key=n.key;r.dataset.size=n.size;r.dataset.share=share;let cls='cell';if(n.key===selectedNode)cls+=' selected';else if(!selectedNode||connected.has(n.key))cls+=' connected';else cls+=' dim';r.setAttribute('class',cls);const choose=()=>{selectedFamily=n.family;selectedNode=n.key;render()};r.addEventListener('click',choose);r.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();choose()}});g.appendChild(r);const title=document.createElementNS(NS,'title');title.textContent=`${L.period_display_labels[n.period]} ${n.label}: ${fmt(n.size)} / ${fmt(L.period_totals[n.period])}편, 해당 시기 안에서 ${pct(share)}, 세부 군집 ${n.child_count}개.`;r.appendChild(title);const t1=document.createElementNS(NS,'text');t1.setAttribute('x',nodeX+10);t1.setAttribute('y',nodeY+19);t1.setAttribute('class','cell-title');t1.textContent=n.label;g.appendChild(t1);const t2=document.createElementNS(NS,'text');t2.setAttribute('x',nodeX+10);t2.setAttribute('y',nodeY+36);t2.setAttribute('class','cell-meta');t2.textContent=`${fmt(n.size)}편 · ${pct(share)}`;g.appendChild(t2);const trackY=nodeY+48,fillEnd=nodeX+weightX+weightW*share;const track=document.createElementNS(NS,'line');track.setAttribute('x1',nodeX+weightX);track.setAttribute('x2',nodeX+weightX+weightW);track.setAttribute('y1',trackY);track.setAttribute('y2',trackY);track.setAttribute('class','weight-track');g.appendChild(track);const fill=document.createElementNS(NS,'line');fill.setAttribute('x1',nodeX+weightX);fill.setAttribute('x2',fillEnd);fill.setAttribute('y1',trackY);fill.setAttribute('y2',trackY);fill.setAttribute('class','weight-fill');fill.dataset.share=share;g.appendChild(fill);const dot=document.createElementNS(NS,'circle');dot.setAttribute('cx',fillEnd);dot.setAttribute('cy',trackY);dot.setAttribute('r',2.4);dot.setAttribute('class','weight-dot');g.appendChild(dot);svg.appendChild(g)});
  if(!selectedNode){document.getElementById('overview-note').textContent='인용 연결은 숨겨져 있습니다. 블록을 선택하면 그 블록에 직접 닿은 인접 시기 연결만 표시합니다.';showFlowFocus(null,[]);showDetail(null);return}const selected=nodeByKey[selectedNode],linksValue=visibleLinks.reduce((a,l)=>a+l.v,0);document.getElementById('overview-note').textContent=visibleLinks.length?`${L.period_display_labels[selected.period]} ${selected.label}에 직접 닿은 인접 시기 경로 ${visibleLinks.length}개 · 표시용 직접 인용 ${fmt(linksValue)}건입니다.`:`${L.period_display_labels[selected.period]} ${selected.label}에는 현재 표시용 군집 연결 데이터가 없습니다. 이는 연결이 전혀 없다는 뜻이 아니라, 기존 연결 선별 기준을 통과한 경로가 없다는 뜻입니다.`;
  showFlowFocus(selected,visibleLinks);showDetail(selected);}
function flowGroup(n,links,direction){if(!links.length)return'';const total=links.reduce((a,l)=>a+l.v,0),counterpart=l=>nodeByKey[direction==='out'?l.t:l.s],periods=[...new Set(links.map(l=>L.period_display_labels[counterpart(l).period]))].join(', '),title=direction==='out'?`${periods} 문헌이 이 선행 주제를 인용한 구성`:`이 주제 문헌이 ${periods} 선행 주제를 인용한 구성`;return `<section class="flow-group" data-direction="${direction}" data-total="${total}"><h3>${esc(title)}</h3><p class="flow-group-note">표시용 직접 인용 ${fmt(total)}건을 이 묶음 안에서 100%로 놓았습니다.</p><div class="focus-list">${links.slice().sort((a,b)=>b.v-a.v).map(l=>{const other=counterpart(l),share=l.v/total,color=familyById[other.family].color;return `<div class="focus-item" data-counterpart="${other.key}" data-value="${l.v}" data-share="${share}"><span class="focus-label">${esc(other.label)}</span><span class="focus-count">${fmt(l.v)}건</span><span class="focus-share">${pct(share)}</span><span class="focus-track" aria-hidden="true"><span class="focus-fill" style="--item-color:${color};width:${share*100}%"></span></span></div>`}).join('')}</div></section>`;}
function showFlowFocus(n,links){flowFocus.hidden=!n;if(!n){flowFocus.innerHTML='';return}const family=familyById[n.family],incoming=links.filter(l=>l.t===n.key),outgoing=links.filter(l=>l.s===n.key);flowFocus.style.setProperty('--family',family.color);flowFocus.innerHTML=`<div class="focus-head"><div><div class="focus-kicker">선택 블록의 인용 연결</div><h2>${esc(L.period_display_labels[n.period])} · ${esc(n.label)}</h2></div><div class="focus-node-total">논문 ${fmt(n.size)}편 · 연결 ${fmt(links.reduce((a,l)=>a+l.v,0))}건</div></div><p class="focus-scope">아래 건수는 기본 군집 데이터가 보존한 <b>표시용 인접 시기 직접 인용</b>입니다. 전체 인용 수가 아니며, 선행→후속 배치는 시간 흐름입니다. 실제 인용 행위는 후속 문헌→선행 문헌입니다.</p><div class="flow-groups">${flowGroup(n,incoming,'in')}${flowGroup(n,outgoing,'out')||'<p class="flow-group-note">뒤 시기와 연결된 표시용 경로가 없습니다.</p>'}</div>`;}
function showDetail(n){detail.hidden=!n;if(!n){detail.innerHTML='';return}const family=familyById[n.family],share=n.size/L.period_totals[n.period];detail.style.setProperty('--family',family.color);detail.innerHTML=`<div class="detail-head"><div><h2>${esc(L.period_display_labels[n.period])} · ${esc(n.label)}</h2><p>이 상위 주제군에 포함된 기본 군집을 모두 표시합니다.</p></div><div class="detail-total">${fmt(n.size)} / ${fmt(L.period_totals[n.period])}편 · ${pct(share)} · 세부 군집 ${n.child_count}개</div></div><div class="clusters">${n.children.map(child=>`<article class="cluster"><h3>${esc(child.label)}</h3><div class="meta">논문 ${fmt(child.size)}편 · ${esc((child.terms||[]).slice(0,3).join(', '))}</div><div class="papers">${(child.top||[]).slice(0,3).map(p=>`<a class="paper" href="https://openalex.org/${p.id}" target="_blank" rel="noopener">${esc(p.t)} (${p.y||'연도 미상'}) ↗</a>`).join('')}</div></article>`).join('')}</div>`;}
function renderTable(levelKey){const level=D.levels[levelKey];document.getElementById('cluster-table').innerHTML=`<table><thead><tr><th>시기</th><th>상위 주제군</th><th>세부 군집</th><th>논문</th></tr></thead><tbody>${level.nodes.flatMap(n=>n.children.map(child=>`<tr><td>${esc(level.period_display_labels[n.period])}</td><td>${esc(n.label)}</td><td>${esc(child.label)}</td><td class="n">${fmt(child.size)}</td></tr>`)).join('')}</tbody></table>`;}
document.getElementById('table-level').addEventListener('change',e=>renderTable(e.target.value));renderTable('standard');render();
</script>
"""

OUT.parent.mkdir(parents=True, exist_ok=True)
write_artifact(OUT, HTML.replace("__DATA__", payload))
print(
    f"wrote {OUT}: families={len(hierarchy['families'])}, "
    f"standard={hierarchy['levels']['standard']['input_nodes']}, "
    f"detailed={hierarchy['levels']['detailed']['input_nodes']}"
)
