#!/usr/bin/env python3
"""Bake the validated demo Q&As into a self-contained static HTML page.

Why: the hackathon showcase runs at an offsite venue where neither the GPU
retrieval stack nor the LLM endpoint may be reachable. `make serve` needs both;
this page needs neither — the validated answers (every citation checked against
the corpus, zero hallucinated) are inlined, citation chips open the source card
offline, and OpenAlex links work when online. `#q3` in the URL opens question 3.

Regenerating a Q&A: run scisci/ask.py with SCISCI_MAX_TOKENS=4000 (Korean answers
overrun the 1600 default mid-citation), verify citations exist in the corpus, then
re-run this builder — it refuses to bake a truncated answer.

Run:  uv run python experiments/kriss_chem_demo/build_static_demo.py
Out:  artifacts/demo_static.html
"""
import html
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OUT = ROOT / "artifacts" / "demo_static.html"

# Display order groups by division interest: 무기 → 가스 → 유기 → CRM 일반 →
# 불확도 → 임상 → 국제비교 → 기관. Every citation verified present in corpus.
QUERIES = [
    ("demo_q1.out", "무기 CRM을 동위원소희석 질량분석(ID-MS)으로 인증하는 주요 접근법은?"),
    ("demo_q2.out", "중량법 표준가스 조제의 지배적인 불확도 요인은?"),
    ("demo_q4.out", "유기 순도 표준물질 평가에서 qNMR과 질량균형법은 어떻게 비교되는가?"),
    ("demo_q5.out", "인증표준물질의 균질성·안정성 평가는 통계적으로 어떻게 수행되는가?"),
    ("demo_q6.out", "몬테카를로법(GUM S1)과 GUM 전통적 전파법은 어떻게 다른가?"),
    ("demo_q7.out", "LC-MS/MS 기반 임상 기준측정법 개발의 핵심 요소는?"),
    ("demo_q8.out", "CCQM 국제 핵심비교는 어떻게 각국의 측정능력(CMC)으로 이어지는가?"),
    ("demo_q3.out", "KRISS는 온실가스·동위원소비 표준에 어떤 기여를 해왔나?"),
]


def parse_out(path):
    text = path.read_text()
    body, _, src = text.partition("\n--- sources ---\n")
    sources = {}
    for line in src.strip().splitlines():
        m = re.match(r"\[(W\d+)\]\s+(.*?)\s+\((\d{4})\)\s+(https?://\S+)", line)
        if m:
            wid, title, year, url = m.groups()
            sources[wid] = {"title": re.sub(r"<[^>]+>", "", title), "year": year, "url": url}
    return body.strip(), sources


def md_to_html(text):
    """Minimal renderer for the answer format: ### headers, **bold**, tables,
    numbered/bullet lists, [W...] chips. Horizontal rules are dropped (the card
    already separates sections visually)."""
    out, in_list, rows = [], None, []

    def close_list():
        nonlocal in_list
        if in_list:
            out.append(f"</{in_list}>")
            in_list = None

    def flush_table():
        """Emit a collected markdown table; the divider row (|---|) is skipped."""
        if not rows:
            return
        out.append("<table>")
        for i, cells in enumerate(rows):
            tag = "th" if i == 0 else "td"
            out.append("<tr>" + "".join(f"<{tag}>{c}</{tag}>" for c in cells) + "</tr>")
        out.append("</table>")
        rows.clear()

    def chips(m):
        """One bracket may hold several ids: [W123, W456] -> two chips."""
        return " ".join(f'<a class="chip" data-w="{w}" href="#">{w}</a>'
                        for w in re.findall(r"W\d+", m.group(1)))

    for raw in text.splitlines():
        indent = len(raw) - len(raw.lstrip())
        line = html.escape(raw.strip())
        line = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", line)
        line = re.sub(r"(?<![\w*])\*([^*\n]+?)\*(?![\w*])", r"<i>\1</i>", line)
        line = re.sub(r"\[(W\d+(?:\s*,\s*W\d+)*)\]", chips, line)

        if line.strip().startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                close_list()
                rows.append(cells)
            continue
        flush_table()

        if re.fullmatch(r"-{3,}", line.strip()):
            continue
        m_h = re.match(r"#{2,4}\s+(.*)", line)
        if m_h:
            close_list()
            out.append(f"<h3>{m_h.group(1)}</h3>")
            continue

        m_num = re.match(r"(\d+)\.\s+(.*)", line)
        m_bul = re.match(r"[-*]\s+(.*)", line)
        if m_num:
            if in_list != "ol":
                if in_list: out.append(f"</{in_list}>")
                out.append("<ol>"); in_list = "ol"
            out.append(f"<li>{m_num.group(2)}</li>")
        elif m_bul:
            if in_list != "ul":
                if in_list: out.append(f"</{in_list}>")
                out.append("<ul>"); in_list = "ul"
            cls = ' class="sub"' if indent >= 2 else ""
            out.append(f"<li{cls}>{m_bul.group(1)}</li>")
        elif line.strip():
            close_list()
            out.append(f"<p>{line}</p>")
    flush_table()
    close_list()
    return "\n".join(out)


data = []
for fn, q in QUERIES:
    body, sources = parse_out(HERE / fn)
    # A truncated generation (max_tokens exhausted) must never ship silently into
    # a demo page — it ends mid-word or mid-citation.
    if re.search(r"\[W\d*$", body) or not re.search(r"[.!?。\]]\s*$", body):
        raise SystemExit(f"{fn}: answer looks truncated — re-run with a larger "
                         f"SCISCI_MAX_TOKENS.\n  tail: ...{body[-70:]!r}")
    data.append({"q": q, "answer_html": md_to_html(body), "sources": sources})

payload = json.dumps(data, ensure_ascii=False)

HTML = r"""<!doctype html><meta charset="utf-8">
<title>CiteSage 화학본부판 — 검증된 질의 데모</title>
<style>
  :root{--paper:#FBFAF7;--ink:#1B2530;--ink2:#5A6675;--muted:#8B96A3;--line:#E4E0D8;
    --panel:#F3F0EA;--panel-br:#E0DBD1;--spine:#C8792E;--chip:#EFEAE1;--chip-br:#DED7CB}
  body{margin:0;background:var(--paper);color:var(--ink);
    font:15px/1.65 -apple-system,'Noto Sans KR',sans-serif}
  .wrap{max-width:1200px;margin:0 auto;padding:34px 28px 60px}
  .eyebrow{font-family:ui-monospace,Menlo,monospace;font-size:12px;letter-spacing:.14em;
    color:var(--muted);text-transform:uppercase}
  h1{font-size:30px;margin:6px 0 8px}
  .lede{color:var(--ink2);max-width:74ch;margin:0 0 18px}
  .qs{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:18px}
  .qs button{border:1px solid var(--panel-br);background:#fff;border-radius:10px;
    padding:9px 14px;font:inherit;font-size:13.5px;cursor:pointer;color:var(--ink2);text-align:left}
  .qs button.on{background:var(--spine);border-color:var(--spine);color:#fff}
  .layout{display:grid;grid-template-columns:1.6fr 1fr;gap:18px;align-items:start}
  .card{background:#fff;border:1px solid var(--line);border-radius:14px;padding:22px 24px}
  .card h2{font-size:16px;margin:0 0 10px;color:var(--ink)}
  .answer p{margin:0 0 10px}.answer li{margin:0 0 8px}
  .answer h3{font-size:14.5px;margin:18px 0 8px;color:var(--spine)}
  .answer li.sub{margin-left:14px;list-style:'– ';color:var(--ink2)}
  .answer table{border-collapse:collapse;width:100%;margin:0 0 14px;font-size:13.5px}
  .answer th,.answer td{border:1px solid var(--line);padding:7px 9px;text-align:left;vertical-align:top}
  .answer th{background:var(--panel);font-weight:600}
  .answer{max-height:none}
  .chip{display:inline-block;background:var(--chip);border:1px solid var(--chip-br);
    border-radius:7px;padding:0 6px;font-family:ui-monospace,Menlo,monospace;font-size:12px;
    color:var(--ink2);text-decoration:none}
  .chip.hot{background:var(--spine);border-color:var(--spine);color:#fff}
  .panel{background:var(--panel);border:1px solid var(--panel-br);border-radius:14px;
    padding:18px 20px;position:sticky;top:16px}
  .panel .empty{color:var(--muted)}
  .src{background:#fff;border:1px solid var(--line);border-radius:10px;padding:12px 14px;margin:0 0 10px}
  .src b{display:block;margin-bottom:4px;font-size:14px}
  .src .meta{color:var(--muted);font-size:12.5px}
  .src a{color:var(--spine)}
  .src.hot{outline:2px solid var(--spine)}
  .foot{margin-top:22px;font-size:12px;color:var(--muted);border-top:1px solid var(--line);padding-top:12px;max-width:82ch}
</style>
<div class="wrap">
  <div class="eyebrow">KRISS 화학·측정 코퍼스 18,852편 · citation-grounded assistant</div>
  <h1>CiteSage 화학본부판 — 인용에 근거한 답변</h1>
  <p class="lede">아래는 이 코퍼스에서 <b>실제로 실행·검증된 질의 __NQ__건</b>입니다(모든 인용의
  실재 확인 완료). 답변 속 <span class="chip">W…</span> 칩을 클릭하면 근거 논문이 열립니다.
  질문을 자유롭게 던지는 라이브 버전은 웹 UI(<code>make serve</code>)에서 동작합니다.</p>
  <div class="qs" id="qs"></div>
  <div class="layout">
    <div class="card"><h2 id="qtitle"></h2><div class="answer" id="answer"></div></div>
    <div class="panel" id="panel"><p class="empty">← 답변의 인용 칩을 클릭하면 근거 논문이 여기 열립니다.</p></div>
  </div>
  <p class="foot">검색 = bge-m3 + BM25 + 리랭커 하이브리드 · 생성 = 로컬/OpenAI 호환 LLM ·
  모든 주장 문장은 코퍼스 내 실제 논문 [W…]에 앵커링. 이 페이지는 사전 실행 결과를 구운
  정적 데모로, 오프라인에서도 동작합니다.</p>
</div>
<script>
const D=__DATA__;
const qs=document.getElementById('qs'),ans=document.getElementById('answer'),
      qt=document.getElementById('qtitle'),panel=document.getElementById('panel');
let cur=0;
function srcCard(w,s,hot){return `<div class="src${hot?' hot':''}" id="src-${w}"><b>${s.title}</b>
  <div class="meta">${s.year} · <a href="${s.url}" target="_blank">${w} → OpenAlex에서 원문 보기</a></div></div>`}
function render(i,hotW){
  cur=i;const d=D[i];
  [...qs.children].forEach((b,j)=>b.classList.toggle('on',j===i));
  qt.textContent='Q. '+d.q;ans.innerHTML=d.answer_html;
  panel.innerHTML=Object.entries(d.sources).map(([w,s])=>srcCard(w,s,w===hotW)).join('')||'<p class="empty">출처 없음</p>';
  ans.querySelectorAll('.chip').forEach(c=>{c.onclick=e=>{e.preventDefault();
    render(cur,c.dataset.w);
    const el=document.getElementById('src-'+c.dataset.w);if(el)el.scrollIntoView({block:'nearest',behavior:'smooth'});};});
  ans.querySelectorAll('.chip').forEach(c=>c.classList.toggle('hot',c.dataset.w===hotW));
}
D.forEach((d,i)=>{const b=document.createElement('button');b.textContent='Q'+(i+1)+'. '+d.q;
  b.onclick=()=>{location.hash='q'+(i+1);render(i);};qs.appendChild(b);});
// #q3 in the URL opens that question — lets a slide/bookmark jump straight to one.
function fromHash(){const m=/^#q(\d+)$/.exec(location.hash);
  return m&&D[+m[1]-1]?+m[1]-1:0;}
window.addEventListener('hashchange',()=>render(fromHash()));
render(fromHash());
</script>
"""

OUT.write_text(HTML.replace("__DATA__", payload).replace("__NQ__", str(len(data))))
print(f"wrote {OUT} ({len(data)} queries, "
      f"{sum(len(d['sources']) for d in data)} sources)")
