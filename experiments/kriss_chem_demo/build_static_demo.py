#!/usr/bin/env python3
"""Bake reviewed demo Q&As into a self-contained static HTML page.

Why: the hackathon showcase runs at an offsite venue where neither the GPU
retrieval stack nor the LLM endpoint may be reachable. `make serve` needs both;
this page needs neither. Included answers must pass the review contract in
``review_manifest.json``. Citation IDs are checked against the local corpus at
build time, citation chips open source cards offline, and OpenAlex links work
when online. `#q3` in the URL opens question 3.

Regenerating a Q&A: run scisci/ask.py with SCISCI_MAX_TOKENS=4000 (Korean answers
overrun the 1600 default mid-citation), review claim support and update the
manifest, then re-run this builder. It refuses to bake truncated, unreviewed,
uncited, or corpus-missing answers.

Render tracked snapshot:  uv run python experiments/kriss_chem_demo/build_static_demo.py
Refresh tracked data:     uv run python experiments/kriss_chem_demo/build_static_demo.py --refresh-data
Out:  artifacts/demo_static.html
"""
import argparse
import html
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT))

from scisci.artifact_html import write_artifact  # noqa: E402

OUT = ROOT / "artifacts" / "demo_static.html"
MANIFEST = HERE / "review_manifest.json"
CORPUS = ROOT / "data" / "corpus" / "openalex_scisci.jsonl"
DATA_OUT = ROOT / "data" / "viz" / "reviewed_demo.json"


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


parser = argparse.ArgumentParser()
parser.add_argument(
    "--refresh-data",
    action="store_true",
    help="revalidate reviewed answers against the local untracked corpus and update tracked JSON",
)
args = parser.parse_args()

if args.refresh_data:
    if not CORPUS.is_file():
        raise SystemExit(
            "reviewed demo data refresh requires data/corpus/openalex_scisci.jsonl; "
            "omit --refresh-data to render the tracked reviewed snapshot"
        )
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    queries = [q for q in manifest["queries"] if q["demo_status"] == "INCLUDE"]
    if not queries:
        raise SystemExit("review manifest includes no demo queries")
    corpus_ids = set()
    with CORPUS.open(encoding="utf-8") as handle:
        for line in handle:
            corpus_ids.add(json.loads(line)["id"])

    data = []
    for item in queries:
        fn = item["file"]
        if item["source_support_status"] != "PASS":
            raise SystemExit(f"{fn}: source-support review is not PASS")
        body, sources = parse_out(HERE / fn)
        # A truncated generation (max_tokens exhausted) must never ship silently into
        # a demo page — it ends mid-word or mid-citation.
        if re.search(r"\[W\d*$", body) or not re.search(r"[.!?。\]]\s*$", body):
            raise SystemExit(
                f"{fn}: answer looks truncated — re-run with a larger "
                f"SCISCI_MAX_TOKENS.\n  tail: ...{body[-70:]!r}"
            )
        cited = list(dict.fromkeys(re.findall(r"W\d+", body)))
        missing_cards = set(cited) - set(sources)
        unused_cards = set(sources) - set(cited)
        missing_corpus = set(cited) - corpus_ids
        if not cited:
            raise SystemExit(f"{fn}: answer has no citation IDs")
        if missing_cards:
            raise SystemExit(f"{fn}: cited IDs lack source cards: {sorted(missing_cards)}")
        if unused_cards:
            raise SystemExit(f"{fn}: unused source cards: {sorted(unused_cards)}")
        if missing_corpus:
            raise SystemExit(f"{fn}: cited IDs are absent from the corpus: {sorted(missing_corpus)}")
        data.append(
            {
                "q": item["question"],
                "answer_html": md_to_html(body),
                "sources": {wid: sources[wid] for wid in cited},
            }
        )

    snapshot = {
        "contract": "citesage-reviewed-demo-v1",
        "meta": {
            "corpus": manifest["corpus"],
            "reviewed_on": manifest["reviewed_on"],
            "citation_count": sum(len(item["sources"]) for item in data),
            "citation_id_validation": "PASS_AGAINST_LOCAL_CORPUS",
        },
        "queries": data,
    }
    temporary = DATA_OUT.with_suffix(DATA_OUT.suffix + ".tmp")
    temporary.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    temporary.replace(DATA_OUT)
else:
    if not DATA_OUT.is_file():
        raise SystemExit(
            "missing tracked reviewed demo data; run with --refresh-data when the corpus is available"
        )
    snapshot = json.loads(DATA_OUT.read_text(encoding="utf-8"))

if snapshot.get("contract") != "citesage-reviewed-demo-v1":
    raise SystemExit("reviewed demo renderer requires citesage-reviewed-demo-v1")
meta = snapshot["meta"]
data = snapshot["queries"]
if meta.get("citation_id_validation") != "PASS_AGAINST_LOCAL_CORPUS":
    raise SystemExit("reviewed demo snapshot lacks corpus citation-ID validation")
payload = json.dumps(
    {
        "meta": {
            "corpus": meta["corpus"],
            "reviewed_on": meta["reviewed_on"],
            "citation_count": meta["citation_count"],
        },
        "queries": data,
    },
    ensure_ascii=False,
)

HTML = r"""<title>CiteSage × KRISS — 출처와 함께 검토한 답변</title>
<style>
  :root{--paper:#FBFAF7;--ink:#1B2530;--ink2:#5A6675;--muted:#8B96A3;--line:#E4E0D8;
    --panel:#F3F0EA;--panel-br:#E0DBD1;--spine:#C8792E;--chip:#EFEAE1;--chip-br:#DED7CB}
  *{box-sizing:border-box}
  body{margin:0;background:var(--paper);color:var(--ink);
    font:15px/1.65 -apple-system,'Noto Sans KR',sans-serif}
  .wrap{max-width:1200px;margin:0 auto;padding:34px 28px 60px}
  .eyebrow{font-family:ui-monospace,Menlo,monospace;font-size:12px;letter-spacing:.14em;
    color:var(--muted);text-transform:uppercase}
  h1{font-size:30px;margin:6px 0 8px}
  .lede{color:var(--ink2);max-width:74ch;margin:0 0 18px}
  .contract{display:flex;gap:7px;flex-wrap:wrap;margin:0 0 18px}
  .badge{border:1px solid var(--panel-br);background:var(--panel);border-radius:999px;
    padding:4px 9px;font:11px/1.3 ui-monospace,Menlo,monospace;color:var(--ink2)}
  .badge.pass{border-color:#A9C7B1;background:#EDF6EF;color:#28623A}
  .qs{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:18px}
  .qs button{border:1px solid var(--panel-br);background:#fff;border-radius:10px;
    padding:9px 14px;font:inherit;font-size:13.5px;cursor:pointer;color:var(--ink2);text-align:left}
  .qs button.on{background:var(--spine);border-color:var(--spine);color:#fff}
  .layout{display:grid;grid-template-columns:1.6fr 1fr;gap:18px;align-items:start}
  .layout>*{min-width:0}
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
  .src b,.src a{overflow-wrap:anywhere}
  .src.hot{outline:2px solid var(--spine)}
  .foot{margin-top:22px;font-size:12px;color:var(--muted);border-top:1px solid var(--line);padding-top:12px;max-width:82ch}
  @media(max-width:760px){
    .wrap{padding:26px 14px 44px}.layout{grid-template-columns:1fr}.card,.panel{padding:17px 16px}
    .panel{position:static}.answer table{display:block;max-width:100%;overflow-x:auto}
  }
</style>
<div class="wrap">
  <div class="eyebrow">KRISS 연구자 시드 문헌 7,970편 + 배경 문헌 10,882편 · 검토 답변</div>
  <h1>출처와 함께 검토한 답변</h1>
  <p class="lede">분석 문헌 집합에서 생성한 답변 가운데 <b>출처 초록과 주장 범위를 대조한 __NQ__건</b>을
  선별했습니다. 답변 속 <span class="chip">W…</span> 인용 표시를 선택하면 검토에 사용한 출처가 열리고,
  온라인에서는 OpenAlex 레코드로 이동합니다.</p>
  <div class="contract">
    <span class="badge pass">인용 식별자 확인 · __NC__건</span>
    <span class="badge pass">출처 지지 범위 검토 완료</span>
    <span class="badge">분야 전문가 검토 전</span>
  </div>
  <div class="qs" id="qs"></div>
  <div class="layout">
    <div class="card"><h2 id="qtitle"></h2><div class="answer" id="answer"></div></div>
    <div class="panel" id="panel"><p class="empty">← 답변의 인용 표시를 선택하면 근거 논문이 여기 열립니다.</p></div>
  </div>
  <p class="foot">분석 문헌 집합은 KRISS 연구자 시드 문헌 7,970편과 계량·분석화학 배경 문헌 10,882편으로 구성했습니다.
  초기 답변은 의미 기반 검색(bge-m3)과 키워드 검색(BM25)을 결합해 결과를 재정렬한 뒤 언어 모델로 생성했고, 공개본의 인용 ID와
  출처 초록의 지지 범위를 다시 검토했습니다. 측정·화학 분야 전문가 검토는 아직 수행하지 않았습니다.
  이 페이지는 사전에 생성하고 검토한 답변을 보여주는 정적 예시입니다.</p>
</div>
<script>
const PAYLOAD=__DATA__,D=PAYLOAD.queries;
const qs=document.getElementById('qs'),ans=document.getElementById('answer'),
      qt=document.getElementById('qtitle'),panel=document.getElementById('panel');
let cur=0;
function srcCard(w,s,hot){return `<div class="src${hot?' hot':''}" id="src-${w}"><b>${s.title}</b>
  <div class="meta">${s.year} · <a href="${s.url}" target="_blank">${w} → OpenAlex 레코드 보기</a></div></div>`}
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

fragment = (HTML.replace("__DATA__", payload)
            .replace("__NQ__", str(len(data)))
            .replace("__NC__", str(meta["citation_count"])))
write_artifact(OUT, fragment)
receipt = "rechecked against local corpus" if args.refresh_data else "from tracked corpus-check receipt"
print(
    f"wrote {OUT} ({len(data)} queries, {meta['citation_count']} citations {receipt}; "
    "source-support review PASS)"
)
