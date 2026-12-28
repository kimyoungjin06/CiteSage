#!/usr/bin/env python3
"""Assemble docs/ for GitHub Pages: both corpora, one shared switcher header.

Pages serves a single branch+folder per repo, so the two instances (main = Science
of Science, kriss-chem = KRISS chemical metrology) are copied side by side into
docs/ and a header is INJECTED into each page at publish time. The builders stay
untouched, so the header can never drift between the two sets.

    uv run python scripts/build_pages.py \
        [--kriss ../1.4.1.2.CiteSage-KRISS/artifacts]

Output: docs/index.html, docs/scisci/*.html, docs/kriss/*.html
Then: commit, push, and point Pages at branch main / folder /docs.
"""
import argparse
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"

# Only pages actually regenerated for that corpus. The kriss-chem branch still
# carries SciSci-era knowledge_flow/sankey/timeline/dossier outputs — publishing
# those under a KRISS label would mislabel someone else's content.
SETS = {
    "scisci": {
        "title": "Science of Science",
        "blurb": "Dashun Wang·James Evans 계열 과학학 문헌 8,449편.",
        "views": [("cluster_map.html", "테마 지도"),
                  ("theme_alluvial.html", "테마 계보"),
                  ("knowledge_flow.html", "지식 흐름"),
                  ("knowledge_sankey.html", "시대 간 흐름"),
                  ("research_timeline.html", "연구 타임라인"),
                  ("flow_dossier.html", "논문 서사")],
    },
    "kriss": {
        "title": "KRISS 화학·측정",
        "blurb": "KRISS 기관 논문 + Metrologia·ACQUAL·분석화학·측정불확도 문헌 18,852편.",
        "views": [("cluster_map.html", "테마 지도"),
                  ("theme_alluvial.html", "테마 계보"),
                  ("demo_static.html", "검증된 질의")],
    },
}

NAV_CSS = """
<style>
  .sitenav{position:sticky;top:0;z-index:50;display:flex;gap:18px;align-items:center;
    flex-wrap:wrap;padding:9px 22px;background:var(--paper);border-bottom:1px solid var(--line);
    font-family:system-ui,-apple-system,"Segoe UI",sans-serif;font-size:13px}
  .sitenav .brand{font-weight:750;color:var(--ink);text-decoration:none;letter-spacing:-.01em}
  .sitenav nav{display:flex;gap:2px;align-items:center}
  .sitenav .lab{font-family:ui-monospace,Menlo,monospace;font-size:10.5px;letter-spacing:.08em;
    text-transform:uppercase;color:var(--muted);margin-right:6px}
  .sitenav a.pill{color:var(--ink2);text-decoration:none;padding:5px 11px;border-radius:8px;
    border:1px solid transparent}
  .sitenav a.pill:hover{border-color:var(--panel-br)}
  .sitenav a.pill.on{background:var(--spine);color:#fff;font-weight:600}
  .sitenav .sp{flex:1}
  .sitenav .src{color:var(--muted);font-size:11.5px}
</style>
"""


def nav_html(set_key, filename):
    """Header for one page: corpus switcher + views of the current corpus."""
    other = "kriss" if set_key == "scisci" else "scisci"
    other_files = [f for f, _ in SETS[other]["views"]]
    # switching corpus keeps the same view when it exists there, else its first one
    other_target = filename if filename in other_files else SETS[other]["views"][0][0]
    ds = []
    for key in ("scisci", "kriss"):
        on = " on" if key == set_key else ""
        href = filename if key == set_key else f"../{other}/{other_target}"
        ds.append(f'<a class="pill{on}" href="{href}">{SETS[key]["title"]}</a>')
    vw = "".join(
        f'<a class="pill{" on" if f == filename else ""}" href="{f}">{label}</a>'
        for f, label in SETS[set_key]["views"])
    return (NAV_CSS + '<header class="sitenav">'
            f'<a class="brand" href="../">CiteSage</a>'
            f'<span class="lab">코퍼스</span><nav>{"".join(ds)}</nav>'
            f'<span class="lab">보기</span><nav>{vw}</nav>'
            '<span class="sp"></span>'
            '<span class="src">데이터: OpenAlex 공개 서지</span>'
            '</header>')


def inject(src, dst, set_key):
    html = src.read_text()
    marker = '<div class="wrap">'
    if marker not in html:
        raise SystemExit(f"{src}: no .wrap container to anchor the header on")
    html = html.replace(marker, nav_html(set_key, src.name) + marker, 1)
    dst.write_text(html)


def read_map_payload(src):
    """Read the exact data embedded in the supplied map artifact."""
    html = src.read_text(encoding="utf-8")
    marker = "const D="
    if marker not in html:
        raise ValueError(f"{src}: no embedded map payload")
    data, _ = json.JSONDecoder().raw_decode(html.split(marker, 1)[1].lstrip())
    return data


def read_matrix(src):
    data = read_map_payload(src)
    matrix, order = data["matrix"], data["domOrder"]
    total = sum(matrix[a][b] for a in order for b in order)
    intra = sum(matrix[a][a] for a in order)
    if not total or total != data["matMeta"]["total"]:
        raise ValueError(f"{src}: empty matrix or inconsistent total")
    return matrix, total, total - intra


def kriss_snapshot_caveat(src):
    """Disclose the reviewed source-identity error only for its exact anchor."""
    for c in read_map_payload(src).get("clusters", []):
        if (c.get("c") == 0 and c.get("label") == "대중교통 시스템 개선"
                and c.get("size") == 478
                and any(p.get("id") == "W591077760" for p in c.get("top", []))):
            return ('  <p class="lede">KRISS 수치는 출처 식별 오류가 확인된 정제 재구축 전 '
                    '스냅샷입니다. <a href="https://github.com/kimyoungjin06/CiteSage/blob/kriss-chem/docs/KRISS_METHOD_AND_MONITORING.md">'
                    '방법과 검증 상태</a>를 참고하세요.</p>')
    return ""


def landing_stats(srcs):
    """Percentages from the same unpruned, citation-weighted data as the maps."""
    _, sci_total, sci_cross = read_matrix(srcs["scisci"] / "cluster_map.html")
    kriss, kriss_total, kriss_cross = read_matrix(srcs["kriss"] / "cluster_map.html")
    chem, phys = "화학·분석", "측정표준·물리"
    pair = kriss[chem][phys] + kriss[phys][chem]
    return {
        "scisci_pct": f"{100 * sci_cross / sci_total:.2f}",
        "kriss_pct": f"{100 * kriss_cross / kriss_total:.2f}",
        "kriss_pair_pct": f"{100 * pair / kriss_total:.2f}",
        "kriss_caveat": kriss_snapshot_caveat(srcs["kriss"] / "cluster_map.html"),
    }


LANDING = """<!doctype html><meta charset="utf-8">
<title>CiteSage — 인용에 근거한 연구 지도</title>
<style>
  :root{{--paper:#FBFAF7;--ink:#1B2530;--ink2:#5A6675;--muted:#8B96A3;--line:#E4E0D8;
    --panel:#F3F0EA;--panel-br:#E0DBD1;--spine:#C8792E}}
  @media (prefers-color-scheme:dark){{:root{{--paper:#0F151A;--ink:#E7EDF3;--ink2:#A9B6C2;
    --muted:#6E7C8A;--line:#232D36;--panel:#141C23;--panel-br:#27323C;--spine:#E0913F}}}}
  body{{margin:0;background:var(--paper);color:var(--ink);
    font:15px/1.65 system-ui,-apple-system,"Segoe UI",sans-serif}}
  .wrap{{max-width:900px;margin:0 auto;padding:56px 24px 72px}}
  .eyebrow{{font-family:ui-monospace,Menlo,monospace;font-size:12px;letter-spacing:.14em;
    text-transform:uppercase;color:var(--muted)}}
  h1{{font-size:34px;line-height:1.1;margin:.3em 0 .4em;letter-spacing:-.02em}}
  .lede{{color:var(--ink2);max-width:70ch}}
  .card{{display:block;background:var(--panel);border:1px solid var(--panel-br);
    border-radius:14px;padding:20px 22px;margin:14px 0;text-decoration:none;color:inherit}}
  .card:hover{{border-color:var(--spine)}}
  .card h2{{font-size:19px;margin:0 0 6px}}
  .card p{{margin:0 0 10px;color:var(--ink2);font-size:14px}}
  .views{{display:flex;gap:8px;flex-wrap:wrap;font-size:12.5px;color:var(--spine)}}
  .foot{{margin-top:32px;padding-top:14px;border-top:1px solid var(--line);
    color:var(--muted);font-size:12.5px;max-width:78ch}}
</style>
<div class="wrap">
  <div class="eyebrow">CiteSage · citation-grounded research maps</div>
  <h1>인용 기록에 앵커링된 연구 지도</h1>
  <p class="lede">하이브리드 검색(bge-m3 + BM25 + 리랭커)과 소형 LLM으로 만든 연구비서의
  공개 산출물입니다. 두 코퍼스를 같은 파이프라인으로 만들었고, 위쪽 헤더에서 서로 전환할 수
  있습니다. 모든 화면은 인터넷 없이도 열리는 정적 페이지입니다.</p>
  <p class="lede">같은 방법으로 만든 두 지도가 서로 다른 구조를 보여줍니다 — 과학학 코퍼스는
  분야 간 인용이 <b>{scisci_pct}%</b>인데, 측정표준 코퍼스는 <b>{kriss_pct}%</b>입니다.
  측정표준 코퍼스 전체에서 분석화학↔물리 측정표준 양방향 인용은 <b>{kriss_pair_pct}%</b>입니다.
  각 코퍼스의 전체 클러스터 간 링크에 집계된 인용 횟수(기타 포함)를 분모로 사용합니다. 각 지도 아래의 흐름 매트릭스에서 확인할 수 있습니다.</p>
{kriss_caveat}
{cards}
  <p class="foot">코퍼스는 <b>OpenAlex 공개 서지</b>에서 수집했고, 클러스터 라벨과 서술은
  각 클러스터의 실제 대표 논문에 근거해 LLM이 생성한 것입니다 — 해석은 이 코퍼스 범위
  안에서만 유효하며, 기관·분야에 대한 일반적 평가가 아닙니다.
  코드와 방법: <a href="https://github.com/kimyoungjin06/CiteSage">github.com/kimyoungjin06/CiteSage</a></p>
</div>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scisci", default=str(ROOT / "artifacts"))
    ap.add_argument("--kriss", default=str(ROOT.parent / "1.4.1.2.CiteSage-KRISS" / "artifacts"))
    args = ap.parse_args()
    srcs = {"scisci": Path(args.scisci), "kriss": Path(args.kriss)}

    stats = landing_stats(srcs)

    for key, meta in SETS.items():
        out = DOCS / key
        out.mkdir(parents=True, exist_ok=True)
        for fname, _ in meta["views"]:
            src = srcs[key] / fname
            if not src.exists():
                raise SystemExit(f"missing {src} — build that artifact first")
            inject(src, out / fname, key)
        print(f"{key}: {len(meta['views'])} pages")

    cards = []
    for key, meta in SETS.items():
        first = meta["views"][0][0]
        links = " · ".join(label for _, label in meta["views"])
        cards.append(f'  <a class="card" href="{key}/{first}">\n'
                     f'    <h2>{meta["title"]}</h2>\n'
                     f'    <p>{meta["blurb"]}</p>\n'
                     f'    <div class="views">{links}</div>\n  </a>')
    (DOCS / "index.html").write_text(LANDING.format(cards="\n".join(cards), **stats))
    (DOCS / ".nojekyll").write_text("")   # keep Jekyll from touching the files
    print(f"wrote {DOCS}/index.html + .nojekyll")


if __name__ == "__main__":
    main()
