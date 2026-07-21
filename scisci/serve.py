#!/usr/bin/env python3
"""Local web UI for the SciSci assistant — closes the loop: ask -> cited answer
-> click a citation -> that paper's grounded, on-demand dossier.

    uv run python scisci/serve.py          # then open http://localhost:8020
    uv run python scisci/serve.py --port 9000

Zero extra deps (stdlib http.server). Single-user, local. The corpus/indexes are
loaded once at startup; each query runs hybrid retrieval + generation via the
configured endpoint. Dossiers are generated on demand from the citation record.
"""
import argparse
import json
import sys
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import ask
from scisci_config import LLM_BASE

STORES = None
META = None
CHILDREN = {}   # paper -> [papers citing it]


def boot():
    global STORES, META, CHILDREN
    print("loading corpus + indexes ...", file=sys.stderr)
    STORES = ask.load_all()
    META = STORES[0]
    for w, r in META.items():
        for ref in r.get("referenced_works") or []:
            CHILDREN.setdefault(ref, []).append(w)
    print(f"ready: {len(META)} papers", file=sys.stderr)


def slim(wid):
    r = META.get(wid, {})
    return {"id": wid, "title": r.get("title"), "year": r.get("year"),
            "authors": (r.get("authors") or [])[:4], "venue": r.get("venue"),
            "cited": r.get("cited_by_count")}


def do_ask(q):
    work_ids = ask.retrieve(q, *STORES)
    context = ask.format_context(work_ids, META, query=q)
    answer = ask.generate(q, context, ask.LLM_MODEL)
    return {"answer": answer, "sources": [slim(w) for w in work_ids if w in META]}


def do_paper(wid):
    r = META.get(wid)
    if not r:
        return {"error": "not in corpus", "id": wid}
    parents = sorted((p for p in (r.get("referenced_works") or []) if p in META),
                     key=lambda x: -(META[x].get("cited_by_count") or 0))[:5]
    children = sorted(CHILDREN.get(wid, []),
                      key=lambda x: -(META[x].get("cited_by_count") or 0))[:5]
    pj = "\n".join(f"[{p}] {META[p]['title']} ({META[p].get('year')})" for p in parents) or "(없음)"
    cj = "\n".join(f"[{c}] {META[c]['title']} ({META[c].get('year')})" for c in children) or "(없음)"
    prompt = (
        f"You are writing a grounded dossier for ONE paper in a Science-of-Science "
        f"citation lineage. Use ONLY the papers listed; cite as [Wxxxx]; do NOT invent.\n\n"
        f"FOCAL [{wid}]: {r.get('title')} ({r.get('year')})\n"
        f"Abstract: {(r.get('abstract') or '')[:1400]}\n\n"
        f"BUILDS ON:\n{pj}\n\nCITED BY:\n{cj}\n\n"
        f"Write 3-4 KOREAN sentences: (1) 무엇을 딛고 섰나 cite [W]; (2) 무엇을 기여했나 from abstract; "
        f"(3) 어떻게 이어졌나 cite [W]. If '(없음)', say so, don't invent.\n"
        f'Respond ONLY JSON: {{"narrative":"..."}}')
    narrative = ""
    try:
        body = json.dumps({"model": ask.LLM_MODEL,
                           "messages": [{"role": "user", "content": prompt}],
                           "temperature": 0.3, "max_tokens": 1600}).encode()
        req = urllib.request.Request(f"{LLM_BASE}/chat/completions", data=body,
                                     headers=ask._llm_headers())
        with urllib.request.urlopen(req, timeout=180) as resp:
            out = json.load(resp)["choices"][0]["message"]["content"]
        s, e = out.find("{"), out.rfind("}")
        narrative = json.loads(out[s:e + 1]).get("narrative", "")
    except Exception as ex:
        narrative = f"(dossier 생성 실패: {ex})"
    return {**slim(wid), "n_parents": len(r.get("referenced_works") or []),
            "n_children": len(CHILDREN.get(wid, [])),
            "narrative": narrative,
            "parents": [slim(p) for p in parents], "children": [slim(c) for c in children]}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        b = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urlparse(self.path)
        qs = parse_qs(u.query)
        try:
            if u.path == "/":
                self._send(200, PAGE.encode(), "text/html; charset=utf-8")
            elif u.path == "/api/ask":
                self._send(200, do_ask(qs.get("q", [""])[0]))
            elif u.path == "/api/paper":
                self._send(200, do_paper(qs.get("id", [""])[0]))
            else:
                self._send(404, {"error": "not found"})
        except Exception as ex:
            self._send(500, {"error": str(ex)})


PAGE = r"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SciSci 연구비서</title>
<style>
  :root{--paper:#0F151A;--ink:#E7EDF3;--ink2:#A9B6C2;--muted:#6E7C8A;--line:#232D36;
    --panel:#141C23;--panel-br:#27323C;--spine:#E0913F;--link:#79AABC;--chip:#18212A;--chip-br:#2A3540;}
  *{box-sizing:border-box}
  body{margin:0;background:var(--paper);color:var(--ink);
    font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;line-height:1.55}
  .wrap{max-width:1200px;margin:0 auto;padding:32px 22px 60px}
  .eyebrow{font-family:ui-monospace,Menlo,monospace;font-size:12px;letter-spacing:.14em;
    text-transform:uppercase;color:var(--ink2)}
  h1{font-size:26px;letter-spacing:-.02em;margin:.3em 0 .5em;font-weight:760}
  .askbar{display:flex;gap:8px;margin-bottom:8px}
  .askbar input{flex:1;font:inherit;font-size:15px;padding:12px 14px;border-radius:10px;
    border:1px solid var(--panel-br);background:var(--panel);color:var(--ink)}
  .askbar button{font:inherit;font-size:15px;padding:12px 20px;border-radius:10px;border:0;
    background:var(--spine);color:#111;font-weight:650;cursor:pointer}
  .askbar button:disabled{opacity:.5;cursor:wait}
  .hint{font-size:12.5px;color:var(--muted);margin-bottom:20px}
  .layout{display:grid;grid-template-columns:1.5fr 1fr;gap:20px;align-items:start}
  @media (max-width:860px){.layout{grid-template-columns:1fr}}
  .answer{font-size:15.5px;white-space:pre-wrap}
  .answer .cite{color:var(--link);font-family:ui-monospace,monospace;font-size:.8em;
    vertical-align:.3em;cursor:pointer;text-decoration:none;font-weight:600}
  .answer .cite:hover{text-decoration:underline}
  .ph{font-family:ui-monospace,monospace;font-size:11px;letter-spacing:.06em;color:var(--ink2);
    margin:18px 0 6px;text-transform:uppercase}
  .src{font-size:12.5px;padding:6px 10px;border:1px solid var(--chip-br);background:var(--chip);
    border-radius:8px;cursor:pointer;margin-bottom:5px;display:flex;justify-content:space-between;gap:8px}
  .src:hover{border-color:var(--spine)}
  .src .y{font-family:ui-monospace,monospace;color:var(--muted);font-size:11px;flex:none}
  .drawer{border:1px solid var(--panel-br);background:var(--panel);border-radius:12px;
    padding:18px 20px;position:sticky;top:16px;min-height:200px}
  .drawer h3{font-size:16px;line-height:1.3;margin:.2em 0 .3em}
  .dmeta{font-family:ui-monospace,monospace;font-size:11px;color:var(--muted);margin-bottom:10px}
  .narr{font-size:13.5px;line-height:1.6;margin-bottom:12px}
  .drawer a.open{color:var(--link);font-size:12px;text-decoration:none}
  .empty{color:var(--muted);font-size:13.5px}
  .spin{color:var(--spine);font-size:13px}
</style></head><body><div class="wrap">
  <div class="eyebrow">Science of Science · 연구비서</div>
  <h1>질문하면, 근거와 함께 답합니다</h1>
  <div class="askbar">
    <input id="q" placeholder="예: why do small teams disrupt science?  /  연구비 지원이 과학적 새로움에 미치는 영향은?" autofocus>
    <button id="go">질문</button>
  </div>
  <div class="hint">하이브리드 검색 + 리랭커 + 본문 청크로 근거를 찾아 답하고, 인용 [W]·출처를 클릭하면 그 논문의 근거 서사가 열립니다.</div>
  <div class="layout">
    <div><div id="answer" class="answer"><span class="empty">질문을 입력하고 Enter 또는 [질문]을 누르세요.</span></div>
      <div id="srcwrap"></div></div>
    <div class="drawer" id="drawer"><span class="empty">← 답변의 인용이나 출처를 클릭하면 논문 서사가 여기 열립니다.</span></div>
  </div>
</div>
<script>
const $=s=>document.querySelector(s);
const q=$("#q"),go=$("#go"),answer=$("#answer"),srcwrap=$("#srcwrap"),drawer=$("#drawer");
function esc(s){return (s||"").replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}
function linkCites(t){return esc(t).replace(/\[(W\d+)\]/g,(m,id)=>`<a class="cite" data-id="${id}">[${id.slice(0,5)}…]</a>`);}
async function ask(){
  const query=q.value.trim(); if(!query)return;
  go.disabled=true; answer.innerHTML='<span class="spin">검색·생성 중…(수십 초)</span>'; srcwrap.innerHTML='';
  try{
    const r=await fetch('/api/ask?q='+encodeURIComponent(query)); const d=await r.json();
    if(d.error){answer.innerHTML='<span class="empty">오류: '+esc(d.error)+'</span>';return;}
    answer.innerHTML=linkCites(d.answer);
    srcwrap.innerHTML='<div class="ph">출처 ('+d.sources.length+')</div>'+d.sources.map(s=>
      `<div class="src" data-id="${s.id}"><span>${esc(s.title||s.id)}</span><span class="y">${s.year||''}</span></div>`).join('');
    wire();
  }catch(e){answer.innerHTML='<span class="empty">요청 실패: '+esc(e.message)+'</span>';}
  finally{go.disabled=false;}
}
function wire(){
  document.querySelectorAll('[data-id]').forEach(el=>el.onclick=()=>paper(el.dataset.id));
}
async function paper(id){
  drawer.innerHTML='<span class="spin">서사 생성 중…</span>';
  try{
    const r=await fetch('/api/paper?id='+encodeURIComponent(id)); const d=await r.json();
    if(d.error){drawer.innerHTML='<span class="empty">'+esc(d.error)+'</span>';return;}
    drawer.innerHTML=
      `<h3>${esc(d.title||d.id)}</h3>`+
      `<div class="dmeta">${esc((d.authors||[]).join(', '))} · ${d.year||''} · 피인용 ${(d.cited||0).toLocaleString()} · 부모 ${d.n_parents}/자식 ${d.n_children}</div>`+
      `<div class="narr">${linkCites(d.narrative||'')}</div>`+
      (d.parents?.length?`<div class="ph">↑ 딛고 선 것</div>`+d.parents.map(p=>`<div class="src" data-id="${p.id}"><span>${esc(p.title)}</span><span class="y">${p.year||''}</span></div>`).join(''):'')+
      (d.children?.length?`<div class="ph">↓ 이어짐</div>`+d.children.map(p=>`<div class="src" data-id="${p.id}"><span>${esc(p.title)}</span><span class="y">${p.year||''}</span></div>`).join(''):'')+
      `<a class="open" href="https://openalex.org/${d.id}" target="_blank">OpenAlex에서 열기 ↗</a>`;
    wire();
  }catch(e){drawer.innerHTML='<span class="empty">실패: '+esc(e.message)+'</span>';}
}
go.onclick=ask; q.addEventListener('keydown',e=>{if(e.key==='Enter')ask();});
</script></body></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8020)
    ap.add_argument("--host", default="127.0.0.1")
    args = ap.parse_args()
    boot()
    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"serving on http://{args.host}:{args.port}", file=sys.stderr)
    srv.serve_forever()


if __name__ == "__main__":
    main()
