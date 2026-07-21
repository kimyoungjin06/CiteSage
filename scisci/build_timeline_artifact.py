#!/usr/bin/env python3
"""Render the grounded research timeline into an editorial HTML artifact.

Every era is derived from citation structure (SPC main-path); every narrative
claim carries a clickable [W] chip resolving to the cited paper. The amber spine
= the main-path backbone flowing through eras; the between-era connector width
encodes how many citations this era makes back to the previous one.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TL = json.load((ROOT / "data" / "viz" / "disruption_timeline.json").open())
FLOW = json.load((ROOT / "data" / "viz" / "disruption_flow.json").open())
OUT = ROOT / "artifacts" / "research_timeline.html"

meta = {n["id"]: n for n in FLOW["nodes"]}
payload = json.dumps({"eras": TL["eras"],
                      "meta": {k: {"t": v["title"], "y": v["year"],
                                   "a": v["authors"], "c": v["cited"]}
                               for k, v in meta.items()}}, ensure_ascii=False)

HTML = r"""<title>연구 계보 타임라인 — 팀·Disruption 과학</title>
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
  <div class="eyebrow">Science of Science · Research Timeline</div>
  <h1>지식은 어떤 단계를 밟아 왔는가</h1>
  <p class="lede">팀 규모와 <b>disruption</b> 연구의 계보. 시대 구분은 임의가 아니라
  <b>인용 구조(SPC 중심경로)</b>에서 도출했고, 모든 서술 문장은 실제 논문에 앵커링돼
  <span class="cite">[W]</span> 칩을 클릭하면 원문으로 갑니다.</p>
  <p class="method">각 시대 사이의 막대는 그 시대가 이전 시대를 <b>몇 번 인용해 딛고 섰는지</b>를
  나타냅니다 — 지식 흐름이 실제 인용으로 연결돼 있음을 보여줍니다.</p>

  <div class="timeline" id="tl"></div>

  <p class="foot">데이터: OpenAlex SciSci 코퍼스 32편 서브그래프. 시대 경계 = SPC 중심경로
  논문 간 연도 간격. 서술은 각 시대 논문·인용에 근거해 생성(gpt-oss:120b), 문장의
  [W] 표시는 그 주장이 나온 논문. LLM이 시대를 추측하는 방식과 달리 여기선 구조가 시대를 정의합니다.</p>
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
    `<div class="tm">${esc((m.a||[]).join(', '))} · ${m.y} · 피인용 ${m.c.toLocaleString()}</div>`;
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
    fl.innerHTML=`<span class="flowbar" style="width:${w}px"></span> 이전 시대를 ${e.n_build_on}회 인용해 발전`;
    era.appendChild(fl);
  }
  const html=
    `<div class="period">${e.start}${e.end!==e.start?'–'+e.end:''}</div>`+
    `<h2>${esc(e.title)}</h2>`+
    `<p class="narrative">${linkCites(e.narrative)}</p>`+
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
OUT.write_text(HTML.replace("__DATA__", payload))
print(f"wrote {OUT} ({len(TL['eras'])} eras)")
