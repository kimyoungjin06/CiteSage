#!/usr/bin/env python3
"""Render the reviewed-content KRISS focus timeline into an HTML artifact.

The contiguous era bounds come from gaps between SPC main-path anchor groups.
The connector count includes direct links to every earlier era, not only the
immediately preceding era.
"""
import json
import html
from pathlib import Path

try:
    from scisci.artifact_html import write_artifact
except ModuleNotFoundError:  # direct: python scisci/build_timeline_artifact.py
    from artifact_html import write_artifact

ROOT = Path(__file__).resolve().parent.parent
TL = json.load((ROOT / "data" / "viz" / "disruption_timeline.json").open())
FLOW = json.load((ROOT / "data" / "viz" / "disruption_flow.json").open())
CONTENT = json.load((ROOT / "data" / "viz" / "kriss_focus_content.json").open())
OUT = ROOT / "artifacts" / "research_timeline.html"

meta = {n["id"]: n for n in FLOW["nodes"]}
flow_ids = set(meta)
if CONTENT["scope"]["query"] != TL.get("query") or TL.get("query") != FLOW.get("query"):
    raise SystemExit("focus content, timeline, and flow queries do not match")
if set(CONTENT["papers"]) != flow_ids:
    raise SystemExit("focus content paper IDs do not exactly match the flow graph")
if CONTENT["scope"].get("source_support_review") != "PASS":
    raise SystemExit("focus content is not source-support reviewed")

content_eras = {(e["start"], e["end"]): e for e in CONTENT["eras"]}
timeline_bounds = [(e["start"], e["end"]) for e in TL["eras"]]
if set(content_eras) != set(timeline_bounds) or len(content_eras) != len(timeline_bounds):
    raise SystemExit("focus content eras do not exactly match the timeline eras")
eras = []
for era in TL["eras"]:
    curated = content_eras[(era["start"], era["end"])]
    period_ids = {paper["id"] for paper in era["papers"]}
    evidence_ids = curated.get("evidence_ids", [])
    if not evidence_ids or not set(evidence_ids).issubset(period_ids):
        raise SystemExit(f"invalid evidence IDs for era {era['start']}-{era['end']}")
    eras.append({**era,
                 "title": curated["title"],
                 "narrative": curated["summary"],
                 "evidence_ids": evidence_ids,
                 "narrative_mode": "CURATED_ABSTRACT_REVIEW"})
stats = {
    "papers": len(FLOW["nodes"]),
    "edges": len(FLOW["edges"]),
    "periods": len(TL["eras"]),
}
payload = json.dumps({"query": TL.get("query", ""),
                      "narrative_mode": "CURATED_ABSTRACT_REVIEW + STRUCTURAL_LINKS",
                      "eras": eras,
                      "content_scope": CONTENT["scope"],
                      "meta": {k: {"t": v["title"], "y": v["year"],
                                   "a": v["authors"], "c": v["cited"],
                                   "kriss": v.get("kriss", False),
                                   "label": CONTENT["papers"][k]["label"]}
                               for k, v in meta.items()}}, ensure_ascii=False)

HTML = r"""<title>중량법 표준가스 — 관련 문헌 타임라인</title>
<style>
  :root{
    --paper:#FBFAF7;--ink:#1B2530;--ink2:#5A6675;--muted:#8B96A3;
    --line:#E4E0D8;--panel:#F3F0EA;--panel-br:#E0DBD1;
    --spine:#C8792E;--spine-soft:#E7B788;--link:#3F7385;--chip:#EFEAE1;--chip-br:#DED7CB;
  }
  @media (prefers-color-scheme:dark){:root{
    --paper:#0F151A;--ink:#E7EDF3;--ink2:#A9B6C2;--muted:#6E7C8A;
    --line:#232D36;--panel:#141C23;--panel-br:#27323C;
    --spine:#E0913F;--spine-soft:#7A5628;--link:#79AABC;--chip:#18212A;--chip-br:#2A3540;
  }}
  :root[data-theme="light"]{
    --paper:#FBFAF7;--ink:#1B2530;--ink2:#5A6675;--muted:#8B96A3;--line:#E4E0D8;
    --panel:#F3F0EA;--panel-br:#E0DBD1;--spine:#C8792E;--spine-soft:#E7B788;
    --link:#3F7385;--chip:#EFEAE1;--chip-br:#DED7CB;}
  :root[data-theme="dark"]{
    --paper:#0F151A;--ink:#E7EDF3;--ink2:#A9B6C2;--muted:#6E7C8A;--line:#232D36;
    --panel:#141C23;--panel-br:#27323C;--spine:#E0913F;--spine-soft:#7A5628;
    --link:#79AABC;--chip:#18212A;--chip-br:#2A3540;}
  *{box-sizing:border-box}
  body{margin:0;background:var(--paper);color:var(--ink);
    font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;line-height:1.55;
    -webkit-font-smoothing:antialiased}
  .wrap{max-width:820px;margin:0 auto;padding:44px 24px 72px}
  .eyebrow{font-family:ui-monospace,"SF Mono",Menlo,monospace;font-size:12px;
    letter-spacing:.14em;text-transform:uppercase;color:var(--ink2)}
  h1{font-size:clamp(27px,4.4vw,42px);line-height:1.06;letter-spacing:-.022em;
    margin:.34em 0 .32em;text-wrap:balance;font-weight:770}
  .lede{font-size:17px;color:var(--ink2);max-width:64ch;margin:0 0 8px}
  .contract{display:flex;gap:7px;flex-wrap:wrap;margin:16px 0 4px}
  .badge{border:1px solid var(--panel-br);background:var(--panel);border-radius:999px;padding:4px 9px;
    font:11px/1.3 ui-monospace,Menlo,monospace;color:var(--ink2)}
  .method{font-size:13px;color:var(--muted);max-width:66ch;
    border-left:2px solid var(--spine);padding:6px 0 6px 14px;margin:22px 0 8px}
  .timeline{position:relative;margin-top:30px;padding-left:40px}
  .timeline::before{content:"";position:absolute;left:11px;top:8px;bottom:34px;
    width:2px;background:linear-gradient(var(--spine),var(--spine-soft))}
  .era{position:relative;margin-bottom:14px}
  .era::before{content:"";position:absolute;left:-34px;top:6px;width:14px;height:14px;
    border-radius:50%;background:var(--spine);border:3px solid var(--paper);
    box-shadow:0 0 0 1px var(--spine)}
  .flowlink{margin:0 0 14px -6px;font-family:ui-monospace,monospace;font-size:11.5px;
    color:var(--muted);display:flex;align-items:center;gap:8px}
  .flowbar{height:3px;background:var(--spine-soft);border-radius:2px;display:inline-block}
  .period{font-family:ui-monospace,"SF Mono",monospace;font-size:12.5px;
    letter-spacing:.08em;color:var(--spine);font-variant-numeric:tabular-nums}
  h2{font-size:21px;line-height:1.2;margin:.18em 0 .45em;text-wrap:balance;font-weight:700}
  .narrative{font-size:15.5px;margin:0 0 14px}
  .evidence{display:flex;align-items:flex-start;gap:8px;margin:0 0 10px;flex-wrap:wrap}
  .evidence-label{font:10.5px/1.8 ui-monospace,monospace;letter-spacing:.06em;
    text-transform:uppercase;color:var(--spine);padding-top:3px}
  .cite{cursor:pointer;color:var(--link);font-family:ui-monospace,monospace;
    font-size:.78em;vertical-align:.35em;text-decoration:none;padding:0 1px;font-weight:600}
  .cite:hover{text-decoration:underline}
  .papers{display:flex;flex-wrap:wrap;gap:7px;margin-top:6px}
  .chip{font-size:12px;border:1px solid var(--chip-br);background:var(--chip);
    border-radius:7px;padding:4px 9px;color:var(--ink2);cursor:pointer;
    max-width:280px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .chip.main{border-color:var(--spine);color:var(--ink)}
  .chip .yr{font-family:ui-monospace,monospace;color:var(--muted);font-size:11px}
  .chip:hover{border-color:var(--spine)}
  .tip{position:fixed;z-index:20;max-width:320px;background:var(--panel);
    border:1px solid var(--panel-br);border-radius:10px;padding:11px 13px;
    font-size:13px;line-height:1.4;box-shadow:0 8px 30px rgba(0,0,0,.16);
    pointer-events:none;opacity:0;transition:opacity .12s}
  .tip .tt{font-weight:650;color:var(--ink);margin-bottom:3px}
  .tip .tm{color:var(--ink2);font-size:12px;font-variant-numeric:tabular-nums}
  .foot{margin-top:34px;font-size:12.5px;color:var(--muted);max-width:72ch;
    border-top:1px solid var(--line);padding-top:16px}
  a{color:var(--link)}
  :focus-visible{outline:2px solid var(--spine);outline-offset:2px}
</style>

<div class="wrap">
  <div class="eyebrow">질문으로 추린 문헌 · 제목과 초록 검토</div>
  <h1>중량법 표준가스 관련 문헌의 시기별 흐름</h1>
  <p class="lede"><b>“__QUERY__”</b> 질문으로 추린 문헌 __NPAPERS__편을
  각 논문이 한 시기 구간에만 포함되도록 __NPERIODS__개 구간에 배치했습니다. 구간 제목과 요약은 로컬 OpenAlex
  제목·초록의 지지 범위를 검토했으며, <span class="cite">[W]</span> 인용 표시는 근거 논문 정보로 연결됩니다.</p>
  <div class="contract"><span class="badge">출처 지지 범위 검토 완료</span>
    <span class="badge">분야 전문가 검토 전</span>
    <span class="badge">문헌 __NPAPERS__편 · 직접 인용 __NEDGES__건</span></div>
  <p class="method">구간 사이 막대는 해당 구간 논문이 <b>모든 더 이른 구간</b>의 논문을 직접 인용한
  연결 수를 나타냅니다. 요약은 초록 검토 내용이고 연결선은 구조 정보이므로, 과학적 단계나 인과적 발전으로
  합쳐 해석하지 않습니다.</p>

  <div class="timeline" id="tl"></div>

  <p class="foot">데이터: KRISS 분석 문헌 집합에서 질문으로 추린 __NPAPERS__편·문헌 집합 내부 직접 인용 __NEDGES__건.
  내용 요약은 제목·초록의 지지 범위를 검토했고, 연결은 관측된 직접 인용만 사용했습니다. 측정·화학 분야 전문가 검토는 아직 수행하지
  않았으며, 인용망 중심 경로(SPC)와 구간은 이 작은 문헌 집합 안에서만 계산했습니다. 분야 전체의 시대 구분·영향력·인과를 뜻하지 않습니다.</p>
</div>

<div class="tip" id="tip"></div>
<script>
const D = __DATA__;
const tl = document.getElementById('tl');
const tip = document.getElementById('tip');
const meta = D.meta;

function chipTitle(id){ const m=meta[id]; return m?`${m.t}`:id; }
function showTip(el,id){
  const m=meta[id]; if(!m)return;
  tip.innerHTML=`<div class="tt">${esc(m.t)}</div>`+
    `<div class="tm">${m.kriss?'KRISS':'배경 문헌'} · ${esc((m.a||[]).join(', '))} · ${m.y} · 피인용 ${m.c.toLocaleString()}</div>`;
  const r=el.getBoundingClientRect();
  tip.style.left=Math.min(r.left, window.innerWidth-340)+'px';
  tip.style.top=(r.bottom+8)+'px'; tip.style.opacity='1';
}
function hideTip(){ tip.style.opacity='0'; }
function open(id){ window.open('https://openalex.org/'+id,'_blank'); }

D.eras.forEach((e,i)=>{
  const era=document.createElement('div'); era.className='era';
  // between-era flow connector
  if(i>0){
    const maxb=Math.max(...D.eras.map(x=>x.n_build_on||0),1);
    const w=8+ (e.n_build_on/maxb)*120;
    const fl=document.createElement('div'); fl.className='flowlink';
    fl.innerHTML=`<span class="flowbar" style="width:${w}px"></span> 더 이른 구간으로 향한 직접 인용 ${e.n_build_on}건`;
    era.appendChild(fl);
  }
  const html=
    `<div class="period">${e.start}${e.end!==e.start?'–'+e.end:''}</div>`+
    `<h2>${esc(e.title)}</h2>`+
    `<p class="narrative">${linkCites(e.narrative)}</p>`+
    `<div class="evidence"><span class="evidence-label">근거 초록</span>`+
      e.evidence_ids.map(id=>`<span class="chip main" data-id="${id}">${esc(meta[id].label)} <span class="yr">${meta[id].y}</span></span>`).join('')+
    `</div>`+
    `<div class="papers">`+
      e.papers.slice(0,10).map(p=>
        `<span class="chip${p.main?' main':''}" data-id="${p.id}">`+
        `${p.main?'★ ':''}${esc(trunc(p.t,42))} <span class="yr">${p.y}</span></span>`).join('')+
    `</div>`;
  const body=document.createElement('div'); body.innerHTML=html;
  while(body.firstChild) era.appendChild(body.firstChild);
  tl.appendChild(era);
});

// wire chips + cite superscripts
tl.querySelectorAll('.chip').forEach(c=>{
  const id=c.dataset.id;
  c.addEventListener('mouseenter',()=>showTip(c,id));
  c.addEventListener('mouseleave',hideTip);
  c.addEventListener('click',()=>open(id));
});
tl.querySelectorAll('.cite').forEach(c=>{
  const id=c.dataset.id;
  c.addEventListener('mouseenter',()=>showTip(c,id));
  c.addEventListener('mouseleave',hideTip);
  c.addEventListener('click',()=>open(id));
});

function linkCites(txt){
  return esc(txt||'').replace(/\[(W\d+)\]/g,(m,id)=>
    meta[id]?`<a class="cite" data-id="${id}" title="${esc(chipTitle(id))}">[${id.slice(0,5)}…]</a>`:m);
}
function trunc(s,n){s=s||'';return s.length>n?s.slice(0,n-1)+'…':s;}
function esc(s){return (s||'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}
</script>
"""

OUT.parent.mkdir(parents=True, exist_ok=True)
fragment = (HTML.replace("__DATA__", payload)
            .replace("__QUERY__", html.escape(TL.get("query", "")))
            .replace("__NPAPERS__", str(stats["papers"]))
            .replace("__NEDGES__", str(stats["edges"]))
            .replace("__NPERIODS__", str(stats["periods"])))
write_artifact(OUT, fragment)
print(f"wrote {OUT} ({len(eras)} curated eras)")
