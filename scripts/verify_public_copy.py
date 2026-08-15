#!/usr/bin/env python3
"""Fail when internal or promotional wording returns to public KRISS screens."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scisci.artifact_html import PUBLIC_ARTIFACTS  # noqa: E402


FORBIDDEN = (
    "테마에서 대표 논문까지, 한 화면에서 줌인",
    "CURRENT STATUS",
    "SOURCE IDENTITY · FAIL",
    "CLEAN REBUILD · NOT RUN",
    "DOMAIN REVIEW · NOT RUN",
    "교정 전 쇼케이스",
    "근거 dossier",
    "시기 간 Sankey",
    "연구 계보",
    "QUESTION & EVIDENCE",
    "SOURCE REVIEW",
    "CITATION FLOW",
    "RESEARCH LANDSCAPE",
    "THEME TRANSITION",
    "PERIOD CITATION",
    "RESEARCH LINEAGE",
    "METHOD & MONITORING",
    "CiteSage 화학본부판",
    "citation-grounded assistant",
    "KRISS focus view",
    "CONTENT SOURCE_SUPPORT_REVIEW PASS",
    "DOMAIN_EXPERT_REVIEW NOT_RUN",
    "QUERY_SUBGRAPH",
    "DIRECT_EDGES",
    "SPC_MAIN_PATH",
    "Cross-period citations",
    "Citation lineage",
    "alluvial입니다",
    "굵직하게 (해상도↓)",
    "세밀하게 (해상도↑)",
    "사전 실행 결과를 구운",
    "상세 dossier",
    "포커스하세요",
    "출처 식별 오류 확인",
    "혼합 코퍼스",
    "논문 노드를",
    "노드에 마우스를",
    "클릭 → OpenAlex",
)

REQUIRED = {
    "index.html": (
        "출처 식별 오류 발견",
        "정제 재구축 전",
        "분야 전문가 검토 전",
        "수집·검증 방법",
    ),
    "artifacts/cluster_map.html": ("KRISS 연구자 시드 문헌과 배경 문헌의 연구 테마 지도",),
    "artifacts/demo_static.html": ("출처와 함께 검토한 답변",),
    "artifacts/flow_dossier.html": ("논문의 내용과 직접 인용 관계",),
    "artifacts/knowledge_flow.html": ("질문으로 추린 문헌들은 서로 어떻게 인용하는가",),
    "artifacts/knowledge_sankey.html": ("후속 시기별 선행 문헌 인용 구성",),
    "artifacts/research_timeline.html": ("관련 문헌의 시기별 흐름",),
    "artifacts/theme_alluvial.html": ("상위 주제를 먼저 보고, 선택한 주제의 세부 군집을 펼칩니다",),
}


def main() -> int:
    paths = [
        ROOT / "index.html",
        *(ROOT / "artifacts" / name for name in PUBLIC_ARTIFACTS),
        ROOT / "docs/KRISS_METHOD_AND_MONITORING.md",
    ]
    failures: list[str] = []
    for path in paths:
        text = path.read_text(encoding="utf-8")
        relative = str(path.relative_to(ROOT))
        for phrase in FORBIDDEN:
            if phrase in text:
                failures.append(f"{relative}: forbidden public wording {phrase!r}")
        for phrase in REQUIRED.get(relative, ()):
            if phrase not in text:
                failures.append(f"{relative}: missing required public wording {phrase!r}")

    if failures:
        print("PUBLIC_COPY_CONTRACT=FAIL")
        for failure in failures:
            print(f"- {failure}")
        return 1
    print(f"PUBLIC_COPY_CONTRACT=PASS public_sources={len(paths)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
